"""
backend/scripts/prune_readings.py

Retention for raw traffic readings (AUDIT-014).

With live ingestion every 15 s, `traffic_readings` grows by ~115k rows/day for
20 segments and nothing ever removes them. This operator-run tool deletes raw
readings older than a cut-off, in small batches, and always keeps the newest
reading of every segment (dashboards, alerts and the latest-state queries rely
on it).

It is a DRY RUN unless --apply is given. Run it from a scheduler (cron, a
Render cron job, a Kubernetes CronJob) once the retention period is agreed;
nothing in the application deletes data on its own.

    # Show what would be deleted (default: older than READINGS_RETENTION_DAYS, 90)
    python scripts/prune_readings.py
    # Delete readings older than 30 days, 5,000 rows per transaction
    python scripts/prune_readings.py --older-than-days 30 --apply --batch-size 5000

Forecasts need only the last ~75 minutes, analytics up to the configured
analytics range, so choose a retention period at least as long as the longest
analytics range users need.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from sqlalchemy import delete, func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.models.reading import TrafficReading  # noqa: E402

DEFAULT_RETENTION_DAYS = 90
MIN_RETENTION_DAYS = 1


def _protected_ids():
    """ids of the newest reading of each segment (never deleted)."""
    newest = (
        select(TrafficReading.segment_id, func.max(TrafficReading.recorded_at).label("latest"))
        .group_by(TrafficReading.segment_id)
        .subquery()
    )
    return select(TrafficReading.id).join(
        newest,
        (TrafficReading.segment_id == newest.c.segment_id) & (TrafficReading.recorded_at == newest.c.latest),
    )


def _candidates(cutoff: datetime):
    return select(TrafficReading.id).where(
        TrafficReading.recorded_at < cutoff,
        TrafficReading.id.not_in(_protected_ids()),
    )


async def prune(
    session_factory: Callable[[], AsyncSession],
    *,
    older_than_days: int,
    apply: bool,
    batch_size: int = 5000,
    now: datetime | None = None,
) -> dict[str, int | str | bool]:
    if older_than_days < MIN_RETENTION_DAYS:
        raise ValueError(f"--older-than-days must be at least {MIN_RETENTION_DAYS}")
    cutoff = (now or datetime.now(UTC)) - timedelta(days=older_than_days)
    async with session_factory() as session:
        eligible = (
            await session.execute(select(func.count()).select_from(_candidates(cutoff).subquery()))
        ).scalar_one()
    deleted = 0
    if apply:
        while True:
            async with session_factory() as session:
                ids = (await session.execute(_candidates(cutoff).limit(batch_size))).scalars().all()
                if not ids:
                    break
                await session.execute(delete(TrafficReading).where(TrafficReading.id.in_(ids)))
                await session.commit()
                deleted += len(ids)
    return {"cutoff": cutoff.isoformat(), "eligible": eligible, "deleted": deleted, "applied": apply}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Delete old raw traffic readings (dry run by default).")
    parser.add_argument("--older-than-days", type=int, default=None,
                        help=f"Retention period in days (default: READINGS_RETENTION_DAYS or {DEFAULT_RETENTION_DAYS}).")
    parser.add_argument("--apply", action="store_true", help="Actually delete. Without it nothing is changed.")
    parser.add_argument("--batch-size", type=int, default=5000, help="Rows deleted per transaction.")
    args = parser.parse_args(argv)

    import os  # noqa: PLC0415

    days = (
        args.older_than_days
        if args.older_than_days is not None
        else int(os.environ.get("READINGS_RETENTION_DAYS", DEFAULT_RETENTION_DAYS))
    )
    from app.core.database import AsyncSessionLocal, engine  # noqa: PLC0415

    async def _run() -> dict:
        try:
            return await prune(AsyncSessionLocal, older_than_days=days, apply=args.apply,
                               batch_size=max(1, args.batch_size))
        finally:
            await engine.dispose()

    try:
        summary = asyncio.run(_run())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    verb = "Deleted" if summary["applied"] else "Would delete (dry run; add --apply)"
    print(f"{verb} {summary['deleted'] if summary['applied'] else summary['eligible']} readings "
          f"older than {summary['cutoff']} (newest reading per segment kept).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
