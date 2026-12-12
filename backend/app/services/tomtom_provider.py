"""
app/services/tomtom_provider.py

Live traffic from the TomTom Traffic API (Flow Segment Data, service version 4).

For every active segment, one request is made at the segment's query point
(a calibrated point on the road, else the straight-line midpoint):

    GET {base}/traffic/services/4/flowSegmentData/absolute/{zoom}/json
        ?key=...&point={lat},{lon}&unit=kmph

The response gives `currentSpeed` and `freeFlowSpeed` (km/h), `confidence`
(0-1) and `roadClosure` (also set for partial closures, so the measured speed
wins unless traffic has stopped). TomTom does not report vehicle counts or occupancy, so
both are ESTIMATED from the speed drop with the same speed/volume relation the
simulator and demo seed use (speed = free-flow x (1 - 0.7 x volume ratio)).
That keeps the forecast inputs consistent; replace the estimate with camera
counts when they are available (see docs/real-time-data.md).

Failure policy: a segment whose request fails or whose data is below
`min_confidence` is skipped for that tick (no invented reading). If no segment
succeeds, TrafficProviderError is raised so the ingestion runner backs off.
"""
from __future__ import annotations

import asyncio
import random
from collections.abc import Callable

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.logging import get_logger
from app.ml.feature_engineering import classify_congestion
from app.models.segment import CongestionLevel, SegmentStatus, TrafficSegment
from app.schemas.traffic_ingestion import TrafficReadingInput
from app.services.traffic_provider import TrafficProvider

logger = get_logger(__name__)

FLOW_PATH = "/traffic/services/4/flowSegmentData/absolute/{zoom}/json"
DEFAULT_ZOOM = 10
REQUEST_TIMEOUT_SECONDS = 10.0
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
# Inverse of the simulator's relation speed = free_flow * (1 - SPEED_DROP_PER_VOLUME * ratio).
SPEED_DROP_PER_VOLUME = 0.7
MAX_VOLUME_RATIO = 1.5
CAPACITY_PER_KMH = 15  # simulator convention: capacity = speed_limit_kmh * 15
# A flagged closure counts as standstill only below this measured speed.
CLOSURE_STOPPED_KMH = 5.0


class TrafficProviderError(RuntimeError):
    """No usable readings were obtained in this tick."""


class TomTomAuthError(TrafficProviderError):
    """The API key was rejected (HTTP 403)."""


