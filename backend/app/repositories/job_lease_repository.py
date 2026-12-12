"""
app/repositories/job_lease_repository.py

Data access for singleton-job ownership leases (AUDIT-009).
The caller owns the transaction; methods only execute statements.

Clock: on PostgreSQL every comparison and expiry uses the database clock
(`now()`), so hosts with skewed clocks cannot steal or prolong a lease.
Other dialects (SQLite in tests) use the `now` supplied by the caller.
"""
from datetime import datetime, timedelta

from sqlalchemy import case, func, or_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job_lease import BackgroundJobLease


class JobLeaseRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    @property
    def _is_postgres(self) -> bool:
        return self._db.bind.dialect.name == "postgresql"

    def _now(self, now: datetime):
        # statement_timestamp(), not now(): now() is the transaction start, so a
        # long tick would otherwise get a shorter lease than intended.
        return func.statement_timestamp() if self._is_postgres else now

    async def _ensure_row(self, job_name: str) -> None:
        """Create the job's lease row if missing (race-safe: ON CONFLICT DO NOTHING)."""
        insert_fn = pg_insert if self._is_postgres else sqlite_insert
        await self._db.execute(
            insert_fn(BackgroundJobLease)
            .values(job_name=job_name)
            .on_conflict_do_nothing(index_elements=["job_name"])
        )

    async def try_acquire(
        self, job_name: str, owner_id: str, ttl: timedelta, now: datetime
    ) -> bool:
        """
        Claim or renew the lease. Succeeds only if the lease is free, expired,
        or already ours. The conditional UPDATE is the atomic decision point
        (on PostgreSQL a competing UPDATE waits for our row lock and re-checks).
        """
        await self._ensure_row(job_name)
        db_now = self._now(now)
        result = await self._db.execute(
            update(BackgroundJobLease)
            .where(
                BackgroundJobLease.job_name == job_name,
                or_(
                    BackgroundJobLease.owner_id.is_(None),
                    BackgroundJobLease.owner_id == owner_id,
                    BackgroundJobLease.expires_at.is_(None),
                    BackgroundJobLease.expires_at < db_now,
                ),
            )
            .values(
                owner_id=owner_id,
                # keep the original acquisition time while renewing our own lease
                acquired_at=case(
                    (BackgroundJobLease.owner_id == owner_id, BackgroundJobLease.acquired_at),
                    else_=db_now,
                ),
                expires_at=db_now + ttl,
            )
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    async def confirm_and_extend(
        self, job_name: str, owner_id: str, ttl: timedelta, now: datetime
    ) -> bool:
        """
        Fencing check used inside a work transaction just before it commits:
        succeeds only if we still hold an UNEXPIRED lease, and extends it.
        On PostgreSQL the UPDATE also locks the lease row until our commit, so
        no other process can take over between this check and the commit.
        """
        db_now = self._now(now)
        result = await self._db.execute(
            update(BackgroundJobLease)
            .where(
                BackgroundJobLease.job_name == job_name,
                BackgroundJobLease.owner_id == owner_id,
                BackgroundJobLease.expires_at > db_now,
            )
            .values(expires_at=db_now + ttl)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    async def release(self, job_name: str, owner_id: str) -> bool:
        """Give up the lease if we hold it (graceful shutdown)."""
        result = await self._db.execute(
            update(BackgroundJobLease)
            .where(BackgroundJobLease.job_name == job_name, BackgroundJobLease.owner_id == owner_id)
            .values(owner_id=None, acquired_at=None, expires_at=None)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    async def get(self, job_name: str) -> BackgroundJobLease | None:
        return await self._db.get(BackgroundJobLease, job_name)
