"""
tests/test_ingestion/test_probe_calibration.py

Snapping live-traffic query points onto the road (migration 0018). No network:
TomTom Routing and Flow Segment Data are served by httpx.MockTransport.
"""
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import Base
from app.models.segment import TrafficSegment
from app.services.probe_calibration import calibrate_segment, frc_rank, haversine_km, point_along
from app.services.tomtom_provider import TomTomTrafficProvider

KEY = "test-tomtom-key-123"
START, END = (18.5987, 73.7619), (18.5937, 73.7675)
MIDPOINT = ((START[0] + END[0]) / 2, (START[1] + END[1]) / 2)
# The road bends: its middle is not the straight-line midpoint.
ROAD = [START, (18.6010, 73.7650), END]


def segment(**kw) -> TrafficSegment:
    base = dict(
        name="Wakad Bridge to Sayaji", start_point="a", end_point="b",
        start_latitude=START[0], start_longitude=START[1], end_latitude=END[0], end_longitude=END[1],
        length_km=1.05, speed_limit_kmh=80,
    )
    return TrafficSegment(**{**base, **kw})


def tomtom(road=ROAD, route_m=1100, frc_at=None):
    """Mock TomTom: routing returns `road`; flow returns FRC4 (side street) at the
    straight-line midpoint and FRC1 (arterial) anywhere else unless `frc_at` says otherwise."""
    calls = {"route": 0, "flow": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if "/routing/1/calculateRoute/" in request.url.path:
            calls["route"] += 1
            return httpx.Response(200, json={"routes": [{
                "summary": {"lengthInMeters": route_m, "travelTimeInSeconds": 120},
                "legs": [{"points": [{"latitude": a, "longitude": b} for a, b in road]}],
            }]})
        calls["flow"] += 1
        lat, lon = map(float, request.url.params["point"].split(","))
        if frc_at:
            frc, free = frc_at((lat, lon))
        elif abs(lat - MIDPOINT[0]) < 1e-5 and abs(lon - MIDPOINT[1]) < 1e-5:
            frc, free = "FRC4", 21
        else:
            frc, free = "FRC1", 55
        return httpx.Response(200, json={"flowSegmentData": {
            "frc": frc, "currentSpeed": free, "freeFlowSpeed": free, "confidence": 1.0, "roadClosure": False,
        }})

    return httpx.MockTransport(handler), calls


def provider(transport) -> TomTomTrafficProvider:
    async def no_sleep(_):
        return None
    return TomTomTrafficProvider(None, api_key=KEY, transport=transport, sleep=no_sleep)  # type: ignore[arg-type]


def test_point_along_follows_the_polyline_by_distance() -> None:
    line = [(0.0, 0.0), (0.0, 1.0), (0.0, 3.0)]  # 1 + 2 degrees of longitude on the equator
    assert point_along(line, 0.0) == (0.0, 0.0)
    assert point_along(line, 1.0) == (0.0, 3.0)
    lat, lon = point_along(line, 0.5)
    assert lat == 0.0 and lon == pytest.approx(1.5, abs=1e-6)


def test_frc_rank() -> None:
    assert frc_rank("FRC0") < frc_rank("FRC2") < frc_rank("FRC6") < frc_rank(None)


async def test_side_street_midpoint_is_moved_onto_the_road() -> None:
    """The live case: the midpoint matched a local road (FRC4, 21 km/h)."""
    transport, calls = tomtom()
    p = provider(transport)
    async with p.client() as client:
        r = await calibrate_segment(p, client, segment())
    assert r.decision == "update"
    assert (r.current_frc, r.proposed_frc) == ("FRC4", "FRC1")
    assert r.proposed_free_flow == 55
    assert haversine_km(r.proposed_point, MIDPOINT) > 0.05  # really moved
    assert calls == {"route": 1, "flow": 4}  # current + 3 candidates


async def test_a_point_on_a_more_important_road_is_kept() -> None:
    transport, _ = tomtom(frc_at=lambda pt: ("FRC0", 90) if pt == (18.6, 73.76) else ("FRC3", 40))
    p = provider(transport)
    async with p.client() as client:
        r = await calibrate_segment(p, client, segment(probe_latitude=18.6, probe_longitude=73.76))
    assert r.decision == "keep"
    assert r.current_frc == "FRC0"


async def test_routing_detour_is_skipped_not_guessed() -> None:
    transport, calls = tomtom(route_m=9000)  # 9 km route for a ~1 km segment
    p = provider(transport)
    async with p.client() as client:
        r = await calibrate_segment(p, client, segment())
    assert r.decision == "skip" and "detour" in r.reason
    assert r.proposed_point is None
    assert calls["flow"] == 1  # no candidates queried


def test_query_point_prefers_the_calibrated_point() -> None:
    seg = segment()
    assert seg.query_point == seg.midpoint
    seg.probe_latitude, seg.probe_longitude = 18.601, 73.765
    assert seg.query_point == (18.601, 73.765)


async def test_live_provider_queries_the_calibrated_point(tmp_path: Path) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'p.db'}", poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        s.add(segment(probe_latitude=18.601, probe_longitude=73.765))
        await s.commit()

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params["point"])
        return httpx.Response(200, json={"flowSegmentData": {
            "frc": "FRC1", "currentSpeed": 50, "freeFlowSpeed": 55, "confidence": 1.0, "roadClosure": False,
        }})

    async with factory() as s:
        await TomTomTrafficProvider(s, api_key=KEY, transport=httpx.MockTransport(handler)).get_current_readings()
    await engine.dispose()
    assert seen == ["18.601000,73.765000"]


async def test_major_road_limit_on_a_local_road_is_flagged() -> None:
    """Live case: an 80 km/h segment whose endpoints only reach local streets."""
    transport, _ = tomtom(frc_at=lambda pt: ("FRC4", 23))
    p = provider(transport)
    async with p.client() as client:
        r = await calibrate_segment(p, client, segment())
    assert "check the endpoint coordinates or the limit" in r.warning

    transport, _ = tomtom()  # reaches an arterial: no warning
    p = provider(transport)
    async with p.client() as client:
        assert (await calibrate_segment(p, client, segment())).warning == ""
