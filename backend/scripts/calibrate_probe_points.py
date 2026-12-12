"""
scripts/calibrate_probe_points.py

Snap each segment's live-traffic query point onto the actual road (migration 0018).

Uses TomTom Routing to get the road path between a segment's endpoints and Flow
Segment Data to check which point along it lies on the most important road. See
app/services/probe_calibration.py for the rules.

Dry run by default (prints proposals, writes nothing). About 5 TomTom requests per
segment (1 current point, 1 route, 3 candidates).

Usage (from backend/, with DATABASE_URL and TOMTOM_API_KEY set or in .env):

    python scripts/calibrate_probe_points.py                    # all active segments, dry run
    python scripts/calibrate_probe_points.py --apply            # write accepted points
    python scripts/calibrate_probe_points.py --segment "Wakad Bridge to Sayaji" --apply
    python scripts/calibrate_probe_points.py --reset --segment "..." --apply   # back to midpoint

Exit codes: 0 success, 1 configuration or API error.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import AsyncSessionLocal, engine  # noqa: E402
from app.models.segment import SegmentStatus, TrafficSegment  # noqa: E402
from app.services.probe_calibration import calibrate_segment  # noqa: E402
from app.services.tomtom_provider import TomTomAuthError, TomTomTrafficProvider  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Snap live-traffic query points onto the road.")
    parser.add_argument("--apply", action="store_true", help="Write accepted points (default: dry run).")
    parser.add_argument("--segment", help="Only this segment (exact name).")
    parser.add_argument("--reset", action="store_true", help="Clear the point so the midpoint is used again.")
    return parser


def _fmt(point: tuple[float, float] | None) -> str:
    return f"{point[0]:.5f},{point[1]:.5f}" if point else "-"


async def run(args: argparse.Namespace) -> int:
    key = settings.tomtom_api_key.get_secret_value()
    if not key and not args.reset:
        print("error: TOMTOM_API_KEY is not set", file=sys.stderr)
        return 1
    try:
        async with AsyncSessionLocal() as session:
            stmt = select(TrafficSegment).where(
                TrafficSegment.status == SegmentStatus.ACTIVE, TrafficSegment.deleted_at.is_(None)
            )
            if args.segment:
                stmt = stmt.where(TrafficSegment.name == args.segment)
            segments = list((await session.execute(stmt.order_by(TrafficSegment.name))).scalars())
            if not segments:
                print("error: no matching active segment", file=sys.stderr)
                return 1

            if args.reset:
                for seg in segments:
                    print(f"{seg.name}: query point -> midpoint" + ("" if args.apply else " (dry run)"))
                    if args.apply:
                        seg.probe_latitude = seg.probe_longitude = None
                if args.apply:
                    await session.commit()
                return 0

            provider = TomTomTrafficProvider(session, api_key=key, base_url=settings.tomtom_base_url)
            updates = 0
            warnings: list[str] = []
            print(f"{'segment':32} {'decision':8} {'current':20} {'frc':5} {'free':>5}   {'proposed':20} {'frc':5} {'free':>5}  reason")
            async with provider.client() as client:
                for seg in segments:
                    r = await calibrate_segment(provider, client, seg)
                    print(
                        f"{seg.name[:32]:32} {r.decision:8} {_fmt(r.current_point):20} {r.current_frc or '-':5} "
                        f"{r.current_free_flow or 0:>5.0f}   {_fmt(r.proposed_point):20} {r.proposed_frc or '-':5} "
                        f"{r.proposed_free_flow or 0:>5.0f}  {r.reason}"
                    )
                    if r.warning:
                        warnings.append(f"{seg.name}: {r.warning}")
                    if r.decision == "update" and r.proposed_point:
                        updates += 1
                        if args.apply:
                            seg.probe_latitude, seg.probe_longitude = r.proposed_point
                            # The old free-flow speed belonged to the old point.
                            seg.free_flow_speed_kmh = r.proposed_free_flow or None
            if args.apply:
                await session.commit()
            verb = "Updated" if args.apply else "Would update (dry run; add --apply)"
            print(f"\n{verb} {updates} of {len(segments)} segment(s).")
            for w in warnings:
                print(f"WARNING {w}")
            return 0
    except TomTomAuthError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(run(build_parser().parse_args(argv)))


if __name__ == "__main__":
    raise SystemExit(main())
