"""
tests/test_ingestion/test_tomtom_provider.py

TomTom Traffic API provider. No network: every request goes to httpx.MockTransport,
with responses shaped like the documented Flow Segment Data JSON (service v4).
"""
import logging
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.database import Base
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel, SegmentStatus, TrafficSegment
from app.services.ingestion_runner import IngestionRunner
from app.services.provider_factory import provider_factory_from_settings
from app.services.tomtom_provider import (
    TomTomAuthError,
    TomTomTrafficProvider,
    TrafficProviderError,
    estimate_volume_and_occupancy,
)
from app.services.traffic_provider import SimulatedTrafficProvider

KEY = "test-tomtom-key-123"


def flow(current: float, free: float, confidence: float = 0.95, closed: bool = False) -> dict:
    return {
        "flowSegmentData": {
            "-version": "traffic-service 2.0.004",
            "frc": "FRC2",
            "currentSpeed": current,
            "freeFlowSpeed": free,
            "currentTravelTime": 153,
            "freeFlowTravelTime": 90,
            "confidence": confidence,
            "roadClosure": closed,
            "coordinates": {"coordinate": [{"latitude": 18.55, "longitude": 73.75}]},
        }
    }


@pytest.fixture
async def db(tmp_path: Path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'tt.db'}", poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        # Two active segments with distinct midpoints, plus one closed for maintenance.
        for i, status in enumerate([SegmentStatus.ACTIVE, SegmentStatus.ACTIVE, SegmentStatus.UNDER_MAINTENANCE]):
            s.add(TrafficSegment(
                name=f"seg {i}", start_point="a", end_point="b",
                start_latitude=18.50 + i * 0.1, start_longitude=73.70,
                end_latitude=18.60 + i * 0.1, end_longitude=73.80,
                length_km=1.0, speed_limit_kmh=60, status=status,
            ))
        await s.commit()
    yield factory
    await engine.dispose()


def provider(session, handler, **kw) -> TomTomTrafficProvider:
    async def no_sleep(_):
        return None
    return TomTomTrafficProvider(
        session, api_key=KEY, transport=httpx.MockTransport(handler), sleep=no_sleep, **kw
    )


async def test_request_follows_the_documented_api_shape(db) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=flow(45, 60))

    async with db() as s:
        readings = await provider(s, handler).get_current_readings()

    assert len(readings) == 2  # only ACTIVE segments are queried
    req = seen[0]
    assert req.method == "GET"
    assert req.url.host == "api.tomtom.com"
    assert req.url.path == "/traffic/services/4/flowSegmentData/absolute/10/json"
    assert req.url.params["key"] == KEY
    assert req.url.params["unit"] == "kmph"
    points = sorted(r.url.params["point"] for r in seen)
    assert points == ["18.550000,73.750000", "18.650000,73.750000"]  # segment midpoints


async def test_speeds_map_to_readings_and_congestion(db) -> None:
    async with db() as s:
        readings = await provider(s, lambda r: httpx.Response(200, json=flow(15, 60))).get_current_readings()
    r = readings[0]
    assert r.average_speed_kmh == 15.0
    assert r.congestion_level == CongestionLevel.HEAVY  # same speed/limit taxonomy as forecasts
    assert r.vehicle_count > 0 and 0 < r.occupancy_percent <= 100


async def test_road_closure_with_stopped_traffic_is_standstill(db) -> None:
    async with db() as s:
        readings = await provider(s, lambda r: httpx.Response(200, json=flow(2, 60, closed=True))).get_current_readings()
    assert {r.average_speed_kmh for r in readings} == {0.0}
    assert {r.congestion_level for r in readings} == {CongestionLevel.STANDSTILL}


async def test_partial_closure_with_moving_traffic_keeps_the_measured_speed(db) -> None:
    """Seen live: roadClosure=true with traffic at 39 of a usual 40 km/h. Reading
    that as 0 km/h raised false critical standstill alerts at 3 am."""
    async with db() as s:
        readings = await provider(s, lambda r: httpx.Response(200, json=flow(39, 40, closed=True))).get_current_readings()
    assert {r.average_speed_kmh for r in readings} == {39.0}
    assert {r.congestion_level for r in readings} == {CongestionLevel.FREE_FLOW}


async def test_low_confidence_segments_are_skipped_not_invented(db) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json=flow(40, 60, confidence=0.9 if calls["n"] == 1 else 0.1))

    async with db() as s:
        readings = await provider(s, handler, max_concurrency=1).get_current_readings()
    assert len(readings) == 1


async def test_rate_limit_is_retried_then_succeeds(db) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"error": "Too many requests"})
        return httpx.Response(200, json=flow(50, 60))

    async with db() as s:
        readings = await provider(s, handler, max_concurrency=1).get_current_readings()
    assert len(readings) == 2
    assert calls["n"] == 3  # one retry, then one call per segment


async def test_all_segments_failing_raises_so_the_runner_backs_off(db) -> None:
    async with db() as s:
        with pytest.raises(TrafficProviderError):
            await provider(s, lambda r: httpx.Response(503)).get_current_readings()


async def test_rejected_key_fails_the_tick(db) -> None:
    async with db() as s:
        with pytest.raises(TomTomAuthError):
            await provider(s, lambda r: httpx.Response(403, json={"error": "Forbidden"})).get_current_readings()


