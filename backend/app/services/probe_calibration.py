"""
app/services/probe_calibration.py

Find, for each segment, a point on the actual road to query live traffic at.

A segment is stored as two endpoints; the straight-line midpoint can fall on a
side street. TomTom's Routing API returns the road path between the endpoints;
points 30 %, 50 % and 70 % of the way along it are each checked with Flow Segment
Data, and the one on the most important road (lowest functional road class,
FRC0 = motorway ... FRC6 = local road) wins, ties going to the point nearest the
middle. A proposal is never worse than the point in use: if the current point is
on a more important road, it is kept.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import httpx

from app.models.segment import TrafficSegment
from app.services.tomtom_provider import TomTomTrafficProvider, get_json_with_retry

FRACTIONS = (0.5, 0.3, 0.7)
# A route much longer than the segment means routing took a detour (one-way
# streets, U-turns); its middle is then unlikely to be on the segment's road.
MAX_ROUTE_TO_SEGMENT_RATIO = 3.0
UNKNOWN_FRC = 9
# A posted limit this high on a road no better than FRC4 means the segment's
# stored endpoints (or its limit) are probably wrong.
MAJOR_ROAD_LIMIT_KMH = 70
LOCAL_ROAD_FRC = 4


def frc_rank(frc: str | None) -> int:
    """'FRC2' -> 2. Lower is a more important road; unknown sorts last."""
    if frc and frc.upper().startswith("FRC") and frc[3:].isdigit():
        return int(frc[3:])
    return UNKNOWN_FRC


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def point_along(points: list[tuple[float, float]], fraction: float) -> tuple[float, float]:
    """The point `fraction` of the way along a polyline, by distance (linear interpolation)."""
    if not points:
        raise ValueError("empty polyline")
    if len(points) == 1:
        return points[0]
    legs = [haversine_km(points[i], points[i + 1]) for i in range(len(points) - 1)]
    target = max(0.0, min(1.0, fraction)) * sum(legs)
    walked = 0.0
    for i, leg in enumerate(legs):
        if walked + leg >= target and leg > 0:
            t = (target - walked) / leg
            (lat1, lon1), (lat2, lon2) = points[i], points[i + 1]
            return (lat1 + (lat2 - lat1) * t, lon1 + (lon2 - lon1) * t)
        walked += leg
    return points[-1]


@dataclass
class CalibrationResult:
    segment_id: object
    name: str
    current_point: tuple[float, float]
    current_frc: str | None
    current_free_flow: float | None
    proposed_point: tuple[float, float] | None = None
    proposed_frc: str | None = None
    proposed_free_flow: float | None = None
    route_km: float | None = None
    decision: str = "keep"  # "update" | "keep" | "skip"
    reason: str = ""
    warning: str = ""


async def calibrate_segment(
    provider: TomTomTrafficProvider, client: httpx.AsyncClient, segment: TrafficSegment
) -> CalibrationResult:
    current = segment.query_point
    cur_flow = await provider.fetch_flow(client, *current)
    result = CalibrationResult(
        segment_id=segment.id,
        name=segment.name,
        current_point=current,
        current_frc=cur_flow.get("frc"),
        current_free_flow=cur_flow.get("freeFlowSpeed"),
    )

    start = (segment.start_latitude, segment.start_longitude)
    end = (segment.end_latitude, segment.end_longitude)
    route = await provider.calculate_route(client, start, end)
    points = [(p["latitude"], p["longitude"]) for leg in route.get("legs", []) for p in leg.get("points", [])]
    if not points:
        result.decision, result.reason = "skip", "routing returned no path"
        return result
    result.route_km = route["summary"]["lengthInMeters"] / 1000.0
    expected_km = max(segment.length_km or 0.0, haversine_km(start, end))
    if expected_km > 0 and result.route_km > MAX_ROUTE_TO_SEGMENT_RATIO * expected_km:
        result.decision = "skip"
        result.reason = f"route detours ({result.route_km:.1f} km for a {expected_km:.1f} km segment); set the point manually"
        return result

    candidates = []
    for fraction in FRACTIONS:
        point = point_along(points, fraction)
        flow = await provider.fetch_flow(client, *point)
        candidates.append((frc_rank(flow.get("frc")), abs(fraction - 0.5), point, flow))
    rank, _, point, flow = min(candidates, key=lambda c: (c[0], c[1]))
    result.proposed_point = (round(point[0], 6), round(point[1], 6))
    result.proposed_frc = flow.get("frc")
    result.proposed_free_flow = flow.get("freeFlowSpeed")

    best_rank = min(rank, frc_rank(result.current_frc))
    if segment.speed_limit_kmh >= MAJOR_ROAD_LIMIT_KMH and best_rank >= LOCAL_ROAD_FRC:
        # Seen live: both endpoints of an "80 km/h" segment sit on local streets,
        # so every route between them does too. Only better data can fix that.
        result.warning = (
            f"limit {segment.speed_limit_kmh} km/h suggests a major road, but the endpoints only "
            f"reach a local road (FRC{best_rank}); check the endpoint coordinates or the limit"
        )

    current_rank = frc_rank(result.current_frc)
    if rank < current_rank:
        result.decision, result.reason = "update", "on a more important road"
    elif rank == current_rank:
        result.decision, result.reason = "update", "same road class, on the routed road"
    else:
        result.decision, result.reason = "keep", "current point is on a more important road"
    return result
