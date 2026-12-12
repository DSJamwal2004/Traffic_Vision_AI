"""
tests/test_ingestion/test_ingestion_ownership.py

AUDIT-009: only one process may own the traffic-ingestion job.
"""
import asyncio
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.main as main_module
from app.core.database import Base
from app.models.job_lease import BackgroundJobLease
from app.models.reading import TrafficReading
from app.models.segment import TrafficSegment
from app.repositories.job_lease_repository import JobLeaseRepository
from app.services.ingestion_runner import INGESTION_JOB_NAME, IngestionRunner

JOB = INGESTION_JOB_NAME
T0 = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
TTL = timedelta(seconds=60)


@pytest.fixture
async def shared_db(tmp_path: Path):
    """File-backed SQLite DB that several engines/processes can share."""
    path = tmp_path / "ingestion.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=NullPool, connect_args={"timeout": 30})
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        for i in range(3):
            s.add(TrafficSegment(
                name=f"seg {i}", start_point="a", end_point="b", start_latitude=18.5,
                start_longitude=73.7, end_latitude=18.6, end_longitude=73.8,
                length_km=1.0, speed_limit_kmh=60,
            ))
        await s.commit()
    yield path, factory
    await engine.dispose()


async def _readings(factory) -> int:
    async with factory() as s:
        return (await s.execute(select(func.count()).select_from(TrafficReading))).scalar_one()


# ── Lease repository ─────────────────────────────────────────────────────────

async def _try(factory, owner: str, now: datetime) -> bool:
    async with factory() as s:
        ok = await JobLeaseRepository(s).try_acquire(JOB, owner, TTL, now)
        await s.commit()
        return ok


async def test_lease_is_exclusive_until_expiry(shared_db) -> None:
    _, factory = shared_db
    assert await _try(factory, "A", T0) is True
    assert await _try(factory, "B", T0 + timedelta(seconds=10)) is False
    assert await _try(factory, "A", T0 + timedelta(seconds=30)) is True   # renewal
    assert await _try(factory, "B", T0 + timedelta(seconds=80)) is False  # renewed until T0+90
    assert await _try(factory, "B", T0 + timedelta(seconds=91)) is True   # A stopped renewing
    assert await _try(factory, "A", T0 + timedelta(seconds=92)) is False


async def test_release_allows_immediate_takeover(shared_db) -> None:
    _, factory = shared_db
    assert await _try(factory, "A", T0)
    async with factory() as s:
        assert await JobLeaseRepository(s).release(JOB, "A") is True
        assert await JobLeaseRepository(s).release(JOB, "B") is False  # cannot release others' lease
        await s.commit()
    assert await _try(factory, "B", T0 + timedelta(seconds=1))


async def test_renewal_keeps_original_acquisition_time(shared_db) -> None:
    _, factory = shared_db
    await _try(factory, "A", T0)
    await _try(factory, "A", T0 + timedelta(seconds=30))
    async with factory() as s:
        lease = await s.get(BackgroundJobLease, JOB)
        assert lease.owner_id == "A"
        assert lease.acquired_at.replace(tzinfo=UTC) == T0
        assert lease.expires_at.replace(tzinfo=UTC) == T0 + timedelta(seconds=90)


async def test_concurrent_acquisition_has_single_winner(shared_db) -> None:
    _, factory = shared_db
    results = await asyncio.gather(*[_try(factory, f"P{i}", T0) for i in range(8)])
    assert results.count(True) == 1


# ── Runner ───────────────────────────────────────────────────────────────────

def _runner(factory, owner: str, clock) -> IngestionRunner:
    return IngestionRunner(factory, interval_seconds=15, lease_ttl_seconds=60, owner_id=owner, clock=clock)


async def test_two_runners_only_owner_ingests(shared_db) -> None:
    _, factory = shared_db
    now = {"t": T0}
    a, b = _runner(factory, "A", lambda: now["t"]), _runner(factory, "B", lambda: now["t"])
    for _ in range(4):
        assert await a.step() is True
        assert await b.step() is False
        now["t"] += timedelta(seconds=15)
    assert (a.ticks_ingested, b.ticks_ingested) == (4, 0)
    assert await _readings(factory) == 4 * 3  # 3 segments per tick, never doubled


async def test_standby_takes_over_after_owner_dies(shared_db) -> None:
    _, factory = shared_db
    now = {"t": T0}
    a, b = _runner(factory, "A", lambda: now["t"]), _runner(factory, "B", lambda: now["t"])
    assert await a.step()
    assert not await b.step()
    now["t"] += timedelta(seconds=61)  # A crashed: no renewal for longer than the TTL
    assert await b.step() is True
    assert b.is_owner
    assert await a.step() is False  # A comes back as standby, no double ingestion
    assert not a.is_owner


