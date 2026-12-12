"""AUDIT-014: operator-run retention for raw readings."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel, TrafficSegment
from scripts.prune_readings import prune

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


async def _seed(db: AsyncSession) -> tuple[uuid.UUID, uuid.UUID]:
    ids = []
    for name in ("Active", "Quiet"):
        seg = TrafficSegment(name=name, start_point="aa", end_point="bb", start_latitude=1, start_longitude=1,
                             end_latitude=2, end_longitude=2, length_km=1, speed_limit_kmh=60)
        db.add(seg)
        await db.flush()
        ids.append(seg.id)
    active, quiet = ids
    for days in (1, 10, 40, 100, 200):  # active segment: recent and old readings
        db.add(TrafficReading(segment_id=active, vehicle_count=1, average_speed_kmh=50,
                              congestion_level=CongestionLevel.FREE_FLOW, recorded_at=NOW - timedelta(days=days)))
    for days in (300, 400):  # quiet segment: only old readings
        db.add(TrafficReading(segment_id=quiet, vehicle_count=1, average_speed_kmh=50,
                              congestion_level=CongestionLevel.FREE_FLOW, recorded_at=NOW - timedelta(days=days)))
    await db.commit()
    return active, quiet


async def _count(db: AsyncSession, segment_id: uuid.UUID) -> int:
    return (await db.execute(select(func.count()).select_from(TrafficReading)
                             .where(TrafficReading.segment_id == segment_id))).scalar_one()


async def test_dry_run_changes_nothing(fk_test_db: AsyncSession) -> None:
    active, quiet = await _seed(fk_test_db)
    summary = await prune(fk_test_db.info["session_factory"], older_than_days=30, apply=False, now=NOW)
    assert summary == {"cutoff": (NOW - timedelta(days=30)).isoformat(), "eligible": 4, "deleted": 0, "applied": False}
    assert await _count(fk_test_db, active) == 5 and await _count(fk_test_db, quiet) == 2


async def test_apply_deletes_old_rows_in_batches_but_keeps_latest_per_segment(fk_test_db: AsyncSession) -> None:
    active, quiet = await _seed(fk_test_db)
    summary = await prune(fk_test_db.info["session_factory"], older_than_days=30, apply=True, batch_size=1, now=NOW)
    assert summary["deleted"] == 4
    fk_test_db.expire_all()
    assert await _count(fk_test_db, active) == 2  # 1 and 10 days old remain
    assert await _count(fk_test_db, quiet) == 1   # its newest (300 days) is kept


async def test_refuses_zero_day_retention(fk_test_db: AsyncSession) -> None:
    with pytest.raises(ValueError):
        await prune(fk_test_db.info["session_factory"], older_than_days=0, apply=True, now=NOW)
