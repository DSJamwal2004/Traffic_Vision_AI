"""
Per-recipient isolation of notification delivery (Phase 1 deferral, closed in Phase 3).
One failing recipient or provider error must not lose the other recipients'
notifications, nor the reading/alert that triggered them.
"""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.notification import Notification, NotificationStatus
from app.models.segment import TrafficSegment
from app.models.user import User, UserRole
from app.repositories.notification_repository import NotificationRepository
from app.repositories.user_repository import UserRepository
from app.services.notification_provider import LogNotificationProvider
from app.services.notification_service import AlertEventType, NotificationService


async def _setup(db: AsyncSession) -> tuple[list[User], Alert]:
    users = []
    for i, role in enumerate((UserRole.ADMIN, UserRole.TRAFFIC_CONTROLLER, UserRole.ADMIN)):
        u = User(full_name=f"R{i}", email=f"r{i}@iso.example.com", hashed_password=hash_password("Recip1ent"), role=role)
        db.add(u)
        users.append(u)
    seg = TrafficSegment(name="Iso", start_point="Alpha", end_point="Bravo", start_latitude=1, start_longitude=1,
                         end_latitude=2, end_longitude=2, length_km=1, speed_limit_kmh=60)
    db.add(seg)
    await db.flush()
    alert = Alert(segment_id=seg.id, title="Congestion Alert: HIGH", alert_type=AlertType.CONGESTION,
                  severity=AlertSeverity.HIGH, status=AlertStatus.ACTIVE)
    db.add(alert)
    await db.commit()
    return users, alert


class FlakyProvider(LogNotificationProvider):
    def __init__(self, fail_for: uuid.UUID) -> None:
        self.fail_for = fail_for

    async def send(self, notification) -> bool:  # noqa: ANN001
        if notification.recipient_user_id == self.fail_for:
            raise ConnectionError("SMTP down")
        return True


async def test_provider_error_marks_only_that_notification_failed(fk_test_db: AsyncSession) -> None:
    users, alert = await _setup(fk_test_db)
    service = NotificationService(NotificationRepository(fk_test_db), UserRepository(fk_test_db),
                                  FlakyProvider(fail_for=users[1].id))
    created = await service.notify_alert_event(alert, AlertEventType.CREATED)
    await fk_test_db.commit()
    assert len(created) == 3
    statuses = {n.recipient_user_id: n.status for n in (await fk_test_db.execute(select(Notification))).scalars()}
    assert statuses[users[1].id] == NotificationStatus.FAILED
    assert statuses[users[0].id] == statuses[users[2].id] == NotificationStatus.SENT


async def test_database_error_for_one_recipient_keeps_the_others(
    fk_test_db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    users, alert = await _setup(fk_test_db)
    repo = NotificationRepository(fk_test_db)
    original = repo.create_if_absent

    async def broken_for_second(**kwargs):
        result = await original(**kwargs)
        if kwargs["recipient_user_id"] == users[1].id:
            raise RuntimeError("constraint/connection problem after insert")
        return result

    monkeypatch.setattr(repo, "create_if_absent", broken_for_second)
    created = await NotificationService(repo, UserRepository(fk_test_db), LogNotificationProvider()) \
        .notify_alert_event(alert, AlertEventType.CREATED)
    await fk_test_db.commit()
    recipients = {n.recipient_user_id for n in (await fk_test_db.execute(select(Notification))).scalars()}
    assert recipients == {users[0].id, users[2].id}          # the failed one was rolled back alone
    assert len(created) == 2
    # The failed recipient is retried on the next processing of the same event.
    monkeypatch.setattr(repo, "create_if_absent", original)
    retry = await NotificationService(repo, UserRepository(fk_test_db), LogNotificationProvider()) \
        .notify_alert_event(alert, AlertEventType.CREATED)
    assert [n.recipient_user_id for n in retry] == [users[1].id]


async def test_manual_reading_survives_notification_failure(
    client: AsyncClient, test_db: AsyncSession, admin_user: User, traffic_controller_user: User,
    monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import UTC, datetime

    from tests.conftest import login_user, make_auth_headers

    async def explode(self, notification):  # noqa: ANN001
        raise ConnectionError("provider unreachable")

    monkeypatch.setattr(LogNotificationProvider, "send", explode)
    admin = make_auth_headers(await login_user(client, "admin@example.com", "AdminPass1"))
    seg = (await client.post("/api/v1/segments", headers=admin, json={
        "name": "Iso Road", "start_point": "Alpha", "end_point": "Bravo", "start_latitude": 18.5,
        "start_longitude": 73.8, "end_latitude": 18.6, "end_longitude": 73.9, "length_km": 2.0,
        "speed_limit_kmh": 60})).json()["id"]
    resp = await client.post("/api/v1/readings", headers=admin, json={
        "segment_id": seg, "vehicle_count": 200, "average_speed_kmh": 4.0, "congestion_level": "STANDSTILL",
        "recorded_at": datetime.now(UTC).isoformat()})
    assert resp.status_code == 201                       # the reading is stored ...
    alerts = (await client.get(f"/api/v1/alerts?segment_id={seg}&status=ACTIVE", headers=admin)).json()
    assert [a["severity"] for a in alerts] == ["CRITICAL"]  # ... the alert too
    notes = (await client.get("/api/v1/notifications/me", headers=admin)).json()
    assert [n["status"] for n in notes] == ["FAILED"]    # and the failure is visible, not lost


async def test_broken_transaction_is_not_swallowed(
    fk_test_db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failure that leaves the whole session unusable must reach the caller, not be logged per recipient."""
    users, alert = await _setup(fk_test_db)
    repo = NotificationRepository(fk_test_db)

    async def lost_connection(**kwargs):
        raise ConnectionError("server closed the connection")

    monkeypatch.setattr(repo, "create_if_absent", lost_connection)
    monkeypatch.setattr(NotificationRepository, "transaction_usable", property(lambda self: False))
    with pytest.raises(ConnectionError):
        await NotificationService(repo, UserRepository(fk_test_db), LogNotificationProvider()) \
            .notify_alert_event(alert, AlertEventType.CREATED)
