from datetime import datetime, timedelta, timezone
import uuid
from collections.abc import Sequence

from app.core.config import settings
from app.core.exceptions import DuplicateReadingError, ReadingNotFoundError, SegmentNotFoundError, InvalidReadingTimeError, InvalidDateRangeError
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel
from app.repositories.reading_repository import ReadingRepository
from app.repositories.segment_repository import SegmentRepository
from app.schemas.reading import ReadingCreate


from app.services.alert_evaluator import AlertEvaluatorService

class ReadingService:
    def __init__(
        self, reading_repo: ReadingRepository, segment_repo: SegmentRepository, alert_evaluator: AlertEvaluatorService | None = None
    ) -> None:
        self.reading_repo = reading_repo
        self.segment_repo = segment_repo
        self.alert_evaluator = alert_evaluator

    async def submit_reading(self, data: ReadingCreate) -> TrafficReading:
        segment = await self.segment_repo.get_by_id(data.segment_id)
        if not segment:
            raise SegmentNotFoundError(data.segment_id)

        # Ensure recorded_at is timezone-aware before comparison
        now = datetime.now(timezone.utc)
        recorded_at_utc = data.recorded_at
        if recorded_at_utc.tzinfo is None:
            recorded_at_utc = recorded_at_utc.replace(tzinfo=timezone.utc)

        if recorded_at_utc > now:
            raise InvalidReadingTimeError()

        # AUDIT-025 (non-destructive part): reject an exact duplicate observation
        # (same segment and timestamp), e.g. a client retry. A database-level
        # unique key would first require cleaning existing duplicates.
        # Normalise to UTC so the same instant compares (and is stored) identically
        # on every database (SQLite drops the offset of aware datetimes).
        recorded_at_utc = recorded_at_utc.astimezone(timezone.utc)
        if self.alert_evaluator:
            # Serialise concurrent submissions for this segment (PostgreSQL advisory
            # lock held until commit; no-op on SQLite) so two identical concurrent
            # requests cannot both pass the duplicate check. Re-entrant with the
            # lock taken later for alert evaluation.
            await self.alert_evaluator.alert_service.alert_repo.lock_segment_for_alert_evaluation(data.segment_id)
        if await self.reading_repo.exists_at(data.segment_id, recorded_at_utc):
            raise DuplicateReadingError(data.segment_id, recorded_at_utc)

        reading = await self.reading_repo.create(
            segment_id=data.segment_id,
            vehicle_count=data.vehicle_count,
            average_speed_kmh=data.average_speed_kmh,
            congestion_level=data.congestion_level,
            occupancy_percent=data.occupancy_percent,
            recorded_at=recorded_at_utc,
        )

        if self.alert_evaluator and await self._drives_live_alert_state(reading, recorded_at_utc, now):
            await self.alert_evaluator.evaluate_reading(reading)

        return reading

    async def _drives_live_alert_state(
        self, reading: TrafficReading, recorded_at_utc: datetime, now: datetime
    ) -> bool:
        """
        Only a fresh reading that is the newest for its segment may change live
        alert state; back-filled historical readings are stored only (AUDIT-010).
        """
        max_age = timedelta(minutes=settings.alert_evaluation_max_reading_age_minutes)
        if now - recorded_at_utc > max_age:
            return False
        # Take the per-segment evaluation lock BEFORE reading "the newest reading",
        # so a concurrent ingestion tick cannot commit a newer reading + alert
        # between this check and the evaluation (the lock is re-entrant and
        # held until commit; no-op on SQLite).
        await self.alert_evaluator.alert_service.alert_repo.lock_segment_for_alert_evaluation(reading.segment_id)
        latest = await self.reading_repo.get_latest_for_segment(reading.segment_id)
        if latest is None or latest.id == reading.id:
            return True
        latest_at = latest.recorded_at
        if latest_at.tzinfo is None:
            latest_at = latest_at.replace(tzinfo=timezone.utc)
        return recorded_at_utc >= latest_at

    async def list_readings(
        self,
        segment_id: uuid.UUID | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
        congestion_level: CongestionLevel | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[TrafficReading]:
        if from_dt and to_dt and from_dt >= to_dt:
            raise InvalidDateRangeError()

        if segment_id:
            segment = await self.segment_repo.get_by_id(segment_id)
            if not segment:
                raise SegmentNotFoundError(segment_id)

        return await self.reading_repo.get_all(
            segment_id=segment_id,
            from_dt=from_dt,
            to_dt=to_dt,
            congestion_level=congestion_level,
            skip=skip,
            limit=limit,
        )

    async def get_reading(self, reading_id: int) -> TrafficReading:
        reading = await self.reading_repo.get_by_id(reading_id)
        if not reading:
            raise ReadingNotFoundError(reading_id)
        return reading
