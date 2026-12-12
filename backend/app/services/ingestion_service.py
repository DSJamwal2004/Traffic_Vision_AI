from collections.abc import Awaitable, Callable
from datetime import datetime, UTC

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.reading import TrafficReading
from app.repositories.alert_repository import AlertRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.segment_repository import SegmentRepository
from app.repositories.user_repository import UserRepository
from app.services.alert_evaluator import AlertEvaluatorService, AlertEvent
from app.services.alert_service import AlertService
from app.services.notification_provider import LogNotificationProvider
from app.services.notification_service import NotificationService
from app.services.traffic_provider import TrafficProvider

logger = get_logger(__name__)

CommitGuard = Callable[[AsyncSession], Awaitable[bool]]


class IngestionFencedError(RuntimeError):
    """The ingestion lease was lost before commit; the tick's writes were rolled back."""


class TrafficIngestionService:
    """
    Consumes traffic reading inputs from a TrafficProvider, persists them and
    applies the shared alert rules of AlertEvaluatorService (AUDIT-010) — the
    same rules used for manually submitted readings.

    Transaction boundaries (AUDIT-003):
      1. readings are committed first,
      2. alert changes (create / escalate / auto-resolve) are committed next,
      3. notifications are generated last; a failure there is rolled back and
         logged without affecting readings or alerts.
    """

    def __init__(
        self,
        session: AsyncSession,
        notification_service: NotificationService | None = None,
    ) -> None:
        self.session = session
        # Recipients are resolved from the database by role (ADMIN and
        # TRAFFIC_CONTROLLER, active only) — never from a fixed user id.
        self.notification_service = notification_service or NotificationService(
            NotificationRepository(session),
            UserRepository(session),
            LogNotificationProvider(),
        )
        self.alert_evaluator = AlertEvaluatorService(
            AlertService(AlertRepository(session), SegmentRepository(session)),
            self.notification_service,
        )

    async def _commit(self, guard: CommitGuard | None) -> None:
        """Commit, but only if `guard` (lease fencing) still allows it."""
        if guard is not None and not await guard(self.session):
            await self.session.rollback()
            raise IngestionFencedError("ingestion lease lost before commit")
        await self.session.commit()

    async def ingest_traffic_tick(
        self, provider: TrafficProvider, commit_guard: CommitGuard | None = None
    ) -> None:
        """
        Fetch readings from the provider, persist them and evaluate alerts.

        `commit_guard` (used by IngestionRunner) runs inside each work
        transaction right before it commits; if it returns False the writes are
        rolled back. This fences off a process whose lease expired mid-tick.
        """
        readings = await provider.get_current_readings()
        now = datetime.now(UTC)

        db_readings = [
            TrafficReading(
                segment_id=r.segment_id,
                vehicle_count=r.vehicle_count,
                average_speed_kmh=r.average_speed_kmh,
                congestion_level=r.congestion_level,
                occupancy_percent=r.occupancy_percent,
                recorded_at=now,
            )
            for r in readings
        ]

        # Transaction 1: readings.
        self.session.add_all(db_readings)
        await self._commit(commit_guard)

        # Transaction 2: alert evaluation through the shared evaluator.
        events: list[AlertEvent] = []
        for reading in db_readings:
            event = await self.alert_evaluator.evaluate(
                segment_id=reading.segment_id,
                congestion_level=reading.congestion_level,
                vehicle_count=reading.vehicle_count,
                average_speed_kmh=reading.average_speed_kmh,
            )
            if event is not None:
                events.append(event)
        await self._commit(commit_guard)

        # Transaction 3: notifications (optional, isolated).
        await self._notify(events)

    async def _notify(self, events: list[AlertEvent]) -> None:
        if not any(e.notify_as for e in events):
            return
        try:
            await self.alert_evaluator.notify(events)
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            logger.exception(
                "Notification generation failed for %d alert event(s); alerts and readings are kept.",
                len(events),
            )
