"""
app/repositories/rate_limit_repository.py

Atomic fixed-window counters (AUDIT-015). `increment` is a single
INSERT ... ON CONFLICT DO UPDATE ... RETURNING statement, so concurrent
requests on any worker or replica each get a distinct, correct count.
"""
from datetime import datetime

from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rate_limit import RateLimitBucket


class RateLimitRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def increment(self, key_hash: str, window_start: datetime, expires_at: datetime) -> int:
        insert_fn = pg_insert if self._db.bind.dialect.name == "postgresql" else sqlite_insert
        stmt = insert_fn(RateLimitBucket).values(
            key_hash=key_hash, window_start=window_start, count=1, expires_at=expires_at
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["key_hash", "window_start"],
            set_={"count": RateLimitBucket.count + 1},
        ).returning(RateLimitBucket.count)
        return (await self._db.execute(stmt)).scalar_one()

    async def decrement(self, key_hash: str, window_start: datetime) -> None:
        """Undo one reservation (never below zero)."""
        await self._db.execute(
            update(RateLimitBucket)
            .where(RateLimitBucket.key_hash == key_hash, RateLimitBucket.window_start == window_start)
            .values(count=case((RateLimitBucket.count > 0, RateLimitBucket.count - 1), else_=0))
        )

    async def get_count(self, key_hash: str, window_start: datetime) -> int:
        result = await self._db.execute(
            select(RateLimitBucket.count).where(
                RateLimitBucket.key_hash == key_hash, RateLimitBucket.window_start == window_start
            )
        )
        return result.scalar_one_or_none() or 0

    async def delete_expired(self, now: datetime) -> int:
        result = await self._db.execute(delete(RateLimitBucket).where(RateLimitBucket.expires_at < now))
        return result.rowcount or 0
