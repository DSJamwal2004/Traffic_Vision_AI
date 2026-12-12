"""
tests/test_travel_time/test_maps_integration.py

AUDIT-021: the OSRM maps adapter is wired into route travel-time estimates
(opt-in). Live readings still win; the provider's free-flow time replaces the
speed-limit fallback; results are cached; provider errors fall back safely.
No network calls are made (fake provider).
"""
import datetime
from datetime import UTC

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

import app.services.route_service as route_service_module
from app.adapters.maps_adapter import RouteInfo
from app.core.config import settings
from app.core.exceptions import MapsProviderError
from app.models.route import Route
from app.models.segment import CongestionLevel, TrafficSegment
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.reading_repository import ReadingRepository
from app.repositories.route_repository import RouteRepository
from app.repositories.segment_repository import SegmentRepository
from app.services.route_service import RouteService


class FakeProvider:
    def __init__(self, minutes: float = 6.0, fail: bool = False) -> None:
        self.calls = 0
        self.minutes, self.fail = minutes, fail

    async def get_route(self, *, origin_lat, origin_lng, dest_lat, dest_lng) -> RouteInfo:  # noqa: ANN001
        self.calls += 1
        if self.fail:
            raise MapsProviderError("OSRM request failed: timeout")
        return RouteInfo(distance_meters=6000.0, duration_seconds=self.minutes * 60)


@pytest.fixture(autouse=True)
def _clear_cache():
    route_service_module._MAPS_CACHE.clear()
    route_service_module._MAPS_OPEN_UNTIL = 0.0
    yield
    route_service_module._MAPS_CACHE.clear()
    route_service_module._MAPS_OPEN_UNTIL = 0.0


async def _route(db: AsyncSession) -> Route:
    live = TrafficSegment(name="Live", start_point="Alpha", end_point="Bravo", start_latitude=18.50,
                          start_longitude=73.80, end_latitude=18.51, end_longitude=73.81, length_km=5.0,
                          speed_limit_kmh=50)
    quiet = TrafficSegment(name="Quiet", start_point="Bravo", end_point="Charlie", start_latitude=18.51,
                           start_longitude=73.81, end_latitude=18.52, end_longitude=73.82, length_km=6.0,
                           speed_limit_kmh=60)
    db.add_all([live, quiet])
    route = Route(name="R", origin_name="Alpha", destination_name="Charlie", total_distance_km=11.0)
    db.add(route)
    await db.commit()
    repo = RouteRepository(db)
    await repo.add_segment(route_id=route.id, segment_id=live.id, sequence_order=1)
    await repo.add_segment(route_id=route.id, segment_id=quiet.id, sequence_order=2)
    await ReadingRepository(db).create(segment_id=live.id, vehicle_count=50, average_speed_kmh=25.0,
                                       congestion_level=CongestionLevel.HEAVY, occupancy_percent=None,
                                       recorded_at=datetime.datetime.now(UTC))
    await db.commit()
    return route


def _service(db: AsyncSession, provider) -> RouteService:  # noqa: ANN001
    return RouteService(RouteRepository(db), SegmentRepository(db), ReadingRepository(db),
                        PredictionRepository(db), maps_adapter=provider)


async def test_provider_time_replaces_speed_limit_fallback_only(test_db: AsyncSession) -> None:
    route = await _route(test_db)
    provider = FakeProvider(minutes=9.0)
    estimate = await _service(test_db, provider).estimate_travel_time(route.id)
    by_name = {s.segment_name: s for s in estimate.segment_estimates}
    assert by_name["Live"].data_source == "reading" and by_name["Live"].estimated_minutes == pytest.approx(12.0)
    assert by_name["Quiet"].data_source == "maps_provider" and by_name["Quiet"].estimated_minutes == pytest.approx(9.0)
    assert provider.calls == 1  # never called for segments with live readings


async def test_provider_results_are_cached(test_db: AsyncSession) -> None:
    route = await _route(test_db)
    provider = FakeProvider()
    for _ in range(3):
        await _service(test_db, provider).estimate_travel_time(route.id)
    assert provider.calls == 1


async def test_provider_errors_fall_back_to_speed_limit(test_db: AsyncSession) -> None:
    route = await _route(test_db)
    estimate = await _service(test_db, FakeProvider(fail=True)).estimate_travel_time(route.id)
    quiet = next(s for s in estimate.segment_estimates if s.segment_name == "Quiet")
    assert quiet.data_source == "speed_limit" and quiet.estimated_minutes == pytest.approx(6.0)


async def test_maps_routing_is_off_by_default(test_db: AsyncSession) -> None:
    from app.dependencies.routes import get_route_service

    assert settings.maps_routing_enabled is False
    assert (await get_route_service(test_db))._maps is None


async def test_enabling_wires_the_osrm_adapter(test_db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.adapters.maps_adapter import OSRMAdapter
    from app.dependencies.routes import get_route_service

    monkeypatch.setattr(settings, "maps_routing_enabled", True)
    assert isinstance((await get_route_service(test_db))._maps, OSRMAdapter)


async def test_provider_outage_opens_a_process_wide_circuit(test_db: AsyncSession) -> None:
    """After one failure no further provider calls are made for 60 s, even by new
    requests for other segments (bounds the cost of an outage)."""
    route = await _route(test_db)
    failing = FakeProvider(fail=True)
    await _service(test_db, failing).estimate_travel_time(route.id)
    route_service_module._MAPS_CACHE.clear()          # a different/uncached segment ...
    healthy = FakeProvider()
    estimate = await _service(test_db, healthy).estimate_travel_time(route.id)
    assert failing.calls == 1 and healthy.calls == 0  # ... still not attempted while open
    assert all(s.data_source != "maps_provider" for s in estimate.segment_estimates)
    route_service_module._MAPS_OPEN_UNTIL = 0.0        # circuit closes after the window
    await _service(test_db, healthy).estimate_travel_time(route.id)
    assert healthy.calls == 1