async def test_run_releases_lease_on_shutdown(shared_db) -> None:
    _, factory = shared_db
    runner = IngestionRunner(factory, interval_seconds=0.01, lease_ttl_seconds=60, owner_id="A")
    stop = asyncio.Event()
    task = asyncio.create_task(runner.run(stop))
    await asyncio.sleep(0.1)
    stop.set()
    await task
    assert runner.ticks_ingested >= 1
    async with factory() as s:
        assert (await s.get(BackgroundJobLease, JOB)).owner_id is None


async def test_run_survives_failures_with_backoff(shared_db) -> None:
    _, factory = shared_db
    calls = {"n": 0}

    class FlakyProvider:
        def __init__(self, session):  # noqa: ANN001
            pass

        async def get_current_readings(self):
            calls["n"] += 1
            if calls["n"] <= 2:
                raise ConnectionError("database went away")
            return []

    runner = IngestionRunner(factory, interval_seconds=0.01, lease_ttl_seconds=60,
                             owner_id="A", provider_factory=FlakyProvider)
    stop = asyncio.Event()
    task = asyncio.create_task(runner.run(stop))
    for _ in range(200):
        await asyncio.sleep(0.02)
        if runner.ticks_ingested:
            break
    stop.set()
    await task
    assert calls["n"] >= 3
    assert runner.ticks_ingested >= 1
    assert runner.consecutive_failures == 0


def test_backoff_is_capped() -> None:
    runner = IngestionRunner(lambda: None, interval_seconds=15, lease_ttl_seconds=60)
    assert runner.next_delay() == 15
    runner.consecutive_failures = 1
    assert runner.next_delay() == 30
    runner.consecutive_failures = 10
    assert runner.next_delay() == 60


def test_ttl_must_exceed_the_heartbeat_not_the_interval() -> None:
    # A 300 s traffic-API interval works with a 60 s lease: the lease is renewed
    # on a 15 s heartbeat, not once per tick.
    IngestionRunner(lambda: None, interval_seconds=300, lease_ttl_seconds=60)
    with pytest.raises(ValueError):
        IngestionRunner(lambda: None, interval_seconds=300, lease_ttl_seconds=10)
    with pytest.raises(ValueError):
        IngestionRunner(lambda: None, interval_seconds=5, lease_ttl_seconds=5)


async def test_standby_takes_over_quickly_and_ingests_at_once(shared_db, monkeypatch: pytest.MonkeyPatch) -> None:
    """A crashed owner (lease not released) must not stall ingestion for a whole
    long interval: the standby notices the expiry on its heartbeat and ingests
    straight away, even with a 300 s polling interval."""
    import app.services.ingestion_runner as runner_module

    monkeypatch.setattr(runner_module, "LEASE_HEARTBEAT_SECONDS", 0.05)
    _, factory = shared_db
    # A dead owner's lease that expires almost immediately.
    async with factory() as s:
        await JobLeaseRepository(s).try_acquire(JOB, "crashed", timedelta(seconds=0.3), datetime.now(UTC))
        await s.commit()

    standby = IngestionRunner(factory, interval_seconds=300, lease_ttl_seconds=60, owner_id="B")
    stop = asyncio.Event()
    task = asyncio.create_task(standby.run(stop))
    for _ in range(100):
        await asyncio.sleep(0.05)
        if standby.ticks_ingested:
            break
    stop.set()
    await task
    assert standby.ticks_ingested == 1  # took over and ingested without waiting 300 s
    assert await _readings(factory) == 3