async def get_json_with_retry(
    client: httpx.AsyncClient,
    path: str,
    params: dict,
    *,
    sleep: Callable[[float], object] = asyncio.sleep,
) -> dict:
    """GET a TomTom endpoint: 403 -> TomTomAuthError; 429/5xx and transport errors retried with backoff."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = await client.get(path, params=params)
        except httpx.TransportError:
            if attempt == MAX_ATTEMPTS:
                raise
        else:
            if response.status_code == 403:
                raise TomTomAuthError("TomTom rejected the API key (HTTP 403).")
            if response.status_code not in RETRYABLE_STATUS:
                response.raise_for_status()
                return response.json()
            if attempt == MAX_ATTEMPTS:
                response.raise_for_status()
        # Exponential backoff with jitter: ~0.5 s, ~1 s.
        await sleep(0.5 * 2 ** (attempt - 1) * (1 + random.random() * 0.2))
    raise AssertionError("unreachable")  # pragma: no cover


def estimate_volume_and_occupancy(
    current_speed: float, free_flow_speed: float, speed_limit_kmh: int
) -> tuple[int, float]:
    """Vehicle count and occupancy % implied by the speed drop (estimates, see module docstring)."""
    if free_flow_speed <= 0:
        return 0, 0.0
    ratio = (1.0 - current_speed / free_flow_speed) / SPEED_DROP_PER_VOLUME
    ratio = min(MAX_VOLUME_RATIO, max(0.0, ratio))
    vehicle_count = int(round(ratio * speed_limit_kmh * CAPACITY_PER_KMH))
    occupancy = round(min(100.0, ratio * 100.0), 2)
    return vehicle_count, occupancy


class TomTomTrafficProvider(TrafficProvider):
    def __init__(
        self,
        session: AsyncSession,
        *,
        api_key: str,
        base_url: str = "https://api.tomtom.com",
        zoom: int = DEFAULT_ZOOM,
        min_confidence: float = 0.3,
        max_concurrency: int = 4,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], object] = asyncio.sleep,
    ) -> None:
        if not api_key:
            raise ValueError("TomTom provider needs an API key (TOMTOM_API_KEY).")
        self.session = session
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._path = FLOW_PATH.format(zoom=zoom)
        self._min_confidence = min_confidence
        self._max_concurrency = max_concurrency
        self._transport = transport  # tests inject httpx.MockTransport
        self._sleep = sleep

    def use_session(self, session: AsyncSession) -> None:
        self.session = session

    async def _active_segments(self) -> list[TrafficSegment]:
        result = await self.session.execute(
            select(TrafficSegment).where(
                TrafficSegment.status == SegmentStatus.ACTIVE,
                TrafficSegment.deleted_at.is_(None),
            )
        )
        return list(result.scalars().all())

    async def fetch_flow(self, client: httpx.AsyncClient, lat: float, lon: float) -> dict:
        """Flow Segment Data for one point (`flowSegmentData` object)."""
        params = {"key": self._api_key, "point": f"{lat:.6f},{lon:.6f}", "unit": "kmph"}
        body = await get_json_with_retry(client, self._path, params, sleep=self._sleep)
        return body["flowSegmentData"]

    async def calculate_route(
        self, client: httpx.AsyncClient, start: tuple[float, float], end: tuple[float, float]
    ) -> dict:
        """Routing API v1: the fastest path between two points, ignoring live traffic (`routes[0]`)."""
        path = (
            f"/routing/1/calculateRoute/{start[0]:.6f},{start[1]:.6f}:{end[0]:.6f},{end[1]:.6f}/json"
        )
        params = {"key": self._api_key, "traffic": "false", "routeType": "fastest"}
        body = await get_json_with_retry(client, path, params, sleep=self._sleep)
        return body["routes"][0]

    def client(self) -> httpx.AsyncClient:
        """An HTTP client for this provider's base URL (callers close it)."""
        return httpx.AsyncClient(
            base_url=self._base_url,
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=self._transport,
            headers={"Accept-Encoding": "gzip"},
        )

    def _to_reading(self, segment: TrafficSegment, flow: dict) -> TrafficReadingInput | None:
        confidence = float(flow.get("confidence", 0.0))
        if confidence < self._min_confidence:
            logger.info(
                "TomTom data below confidence threshold; segment skipped this tick | segment=%s | confidence=%.2f",
                segment.id, confidence,
            )
            return None
        speed = max(0.0, float(flow["currentSpeed"]))
        # TomTom also flags partial closures (a lane, one direction): seen live,
        # roadClosure=true with traffic at 39 of a usual 40 km/h. Trust the
        # measured speed; a closure only means standstill when traffic has stopped.
        if flow.get("roadClosure") and speed < CLOSURE_STOPPED_KMH:
            speed = 0.0
        measured_free_flow = float(flow.get("freeFlowSpeed") or 0)
        if measured_free_flow > 0:
            # Persisted with this tick's commit; congestion and forecasts for this
            # road are then judged against how fast it normally flows.
            segment.free_flow_speed_kmh = measured_free_flow
        reference = segment.reference_speed_kmh
        vehicle_count, occupancy = estimate_volume_and_occupancy(speed, reference, segment.speed_limit_kmh)
        return TrafficReadingInput(
            segment_id=segment.id,
            vehicle_count=vehicle_count,
            average_speed_kmh=round(speed, 2),
            congestion_level=CongestionLevel(classify_congestion(speed, reference)),
            occupancy_percent=occupancy,
        )

    async def get_current_readings(self) -> list[TrafficReadingInput]:
        segments = await self._active_segments()
        if not segments:
            return []
        semaphore = asyncio.Semaphore(self._max_concurrency)

        async with self.client() as client:

            async def one(segment: TrafficSegment) -> TrafficReadingInput | None:
                lat, lon = segment.query_point  # calibrated road point, else midpoint
                async with semaphore:
                    try:
                        flow = await self.fetch_flow(client, lat, lon)
                        return self._to_reading(segment, flow)
                    except TomTomAuthError:
                        raise
                    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                        # Never log the request URL: it carries the API key.
                        logger.warning(
                            "TomTom flow request failed; segment skipped this tick | segment=%s | error=%s",
                            segment.id, type(exc).__name__,
                        )
                        return None

            results = await asyncio.gather(*(one(s) for s in segments))

        readings = [r for r in results if r is not None]
        if not readings:
            raise TrafficProviderError(f"TomTom returned no usable data for {len(segments)} segment(s).")
        if len(readings) < len(segments):
            logger.info("TomTom tick partial | readings=%d of %d segments", len(readings), len(segments))
        return readings
