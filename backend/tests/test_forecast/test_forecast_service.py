"""
tests/test_forecast/test_forecast_service.py

Integration tests for PredictionService.run_forecast using a real SQLite DB.
"""
import datetime
import uuid
from datetime import UTC, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientReadingsError, SegmentNotFoundError
from app.models.prediction import PredictionStatus
from app.models.segment import CongestionLevel, TrafficSegment
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.reading_repository import ReadingRepository
from app.repositories.segment_repository import SegmentRepository
from app.services.prediction_service import PredictionService


@pytest_asyncio.fixture
async def segment(test_db: AsyncSession) -> TrafficSegment:
    seg = TrafficSegment(
        name="Forecast Segment",
        start_point="X",
        end_point="Y",
        start_latitude=40.0,
        start_longitude=-73.0,
        end_latitude=40.1,
        end_longitude=-73.1,
        length_km=3.0,
        speed_limit_kmh=60,
    )
    test_db.add(seg)
    await test_db.commit()
    await test_db.refresh(seg)
    return seg


async def _seed_readings(
    test_db: AsyncSession,
    segment_id: uuid.UUID,
    count: int = 20,
) -> None:
    """Create `count` synthetic readings for training."""
    reading_repo = ReadingRepository(test_db)
    base = datetime.datetime.now(UTC)
    for i in range(count):
        congestion = [
            CongestionLevel.FREE_FLOW,
            CongestionLevel.LIGHT,
            CongestionLevel.MODERATE,
            CongestionLevel.HEAVY,
            CongestionLevel.STANDSTILL,
        ][i % 5]
        await reading_repo.create(
            segment_id=segment_id,
            vehicle_count=20 + i * 3,
            average_speed_kmh=10.0 + i * 3.0,
            congestion_level=congestion,
            occupancy_percent=0.1 + (i % 10) * 0.08,
            # 5-minute cadence: forecasts need data in each of the last 12 five-minute
            # intervals (AUDIT-005); hourly-spaced history is rejected.
            recorded_at=base - timedelta(minutes=5 * i),
        )
    await test_db.commit()


def _service(test_db: AsyncSession) -> PredictionService:
    return PredictionService(
        PredictionRepository(test_db),
        SegmentRepository(test_db),
        ReadingRepository(test_db),
    )


