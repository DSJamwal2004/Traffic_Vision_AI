"""
Helper executed as a separate OS process by test_ingestion_ownership.py.
Not collected by pytest (no test_ prefix).

usage: python _ingestion_process.py <sqlite_path> <owner_id> <iterations> <sleep_seconds>
Prints a JSON line: {"owner": ..., "ticks": N}
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend/

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.services.ingestion_runner import IngestionRunner  # noqa: E402


async def main(db_path: str, owner: str, iterations: int, pause: float) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool, connect_args={"timeout": 30}
    )
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    runner = IngestionRunner(factory, interval_seconds=0.05, lease_ttl_seconds=30, owner_id=owner)
    errors = 0
    for _ in range(iterations):
        try:
            await runner.step()
        except Exception:
            errors += 1
        await asyncio.sleep(pause)
    await engine.dispose()  # deliberately NOT releasing: the lease stays with the owner
    print(json.dumps({"owner": owner, "ticks": runner.ticks_ingested, "errors": errors}))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])))
