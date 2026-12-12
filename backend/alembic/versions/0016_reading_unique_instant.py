"""A segment has at most one reading per instant (AUDIT-025)

`POST /readings` already rejects an exact duplicate (409 DUPLICATE_READING) and
simulated ingestion writes one reading per segment per tick. This migration adds
the database-level guarantee that closes the remaining concurrent-write window.

It is deliberately non-destructive: the unique index is only created when no
(segment_id, recorded_at) pair already occurs twice. If duplicates exist, nothing
is changed and a WARNING lists how many pairs are affected; an operator can then
review them (for example keep the lowest id) and create the index manually:

    CREATE UNIQUE INDEX uq_traffic_readings_segment_recorded_at
        ON traffic_readings (segment_id, recorded_at);

Creating the index takes a short write lock on traffic_readings (seconds even for
millions of rows). On a very busy table create it manually with CONCURRENTLY.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-01
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE dup_count integer;
        BEGIN
            SELECT count(*) INTO dup_count FROM (
                SELECT 1 FROM traffic_readings
                GROUP BY segment_id, recorded_at HAVING count(*) > 1
            ) d;
            IF dup_count = 0 THEN
                CREATE UNIQUE INDEX IF NOT EXISTS uq_traffic_readings_segment_recorded_at
                    ON traffic_readings (segment_id, recorded_at);
            ELSE
                RAISE WARNING 'uq_traffic_readings_segment_recorded_at not created: % (segment, instant) pair(s) have more than one reading. Review the duplicates and create the index manually (see migration 0016).', dup_count;
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_traffic_readings_segment_recorded_at")