class TestRunForecast:
    async def test_run_forecast_completes(
        self, test_db: AsyncSession, segment: TrafficSegment
    ) -> None:
        await _seed_readings(test_db, segment.id, count=20)
        service = _service(test_db)
        prediction = await service.run_forecast(segment_id=segment.id, horizon_minutes=60)
        assert prediction.status == PredictionStatus.COMPLETED
        assert prediction.predicted_congestion_level is not None
        assert prediction.predicted_avg_speed_kmh >= 0.0
        assert prediction.model_version is not None
        assert prediction.model_version.startswith("rf-")

    async def test_run_forecast_insufficient_data_raises(
        self, test_db: AsyncSession, segment: TrafficSegment
    ) -> None:
        # Only 2 readings — below MIN_TRAINING_SAMPLES
        await _seed_readings(test_db, segment.id, count=2)
        service = _service(test_db)
        with pytest.raises(InsufficientReadingsError):
            await service.run_forecast(segment_id=segment.id, horizon_minutes=30)

    async def test_run_forecast_bad_segment_raises(self, test_db: AsyncSession) -> None:
        service = _service(test_db)
        with pytest.raises(SegmentNotFoundError):
            await service.run_forecast(segment_id=uuid.uuid4(), horizon_minutes=60)

    async def test_run_forecast_horizon_affects_prediction_for(
        self, test_db: AsyncSession, segment: TrafficSegment
    ) -> None:
        await _seed_readings(test_db, segment.id, count=15)
        service = _service(test_db)
        before = datetime.datetime.now(UTC)
        prediction = await service.run_forecast(segment_id=segment.id, horizon_minutes=30)
        assert prediction.horizon_minutes == 30
        # prediction_for should be roughly 30 min from now
        diff = prediction.prediction_for.replace(tzinfo=UTC) - before
        assert 25 <= diff.total_seconds() / 60 <= 35

    async def test_run_forecast_rejects_unsupported_horizon(
        self, test_db: AsyncSession, segment: TrafficSegment
    ) -> None:
        """A 120-minute request used to be answered by the 60-minute model but stored
        as a +120-minute forecast. Only trained horizons are accepted now."""
        from app.core.exceptions import UnsupportedForecastHorizonError

        await _seed_readings(test_db, segment.id, count=15)
        with pytest.raises(UnsupportedForecastHorizonError):
            await _service(test_db).run_forecast(segment_id=segment.id, horizon_minutes=120)

    async def test_run_forecast_reports_missing_models_as_unavailable(
        self, test_db: AsyncSession, segment: TrafficSegment, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from app.core.exceptions import ForecastModelsUnavailableError
        from app.ml.model_registry import ModelArtifactNotFoundError, ModelRegistry

        def missing(*_a, **_k):
            raise ModelArtifactNotFoundError("speed_model_h15_v1.joblib missing")

        monkeypatch.setattr(ModelRegistry, "get_instance", classmethod(lambda cls, *a, **k: missing()))
        await _seed_readings(test_db, segment.id, count=15)
        with pytest.raises(ForecastModelsUnavailableError):
            await _service(test_db).run_forecast(segment_id=segment.id, horizon_minutes=15)

    async def test_run_forecast_persisted_in_db(
        self, test_db: AsyncSession, segment: TrafficSegment
    ) -> None:
        await _seed_readings(test_db, segment.id, count=20)
        service = _service(test_db)
        prediction = await service.run_forecast(segment_id=segment.id, horizon_minutes=60)
        # Verify it was persisted
        repo = PredictionRepository(test_db)
        retrieved = await repo.get_by_id(prediction.id)
        assert retrieved is not None
        assert retrieved.status == PredictionStatus.COMPLETED



# ── AUDIT-005: cadence and freshness ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_run_forecast_rejects_gappy_history_without_creating_a_prediction(
    test_db: AsyncSession, segment: TrafficSegment
) -> None:
    """Twenty hourly readings used to be accepted and silently treated as a
    60-minute, 5-minute-step window. They are now rejected before a prediction
    record is created."""
    from sqlalchemy import func, select

    from app.core.exceptions import InsufficientReadingsError
    from app.models.prediction import TrafficPrediction

    repo = ReadingRepository(test_db)
    now = datetime.datetime.now(UTC)
    for i in range(20):
        await repo.create(segment_id=segment.id, vehicle_count=50, average_speed_kmh=40.0,
                          congestion_level=CongestionLevel.MODERATE, occupancy_percent=None, recorded_at=now - timedelta(hours=i))
    await test_db.commit()
    with pytest.raises(InsufficientReadingsError) as info:
        await _service(test_db).run_forecast(segment.id, 15)
    assert "5-minute" in str(info.value)
    assert (await test_db.execute(select(func.count()).select_from(TrafficPrediction))).scalar_one() == 0


@pytest.mark.asyncio
async def test_run_forecast_rejects_stale_history(test_db: AsyncSession, segment: TrafficSegment) -> None:
    from app.core.exceptions import InsufficientReadingsError

    repo = ReadingRepository(test_db)
    old = datetime.datetime.now(UTC) - timedelta(hours=3)
    for i in range(12):
        await repo.create(segment_id=segment.id, vehicle_count=50, average_speed_kmh=40.0,
                          congestion_level=CongestionLevel.MODERATE, occupancy_percent=None, recorded_at=old - timedelta(minutes=5 * i))
    await test_db.commit()
    with pytest.raises(InsufficientReadingsError):
        await _service(test_db).run_forecast(segment.id, 15)
