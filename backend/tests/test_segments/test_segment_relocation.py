"""
tests/test_segments/test_segment_relocation.py

Moving or resizing a segment must not leave stale derived data behind:
  - the calibrated query point and measured free-flow speed belong to the old location;
  - route totals must follow the new length.
"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.route import Route, RouteSegment
from app.models.segment import TrafficSegment
from app.repositories.alert_repository import AlertRepository
from app.repositories.camera_repository import CameraRepository
from app.repositories.reading_repository import ReadingRepository
from app.repositories.segment_repository import SegmentRepository
from app.schemas.segment import SegmentUpdate
from app.services.segment_service import SegmentService


def _service(db: AsyncSession) -> SegmentService:
    return SegmentService(SegmentRepository(db), CameraRepository(db), ReadingRepository(db), AlertRepository(db))


async def _segment(db: AsyncSession, name: str, length: float, **kw) -> TrafficSegment:
    seg = TrafficSegment(
        name=name, start_point="a", end_point="b", start_latitude=18.5987, start_longitude=73.7619,
        end_latitude=18.5937, end_longitude=73.7675, length_km=length, speed_limit_kmh=80, **kw,
    )
    db.add(seg)
    await db.flush()
    return seg


async def test_moving_endpoints_clears_the_calibrated_point_and_free_flow(test_db: AsyncSession) -> None:
    seg = await _segment(test_db, "Wakad Bridge to Sayaji", 1.05,
                         probe_latitude=18.596, probe_longitude=73.764, free_flow_speed_kmh=21.0)
    updated = await _service(test_db).update_segment(
        seg.id, SegmentUpdate(start_latitude=18.59948, start_longitude=73.75493)
    )
    assert (updated.probe_latitude, updated.probe_longitude, updated.free_flow_speed_kmh) == (None, None, None)
    assert updated.query_point == updated.midpoint


async def test_other_edits_keep_the_calibrated_point(test_db: AsyncSession) -> None:
    seg = await _segment(test_db, "Bhumkar to Wakad Bridge", 0.9,
                         probe_latitude=18.6, probe_longitude=73.755, free_flow_speed_kmh=53.0)
    updated = await _service(test_db).update_segment(seg.id, SegmentUpdate(name="Bhumkar to Sayaji", speed_limit_kmh=60))
    assert (updated.probe_latitude, updated.free_flow_speed_kmh) == (18.6, 53.0)


async def test_length_change_retotals_routes_containing_the_segment(test_db: AsyncSession) -> None:
    a = await _segment(test_db, "Sayaji to Wakad Bridge", 1.05)
    b = await _segment(test_db, "Wakad Bridge to Balewadi", 1.86)
    other = await _segment(test_db, "Elsewhere", 4.0)
    corridor = Route(name="Corridor", origin_name="x", destination_name="y", total_distance_km=2.91)
    unrelated = Route(name="Unrelated", origin_name="x", destination_name="y", total_distance_km=4.0)
    test_db.add_all([corridor, unrelated])
    await test_db.flush()
    test_db.add_all([
        RouteSegment(route_id=corridor.id, segment_id=a.id, sequence_order=1),
        RouteSegment(route_id=corridor.id, segment_id=b.id, sequence_order=2),
        RouteSegment(route_id=unrelated.id, segment_id=other.id, sequence_order=1),
    ])
    await test_db.flush()

    await _service(test_db).update_segment(b.id, SegmentUpdate(length_km=2.45))

    await test_db.refresh(corridor)
    await test_db.refresh(unrelated)
    assert corridor.total_distance_km == 3.5  # 1.05 + 2.45
    assert unrelated.total_distance_km == 4.0
