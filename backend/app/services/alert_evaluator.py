"""
app/services/alert_evaluator.py

Single authoritative congestion-alert evaluator (AUDIT-010).

Both input paths use this service:
  - manual readings  (POST /api/v1/readings -> ReadingService.submit_reading)
  - simulated ingestion (TrafficIngestionService.ingest_traffic_tick)

Rules (one CONGESTION alert per segment at a time):
  HEAVY       -> ensure an active alert of at least HIGH severity
  STANDSTILL  -> ensure an active alert of CRITICAL severity
                 (an existing HIGH alert is escalated, never duplicated)
  FREE_FLOW / LIGHT / MODERATE
              -> auto-resolve the active *system-generated* congestion alert
                 (alerts raised by a person, i.e. created_by set, are left for
                 operators to resolve)
  Severity is never automatically lowered while the alert stays active.
  Escalating an operator-created alert changes only its severity.
  Concurrency: evaluation is serialized per segment (PostgreSQL advisory
  transaction lock) and a partial unique index allows at most one active
  system-generated CONGESTION alert per segment.

Notifications (AUDIT-011): CREATED and ESCALATED events notify every active
ADMIN / TRAFFIC_CONTROLLER via NotificationService; resolution does not notify.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.logging import get_logger
from app.models.alert import Alert, AlertSeverity, AlertType
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel
from app.schemas.alert import AlertCreate, AlertUpdate
from app.services.alert_service import AlertService
from app.services.notification_service import AlertEventType, NotificationService

logger = get_logger(__name__)

SEVERITY_WEIGHT = {
    AlertSeverity.LOW: 1,
    AlertSeverity.MEDIUM: 2,
    AlertSeverity.HIGH: 3,
    AlertSeverity.CRITICAL: 4,
}

TRIGGER_SEVERITY: dict[CongestionLevel, AlertSeverity] = {
    CongestionLevel.HEAVY: AlertSeverity.HIGH,
    CongestionLevel.STANDSTILL: AlertSeverity.CRITICAL,
}

RECOVERY_LEVELS = frozenset({CongestionLevel.FREE_FLOW, CongestionLevel.LIGHT, CongestionLevel.MODERATE})


@dataclass(frozen=True)
class AlertEvent:
    """Outcome of evaluating one reading. `notify_as` is None for silent events."""

    alert: Alert
    action: str  # "CREATED" | "ESCALATED" | "RESOLVED"
    notify_as: AlertEventType | None


class AlertEvaluatorService:
    def __init__(self, alert_service: AlertService, notification_service: NotificationService) -> None:
        self.alert_service = alert_service
        self.notification_service = notification_service

    async def evaluate(
        self,
        *,
        segment_id: uuid.UUID,
        congestion_level: CongestionLevel,
        vehicle_count: int,
        average_speed_kmh: float,
    ) -> AlertEvent | None:
        """Apply the alert rules for one observation. Does not notify and does not commit."""
        await self.alert_service.alert_repo.lock_segment_for_alert_evaluation(segment_id)
        active = await self.alert_service.alert_repo.get_active_for_segment_and_type(
            segment_id=segment_id, alert_type=AlertType.CONGESTION, for_update=True, prefer_system=True
        )
        target = TRIGGER_SEVERITY.get(congestion_level)

        if target is None:
            if congestion_level in RECOVERY_LEVELS and active is not None and active.created_by is None:
                resolved = await self.alert_service.resolve_alert(active.id)
                logger.info("AlertEvaluator: auto-resolved alert %s (segment %s)", active.id, segment_id)
                return AlertEvent(resolved, "RESOLVED", None)
            return None

        description = (
            f"Automated congestion detection. Level: {congestion_level.value}, "
            f"Vehicle Count: {vehicle_count}, Speed: {average_speed_kmh} km/h"
        )
        if active is None:
            alert = await self.alert_service.create_alert(
                data=AlertCreate(
                    segment_id=segment_id,
                    title=f"Congestion Alert: {target.value}",
                    description=description,
                    alert_type=AlertType.CONGESTION,
                    severity=target,
                )
            )
            logger.info("AlertEvaluator: created %s alert for segment %s", target.value, segment_id)
            return AlertEvent(alert, "CREATED", AlertEventType.CREATED)

        if SEVERITY_WEIGHT[target] > SEVERITY_WEIGHT[active.severity]:
            if active.created_by is None:
                update = AlertUpdate(severity=target, title=f"Congestion Alert: {target.value}", description=description)
            else:
                update = AlertUpdate(severity=target)  # keep the operator's own title/description
            alert = await self.alert_service.update_alert(alert_id=active.id, data=update)
            logger.info("AlertEvaluator: escalated alert %s to %s", active.id, target.value)
            return AlertEvent(alert, "ESCALATED", AlertEventType.ESCALATED)

        logger.debug("AlertEvaluator: no change for segment %s", segment_id)
        return None

    async def notify(self, events: list[AlertEvent | None]) -> int:
        """Send notifications for notifying events. Returns notifications created."""
        created = 0
        for event in events:
            if event is not None and event.notify_as is not None:
                created += len(await self.notification_service.notify_alert_event(event.alert, event.notify_as))
        return created

    async def evaluate_reading(self, reading: TrafficReading) -> AlertEvent | None:
        """Evaluate a persisted reading and notify within the caller's transaction."""
        event = await self.evaluate(
            segment_id=reading.segment_id,
            congestion_level=reading.congestion_level,
            vehicle_count=reading.vehicle_count,
            average_speed_kmh=reading.average_speed_kmh,
        )
        await self.notify([event])
        return event
