"""A segment appears at most once per route (AUDIT-024)

The unique constraint is only created when no route already contains the same
segment twice; existing duplicates are left untouched (no data is deleted) and
reported with a WARNING so an operator can clean them up and re-create the
constraint:
    ALTER TABLE route_segments
        ADD CONSTRAINT uq_route_segment_member UNIQUE (route_id, segment_id);

Revision ID: 0015
Revises: 0014
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE dup_count integer;
        BEGIN
            SELECT count(*) INTO dup_count FROM (
                SELECT route_id, segment_id FROM route_segments
                GROUP BY route_id, segment_id HAVING count(*) > 1
            ) d;
            IF dup_count = 0 THEN
                ALTER TABLE route_segments
                    ADD CONSTRAINT uq_route_segment_member UNIQUE (route_id, segment_id);
            ELSE
                RAISE WARNING 'uq_route_segment_member not created: % route(s) contain a segment more than once. Remove the duplicates and add the constraint manually (see migration 0015).', dup_count;
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE route_segments DROP CONSTRAINT IF EXISTS uq_route_segment_member")