async def test_owner_keeps_lease_alive_between_long_ticks(shared_db, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.services.ingestion_runner as runner_module

    monkeypatch.setattr(runner_module, "LEASE_HEARTBEAT_SECONDS", 0.05)
    _, factory = shared_db
    owner = IngestionRunner(factory, interval_seconds=300, lease_ttl_seconds=60, owner_id="A")
    stop = asyncio.Event()
    task = asyncio.create_task(owner.run(stop))
    await asyncio.sleep(0.4)  # first tick, then several heartbeats
    async with factory() as s:
        lease = await s.get(BackgroundJobLease, JOB)
        renewed_at = lease.expires_at
    await asyncio.sleep(0.3)
    async with factory() as s:
        assert (await s.get(BackgroundJobLease, JOB)).expires_at > renewed_at  # still being renewed
    stop.set()
    await task
    assert owner.ticks_ingested == 1  # renewals do not ingest


# ── Separate OS processes ────────────────────────────────────────────────────

def test_two_processes_cannot_both_own_ingestion(shared_db) -> None:
    db_path, factory = shared_db
    helper = Path(__file__).with_name("_ingestion_process.py")
    procs = [
        subprocess.Popen(
            [sys.executable, str(helper), str(db_path), owner, "15", "0.05"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        for owner in ("proc-A", "proc-B")
    ]
    outputs = []
    for p in procs:
        out, err = p.communicate(timeout=180)
        assert p.returncode == 0, err[-2000:]
        outputs.append(json.loads(out.strip().splitlines()[-1]))

    ticks = sorted(o["ticks"] for o in outputs)
    assert ticks[0] == 0, outputs          # the standby process never ingested
    assert ticks[1] >= 1, outputs          # the owner did
    readings = asyncio.run(_readings(factory))
    assert readings == ticks[1] * 3        # no duplicated ticks


# ── Embedded mode wiring ─────────────────────────────────────────────────────

async def test_lifespan_does_not_start_runner_when_not_embedded(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import Settings

    s = Settings(_env_file=None, jwt_secret_key="x" * 8 + "sandbox_lifespan_secret_value_12345",
                 database_url="sqlite+aiosqlite:///:memory:",
                 traffic_ingestion_enabled=True, traffic_ingestion_embedded=False)
    monkeypatch.setattr(main_module, "settings", s)
    app = main_module.create_application()
    async with main_module.lifespan(app):
        assert main_module._ingestion_task is None


async def test_lifespan_starts_and_stops_embedded_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import Settings

    s = Settings(_env_file=None, jwt_secret_key="x" * 8 + "sandbox_lifespan_secret_value_12345",
                 database_url="sqlite+aiosqlite:///:memory:",
                 traffic_ingestion_enabled=True, traffic_ingestion_embedded=True)
    monkeypatch.setattr(main_module, "settings", s)
    app = main_module.create_application()
    async with main_module.lifespan(app):
        assert main_module._ingestion_task is not None
        assert not main_module._ingestion_task.done()
    assert main_module._ingestion_task is None  # awaited and cleared on shutdown


# ── Fencing (review finding #1) ──────────────────────────────────────────────

async def test_tick_is_rolled_back_when_lease_is_lost_mid_tick(shared_db) -> None:
    """A owns the lease, but while its tick is running the lease passes to B
    (e.g. A stalled past the TTL). A's commit must be refused, not double-ingest."""
    from sqlalchemy import update

    from app.services.traffic_provider import SimulatedTrafficProvider

    _, factory = shared_db

    class StealingProvider(SimulatedTrafficProvider):
        async def get_current_readings(self):
            readings = await super().get_current_readings()
            async with factory() as other:  # B takes over while A is mid-tick
                await other.execute(
                    update(BackgroundJobLease)
                    .where(BackgroundJobLease.job_name == JOB)
                    .values(owner_id="B", expires_at=datetime.now(UTC) + timedelta(hours=1))
                )
                await other.commit()
            return readings

    runner = IngestionRunner(factory, interval_seconds=15, lease_ttl_seconds=60, owner_id="A",
                             provider_factory=StealingProvider)
    assert await runner.step() is False
    assert runner.is_owner is False
    assert runner.ticks_ingested == 0
    assert await _readings(factory) == 0  # nothing from the fenced tick was committed
    async with factory() as s:
        assert (await s.get(BackgroundJobLease, JOB)).owner_id == "B"


async def test_commit_guard_refusal_raises_and_rolls_back(shared_db) -> None:
    from app.services.ingestion_service import IngestionFencedError, TrafficIngestionService
    from app.services.traffic_provider import SimulatedTrafficProvider

    _, factory = shared_db

    async def refuse(_session) -> bool:
        return False

    async with factory() as s:
        with pytest.raises(IngestionFencedError):
            await TrafficIngestionService(s).ingest_traffic_tick(SimulatedTrafficProvider(s), commit_guard=refuse)
    assert await _readings(factory) == 0


async def test_stop_runner_task_is_bounded_even_if_cleanup_hangs() -> None:
    """Review round 2, finding 3: shutdown must finish even when the lease
    release (which needs the database) hangs after cancellation."""
    import app.services.ingestion_runner as runner_module
    from app.services.ingestion_runner import stop_runner_task

    async def stuck_forever() -> None:
        try:
            await asyncio.sleep(3600)          # hung tick
        finally:
            await asyncio.shield(asyncio.sleep(3600))  # hung cleanup that ignores cancellation

    original = runner_module.RELEASE_TIMEOUT_SECONDS
    runner_module.RELEASE_TIMEOUT_SECONDS = 0.05
    try:
        task = asyncio.create_task(stuck_forever())
        await asyncio.sleep(0)
        loop = asyncio.get_running_loop()
        started = loop.time()
        await stop_runner_task(task, asyncio.Event(), grace_seconds=0.05)
        assert loop.time() - started < 2.0
    finally:
        runner_module.RELEASE_TIMEOUT_SECONDS = original
        task.cancel()


async def test_release_on_shutdown_is_bounded(shared_db) -> None:
    import app.services.ingestion_runner as runner_module

    _, factory = shared_db
    runner = IngestionRunner(factory, interval_seconds=0.01, lease_ttl_seconds=60, owner_id="A")

    async def hung_release() -> None:
        await asyncio.sleep(3600)

    runner.release = hung_release  # type: ignore[method-assign]
    original = runner_module.RELEASE_TIMEOUT_SECONDS
    runner_module.RELEASE_TIMEOUT_SECONDS = 0.05
    try:
        stop = asyncio.Event()
        stop.set()
        await asyncio.wait_for(runner.run(stop), timeout=2.0)  # returns despite the hung release
    finally:
        runner_module.RELEASE_TIMEOUT_SECONDS = original
