"""
app/services/ingestion_runner.py

Lease-guarded runner for the traffic simulation loop (AUDIT-009).

Every process that is configured to ingest (each Uvicorn worker in embedded
mode, or a dedicated worker started with `python -m app.workers.ingestion_worker`)
runs an IngestionRunner, but only the process holding the database lease
`traffic_ingestion` writes readings. The others stay on standby and take over
automatically if the owner stops renewing (crash, shutdown, lost connectivity).

Safety properties:
  - Ownership is decided by one conditional UPDATE (atomic in PostgreSQL and
    SQLite), so two processes can never both renew/claim the same lease.
  - The lease is renewed in its own committed transaction *before* each tick,
    and re-confirmed (fenced) inside every work transaction right before it
    commits: a process whose lease expired mid-tick has its writes rolled back.
  - On PostgreSQL lease times come from the database clock (clock-skew safe).
  - TTL is several tick intervals, so a healthy owner always renews in time.
  - Errors (e.g. database disconnects) are logged and retried with capped
    exponential backoff; the loop never dies on a transient failure.
  - On shutdown the lease is released so a standby takes over immediately.
"""
from __future__ import annotations

import asyncio
import os
import socket
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logging import get_logger
from app.repositories.job_lease_repository import JobLeaseRepository
from app.services.ingestion_service import IngestionFencedError, TrafficIngestionService
from app.services.traffic_provider import SimulatedTrafficProvider, TrafficProvider

logger = get_logger(__name__)

INGESTION_JOB_NAME = "traffic_ingestion"
MAX_BACKOFF_SECONDS = 60.0
SHUTDOWN_GRACE_SECONDS = 20.0
RELEASE_TIMEOUT_SECONDS = 5.0
from app.core.config import LEASE_HEARTBEAT_SECONDS as _CONFIG_HEARTBEAT

LEASE_HEARTBEAT_SECONDS = float(_CONFIG_HEARTBEAT)


async def stop_runner_task(
    task: asyncio.Task, stop_event: asyncio.Event, grace_seconds: float = SHUTDOWN_GRACE_SECONDS
) -> None:
    """
    Ask a runner task to stop; if a tick is stuck (e.g. on a hung database
    call) longer than `grace_seconds`, cancel it. An un-released lease then
    simply expires and a standby takes over.
    """
    stop_event.set()
    try:
        await asyncio.wait_for(asyncio.shield(task), timeout=grace_seconds)
    except asyncio.TimeoutError:
        logger.warning("Ingestion runner did not stop within %.0fs; cancelling", grace_seconds)
        task.cancel()
        try:
            # Bounded: cancellation runs run()'s finally (lease release), which
            # needs the database; if the database itself is hung, give up.
            await asyncio.wait_for(task, timeout=RELEASE_TIMEOUT_SECONDS + 1.0)
        except (asyncio.CancelledError, asyncio.TimeoutError):
            pass


def heartbeat_seconds_for(interval_seconds: float) -> float:
    """How often the lease is renewed (owner) or checked (standby)."""
    return min(float(interval_seconds), LEASE_HEARTBEAT_SECONDS)


def default_owner_id() -> str:
    """Unique, human-readable identity of this process for logs and the lease row."""
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


