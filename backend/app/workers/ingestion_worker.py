"""
app/workers/ingestion_worker.py

Dedicated traffic-ingestion worker process (AUDIT-009).

    python -m app.workers.ingestion_worker

Runs the same lease-guarded IngestionRunner as the embedded mode, independent
of any web server lifespan. It is safe to run more than one replica: only the
lease owner ingests, the others wait on standby and take over on failure.
Stops gracefully on SIGINT/SIGTERM (Windows: Ctrl+C) and releases the lease;
a tick stuck longer than the shutdown grace period is cancelled, in which case
the lease simply expires and a standby takes over.

Requires TRAFFIC_INGESTION_ENABLED=true. When running this worker, set
TRAFFIC_INGESTION_EMBEDDED=false on the web service (optional but tidy:
the lease already prevents double ingestion).
"""
from __future__ import annotations

import asyncio
import signal
import sys

from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.logging import get_logger, setup_logging
from app.services.ingestion_runner import IngestionRunner, stop_runner_task
from app.services.provider_factory import provider_factory_from_settings

import app.models  # noqa: F401  (register all mappers)

logger = get_logger(__name__)


async def run_worker(stop_event: asyncio.Event | None = None) -> int:
    setup_logging()
    if not settings.traffic_ingestion_enabled:
        logger.error("TRAFFIC_INGESTION_ENABLED is false; ingestion worker has nothing to do.")
        return 2

    stop_event = stop_event or asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except (NotImplementedError, RuntimeError):  # e.g. Windows event loops
            signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop_event.set))

    runner = IngestionRunner(
        AsyncSessionLocal,
        interval_seconds=settings.traffic_simulation_interval_seconds,
        lease_ttl_seconds=settings.ingestion_lease_ttl_seconds,
        provider_factory=provider_factory_from_settings(),
    )
    logger.info("Ingestion worker started | env=%s | owner=%s", settings.app_env, runner.owner_id)
    task = asyncio.create_task(runner.run(stop_event))
    try:
        # Return on a stop signal, or if the runner task ever ends on its own.
        stop_wait = asyncio.create_task(stop_event.wait())
        await asyncio.wait({task, stop_wait}, return_when=asyncio.FIRST_COMPLETED)
        stop_wait.cancel()
        await stop_runner_task(task, stop_event)
    finally:
        await engine.dispose()
    return 0


def main() -> int:
    return asyncio.run(run_worker())


if __name__ == "__main__":
    sys.exit(main())