async def test_api_key_never_reaches_the_logs(db, capsys: pytest.CaptureFixture[str]) -> None:
    """httpx logs full request URLs (with `key=`) at INFO; the app's logging setup must mute it."""
    from app.core.logging import setup_logging

    setup_logging()  # the app's real handler writes to stdout
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["point"].startswith("18.55"):
            return httpx.Response(500)
        return httpx.Response(200, json=flow(30, 60))

    async with db() as s:
        await provider(s, handler).get_current_readings()
    out = capsys.readouterr()
    logged = out.out + out.err
    assert "TomTom flow request failed" in logged  # the failure is logged...
    assert KEY not in logged  # ...without the request URL or key


async def test_runner_ingests_tomtom_readings_end_to_end(db) -> None:
    factory = partial(
        TomTomTrafficProvider, api_key=KEY,
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=flow(48, 60))),
    )
    runner = IngestionRunner(
        db, interval_seconds=300, lease_ttl_seconds=1200, owner_id="tt",
        provider_factory=factory, clock=lambda: datetime.now(UTC),
    )
    assert await runner.step() is True
    async with db() as s:
        rows = (await s.execute(select(TrafficReading))).scalars().all()
    assert len(rows) == 2 and {r.average_speed_kmh for r in rows} == {48.0}


async def test_congestion_is_judged_against_measured_free_flow_not_the_limit(db) -> None:
    """Seen live in Pune at night: roads flowing at their free-flow speed of
    ~26 km/h (60 km/h limit) were labelled MODERATE/HEAVY against the limit."""
    async with db() as s:
        readings = await provider(s, lambda r: httpx.Response(200, json=flow(26, 26))).get_current_readings()
        assert {r.congestion_level for r in readings} == {CongestionLevel.FREE_FLOW}
        assert {r.occupancy_percent for r in readings} == {0.0}

        readings = await provider(s, lambda r: httpx.Response(200, json=flow(9, 26))).get_current_readings()
        assert {r.congestion_level for r in readings} == {CongestionLevel.HEAVY}  # 35% of free flow


async def test_free_flow_speed_is_stored_on_the_segment_by_the_tick(db) -> None:
    factory = partial(
        TomTomTrafficProvider, api_key=KEY,
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=flow(30, 31))),
    )
    runner = IngestionRunner(
        db, interval_seconds=300, lease_ttl_seconds=1200, owner_id="tt",
        provider_factory=factory, clock=lambda: datetime.now(UTC),
    )
    assert await runner.step() is True
    async with db() as s:
        segs = (await s.execute(select(TrafficSegment).where(TrafficSegment.status == SegmentStatus.ACTIVE))).scalars().all()
    assert {seg.free_flow_speed_kmh for seg in segs} == {31.0}
    assert {seg.reference_speed_kmh for seg in segs} == {31.0}


def test_reference_speed_falls_back_to_the_posted_limit() -> None:
    seg = TrafficSegment(speed_limit_kmh=60)
    assert seg.reference_speed_kmh == 60.0
    seg.free_flow_speed_kmh = 28.0
    assert seg.reference_speed_kmh == 28.0


def test_volume_estimate_matches_the_simulator_relation() -> None:
    assert estimate_volume_and_occupancy(60, 60, 60) == (0, 0.0)  # free flow
    count, occ = estimate_volume_and_occupancy(60 * (1 - 0.7 * 0.5), 60, 60)
    assert count == 450 and occ == 50.0  # half capacity (60 km/h x 15)
    assert estimate_volume_and_occupancy(0, 60, 60)[1] == 100.0  # capped


def _settings(**kw) -> Settings:
    # Ignore the developer's backend/.env (it may hold a real TOMTOM_API_KEY).
    base = {"jwt_secret_key": "x" * 40, "app_env": "development", "_env_file": None}
    return Settings(**{**base, **kw})


@pytest.fixture(autouse=True)
def _no_tomtom_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("TOMTOM_API_KEY", "TRAFFIC_PROVIDER", "TRAFFIC_SIMULATION_INTERVAL_SECONDS"):
        monkeypatch.delenv(name, raising=False)


def test_settings_require_a_key_and_a_sane_interval() -> None:
    with pytest.raises(ValidationError, match="TOMTOM_API_KEY"):
        _settings(traffic_provider="tomtom")
    with pytest.raises(ValidationError, match="TRAFFIC_SIMULATION_INTERVAL_SECONDS"):
        _settings(traffic_provider="tomtom", tomtom_api_key=KEY, traffic_simulation_interval_seconds=15)
    ok = _settings(traffic_provider="tomtom", tomtom_api_key=KEY, traffic_simulation_interval_seconds=300)
    assert KEY not in repr(ok)  # SecretStr keeps the key out of reprs and error messages


def test_factory_selects_provider_from_settings() -> None:
    assert provider_factory_from_settings(_settings()) is SimulatedTrafficProvider
    f = provider_factory_from_settings(
        _settings(traffic_provider="tomtom", tomtom_api_key=KEY, traffic_simulation_interval_seconds=300)
    )
    assert f.func is TomTomTrafficProvider and f.keywords["api_key"] == KEY
