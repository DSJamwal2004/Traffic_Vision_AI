"""
tests/test_seed/test_seed_demo.py

AUDIT-003: demo seeding must not depend on a pre-existing user id, and optional
notification generation must never discard seeded predictions/alerts.

The ML engine is replaced by a deterministic stub: these tests target the
seed's transaction boundaries, not model quality (artifacts are covered by
tests/test_ml).
"""
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.alert import Alert
from app.models.notification import Notification
from app.models.prediction import PredictionStatus, TrafficPrediction
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel, TrafficSegment
from app.models.user import User, UserRole
from app.services.notification_service import NotificationService

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import seed_demo  # noqa: E402

CONGESTED = {"s1", "s2"}  # latest reading HEAVY / STANDSTILL -> alerts


class _StubEngine:
    def predict_forecast(self, readings, horizon_minutes, speed_limit_kmh, segment_id_int=0, **_serving):  # noqa: ANN001  (now, staleness, local offset)
        return {
            "predicted_avg_speed_kmh": 30.0,
            "predicted_vehicle_count": 100,
            "predicted_congestion_level": "MODERATE",
            "confidence_score": 0.8,
            "model_version": "stub-v1",
        }


@pytest.fixture(autouse=True)
def _stub_ml(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.prediction_service.PredictionEngine", _StubEngine)


async def _seed_infrastructure(db: AsyncSession) -> None:
    now = datetime.now(UTC)
    for key, name, *_ in seed_demo.SEGMENTS[:4]:
        seg_id = seed_demo.make_uuid(key)
        db.add(
            TrafficSegment(
                id=seg_id, name=name, start_point="a", end_point="b",
                start_latitude=18.5, start_longitude=73.7, end_latitude=18.6, end_longitude=73.8,
                length_km=1.0, speed_limit_kmh=60,
            )
        )
        await db.commit()  # readings reference the segment (FKs are enforced here)
        for i in range(12):
            level = CongestionLevel.FREE_FLOW
            if i == 11 and key in CONGESTED:
                level = CongestionLevel.STANDSTILL if key == "s1" else CongestionLevel.HEAVY
            db.add(
                TrafficReading(
                    segment_id=seg_id, vehicle_count=100, average_speed_kmh=40.0,
                    congestion_level=level, recorded_at=now - timedelta(minutes=5 * (11 - i)),
                )
            )
    await db.commit()


async def _count(db: AsyncSession, model) -> int:
    return (await db.execute(select(func.count()).select_from(model))).scalar_one()


def _factory(db: AsyncSession):
    return db.info["session_factory"]


async def test_seed_without_any_recipients(fk_test_db: AsyncSession) -> None:
    await _seed_infrastructure(fk_test_db)

    summary = await seed_demo.seed_predictions_and_alerts(_factory(fk_test_db))

    assert summary["predictions"] == 4 * 3
    assert summary["alerts"] == 2
    assert summary["notifications"] == 0
    assert "create_admin.py" in summary["notification_note"]
    assert await _count(fk_test_db, TrafficPrediction) == 12
    statuses = (await fk_test_db.execute(select(TrafficPrediction.status))).scalars().all()
    assert set(statuses) == {PredictionStatus.COMPLETED}
    assert await _count(fk_test_db, Alert) == 2
    assert await _count(fk_test_db, Notification) == 0


async def test_seed_notifies_existing_admin_and_controller(fk_test_db: AsyncSession) -> None:
    await _seed_infrastructure(fk_test_db)
    for email, role in [("a@seed.example.com", UserRole.ADMIN), ("t@seed.example.com", UserRole.TRAFFIC_CONTROLLER)]:
        fk_test_db.add(User(full_name="x", email=email, hashed_password=hash_password("Seeding123"), role=role))
    await fk_test_db.commit()

    summary = await seed_demo.seed_predictions_and_alerts(_factory(fk_test_db))

    assert summary["notifications"] == 2 * 2
    assert await _count(fk_test_db, Notification) == 4
    assert summary["notification_note"] == ""


async def test_seed_keeps_predictions_and_alerts_when_notifications_fail(
    fk_test_db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _seed_infrastructure(fk_test_db)
    fk_test_db.add(User(full_name="x", email="a@seed.example.com", hashed_password=hash_password("Seeding123"), role=UserRole.ADMIN))
    await fk_test_db.commit()

    async def _boom(self, alert):  # noqa: ANN001
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(NotificationService, "generate_notifications_for_alert", _boom)
    summary = await seed_demo.seed_predictions_and_alerts(_factory(fk_test_db))

    assert "failed" in summary["notification_note"]
    assert await _count(fk_test_db, TrafficPrediction) == 12
    assert await _count(fk_test_db, Alert) == 2
    assert await _count(fk_test_db, Notification) == 0
