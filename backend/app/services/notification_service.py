"""
app/services/notification_service.py

Business logic for the Notification domain.
"""
import hashlib
from datetime import UTC
from enum import Enum

from app.core.logging import get_logger
from app.models.alert import Alert
from app.models.notification import NotificationStatus, Notification
from app.models.user import UserRole
from app.repositories.notification_repository import NotificationRepository
from app.repositories.user_repository import UserRepository
from app.services.notification_provider import NotificationProvider

logger = get_logger(__name__)

RECIPIENT_ROLES = (UserRole.ADMIN, UserRole.TRAFFIC_CONTROLLER)


class AlertEventType(str, Enum):
    """Alert lifecycle events that notify operators (AUDIT-011)."""

    CREATED = "CREATED"
    ESCALATED = "ESCALATED"
    UPDATED = "UPDATED"


def _version(alert: Alert) -> str:
    """Microsecond timestamp of the alert state that produced the event."""
    stamp = alert.updated_at or alert.created_at
    if stamp is None:
        return "0"
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return str(int(stamp.timestamp() * 1_000_000))


def alert_event_key(alert: Alert, event_type: AlertEventType) -> str:
    """
    Deterministic identity of an alert event; notifications are unique per
    (recipient, event key), so re-processing the same event is a no-op while
    genuinely new events notify again.

      CREATED   -> "<alert_id>:CREATED"
      ESCALATED -> "<alert_id>:ESCALATED:<severity>:<alert.updated_at µs>"
      UPDATED   -> "<alert_id>:UPDATED:<hash of title/description/severity>:<alert.updated_at µs>"

    The updated_at component makes a later re-escalation (e.g. after an
    operator lowered the severity) or a content change back to an earlier
    state (A -> B -> A) a new event, while repeated processing of the same
    alert state yields the same key.
    """
    if event_type is AlertEventType.CREATED:
        return f"{alert.id}:CREATED"
    severity = alert.severity.value if hasattr(alert.severity, "value") else str(alert.severity)
    if event_type is AlertEventType.ESCALATED:
        return f"{alert.id}:ESCALATED:{severity}:{_version(alert)}"
    content = "\x1f".join([alert.title or "", alert.description or "", severity])
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    return f"{alert.id}:UPDATED:{digest}:{_version(alert)}"


def _event_title(alert: Alert, event_type: AlertEventType) -> str:
    severity = alert.severity.value if hasattr(alert.severity, "value") else str(alert.severity)
    if event_type is AlertEventType.ESCALATED:
        title = f"Alert escalated to {severity}: {alert.title}"
    elif event_type is AlertEventType.UPDATED:
        title = f"Alert updated: {alert.title}"
    else:
        title = f"New Alert: {alert.title}"
    return title[:200]


class NotificationService:
    def __init__(
        self,
        notification_repo: NotificationRepository,
        user_repo: UserRepository,
        provider: NotificationProvider,
    ) -> None:
        self._notification_repo = notification_repo
        self._user_repo = user_repo
        self._provider = provider

    async def notify_alert_event(
        self, alert: Alert, event_type: AlertEventType = AlertEventType.CREATED
    ) -> list[Notification]:
        """
        Notify every active ADMIN / TRAFFIC_CONTROLLER about an alert event.

        Idempotent per (recipient, event key). Returns only newly created
        notifications. No recipients -> no-op.
        """
        recipients = await self._user_repo.get_by_roles(list(RECIPIENT_ROLES))
        event_key = alert_event_key(alert, event_type)
        title = _event_title(alert, event_type)
        message = alert.description or "No description provided."
        notifications_created: list[Notification] = []

        # Flush the caller's pending changes first, outside the per-recipient
        # error handling: a failure there belongs to the caller (e.g. 409 from
        # the integrity handler) and must not be logged as a notification failure.
        await self._notification_repo.flush()

        for user in recipients:
            # Each recipient is isolated in a SAVEPOINT: a database error for one
            # recipient rolls back only that recipient's row, and a provider error
            # is recorded as FAILED, so one bad delivery can no longer lose the
            # others' notifications or the caller's reading/alert (Phase 1 deferral).
            # Delivery is at-least-once: if the status update fails after a
            # successful send, the row is rolled back and a re-processing of the
            # same event would send again. A transactional outbox (deferred) would
            # make this exactly-once.
            try:
                async with self._notification_repo.savepoint():
                    notification = await self._notification_repo.create_if_absent(
                        recipient_user_id=user.id,
                        alert_id=alert.id,
                        event_key=event_key,
                        title=title,
                        message=message,
                    )
                    if notification is None:
                        continue  # this recipient already received this event
                    try:
                        success = bool(await self._provider.send(notification))
                    except Exception:  # noqa: BLE001 - delivery failure is data, not a crash
                        logger.exception("Notification delivery raised | recipient=%s | alert=%s", user.id, alert.id)
                        success = False
                    new_status = NotificationStatus.SENT if success else NotificationStatus.FAILED
                    notification = await self._notification_repo.update(notification, status=new_status)
            except Exception:  # noqa: BLE001
                if not self._notification_repo.transaction_usable:
                    raise  # the whole transaction is broken (not one recipient): let the caller fail
                logger.exception(
                    "Notification for recipient %s failed and was rolled back | alert=%s | event=%s",
                    user.id, alert.id, event_type.value,
                )
                continue
            notifications_created.append(notification)

        logger.info(
            "Generated %d notification(s) | alert_id=%s | event=%s",
            len(notifications_created), alert.id, event_type.value,
        )
        return notifications_created

    async def generate_notifications_for_alert(self, alert: Alert) -> list[Notification]:
        """Backward-compatible entry point: notify the alert's CREATED event."""
        return await self.notify_alert_event(alert, AlertEventType.CREATED)