class IngestionRunner:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        interval_seconds: float,
        lease_ttl_seconds: float,
        owner_id: str | None = None,
        provider_factory: Callable[[AsyncSession], TrafficProvider] = SimulatedTrafficProvider,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        job_name: str = INGESTION_JOB_NAME,
    ) -> None:
        # The lease is renewed on a short heartbeat, not once per tick, so a 300 s
        # traffic-API interval does not force a 20-minute lease (and a 25-minute
        # outage after a crash before a standby can take over).
        heartbeat = heartbeat_seconds_for(interval_seconds)
        if lease_ttl_seconds <= heartbeat:
            raise ValueError("lease_ttl_seconds must be greater than the lease heartbeat")
        self._session_factory = session_factory
        self._interval = float(interval_seconds)
        self._heartbeat = heartbeat
        self._ttl = timedelta(seconds=lease_ttl_seconds)
        self.owner_id = owner_id or default_owner_id()
        self._provider_factory = provider_factory
        self._clock = clock
        self._job_name = job_name
        self._provider: TrafficProvider | None = None
        self.is_owner = False
        self.ticks_ingested = 0
        self.consecutive_failures = 0

    # ── Lease ────────────────────────────────────────────────────────────────

    async def _acquire_or_renew(self) -> bool:
        async with self._session_factory() as session:
            owned = await JobLeaseRepository(session).try_acquire(
                self._job_name, self.owner_id, self._ttl, self._clock()
            )
            await session.commit()
        return owned

    async def release(self) -> None:
        try:
            async with self._session_factory() as session:
                released = await JobLeaseRepository(session).release(self._job_name, self.owner_id)
                await session.commit()
            if released:
                logger.info("Ingestion lease released | owner=%s", self.owner_id)
        except Exception as exc:  # pragma: no cover - best effort on shutdown
            logger.warning("Could not release ingestion lease (it will expire): %s", type(exc).__name__)
        finally:
            self.is_owner = False

    # ── One iteration ────────────────────────────────────────────────────────

    async def heartbeat(self) -> bool:
        """Renew the lease if we own it, or claim it once it has expired. No ingestion."""
        owned = await self._acquire_or_renew()
        if owned and not self.is_owner:
            logger.info("Ingestion lease acquired | owner=%s | ttl=%ss", self.owner_id, self._ttl.total_seconds())
            self._provider = None  # re-seed simulation state from the latest DB readings
        elif not owned and self.is_owner:
            logger.warning("Ingestion lease lost | owner=%s; switching to standby", self.owner_id)
            self._provider = None
        elif not owned:
            logger.debug("Ingestion standby | another process owns the lease")
        self.is_owner = owned
        return owned

    async def step(self) -> bool:
        """
        Renew/claim the lease, then ingest one tick if we own it.
        Returns True if a tick was ingested by this process.
        """
        if not await self.heartbeat():
            return False

        async def still_owner(session: AsyncSession) -> bool:
            return await JobLeaseRepository(session).confirm_and_extend(
                self._job_name, self.owner_id, self._ttl, self._clock()
            )

        async with self._session_factory() as session:
            if self._provider is None:
                self._provider = self._provider_factory(session)
            elif hasattr(self._provider, "use_session"):
                self._provider.use_session(session)
            try:
                await TrafficIngestionService(session).ingest_traffic_tick(
                    self._provider, commit_guard=still_owner
                )
            except IngestionFencedError:
                logger.warning("Ingestion tick discarded: lease expired mid-tick | owner=%s", self.owner_id)
                self.is_owner = False
                self._provider = None
                return False
        self.ticks_ingested += 1
        return True

    def next_delay(self) -> float:
        """Interval when healthy; capped exponential backoff after failures."""
        if self.consecutive_failures == 0:
            return self._interval
        return min(self._interval * (2 ** self.consecutive_failures), MAX_BACKOFF_SECONDS)

    # ── Loop ─────────────────────────────────────────────────────────────────

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info(
            "Traffic ingestion runner starting | owner=%s | interval=%ss",
            self.owner_id, self._interval,
        )
        loop = asyncio.get_running_loop()
        next_tick = loop.time()
        try:
            while not stop_event.is_set():
                try:
                    if loop.time() >= next_tick:
                        await self.step()
                        if self.consecutive_failures:
                            logger.info("Ingestion recovered after %d failure(s)", self.consecutive_failures)
                        self.consecutive_failures = 0
                        next_tick = loop.time() + self.next_delay()
                    else:
                        # Between ticks: keep the lease fresh (owner) or watch for
                        # it to expire (standby). A process that has just taken over
                        # ingests at once instead of waiting a full interval.
                        was_owner = self.is_owner
                        if await self.heartbeat() and not was_owner:
                            next_tick = loop.time()
                except asyncio.CancelledError:
                    raise
                except Exception:
                    self.consecutive_failures += 1
                    self._provider = None  # do not reuse state bound to a broken session
                    logger.exception(
                        "Ingestion iteration failed (attempt %d); retrying in %.1fs",
                        self.consecutive_failures, self.next_delay(),
                    )
                    next_tick = loop.time() + self.next_delay()
                wait = max(0.0, min(self._heartbeat, next_tick - loop.time()))
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=wait)
                except asyncio.TimeoutError:
                    pass
        finally:
            try:
                await asyncio.wait_for(self.release(), timeout=RELEASE_TIMEOUT_SECONDS)
            except Exception:  # noqa: BLE001 - the lease then simply expires
                logger.warning("Could not release the ingestion lease on shutdown; it will expire after its TTL")
            logger.info(
                "Traffic ingestion runner stopped | owner=%s | ticks_ingested=%d",
                self.owner_id, self.ticks_ingested,
            )
