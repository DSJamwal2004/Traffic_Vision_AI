"""At most one active system-generated CONGESTION alert per segment (AUDIT-010)

Existing duplicates (possible before AUDIT-009/010, e.g. from two ingestion
loops) are resolved first, keeping the newest active alert per segment.

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PREDICATE = (
    "status = 'ACTIVE' AND alert_type = 'CONGESTION' AND created_by IS NULL AND deleted_at IS NULL"
)


def upgrade() -> None:
    # Block concurrent alert writes (e.g. old-version processes during a rolling
    # deploy) between the de-duplication and the index build; reads continue.
    op.execute("LOCK TABLE alerts IN SHARE ROW EXCLUSIVE MODE")
    op.execute(
        sa.text(
            f"""
            UPDATE alerts
               SET status = 'RESOLVED', resolved_at = now(), updated_at = now()
             WHERE id IN (
                   SELECT id FROM (
                       SELECT id,
                              row_number() OVER (
                                  PARTITION BY segment_id ORDER BY created_at DESC, id DESC
                              ) AS rn
                         FROM alerts
                        WHERE {PREDICATE}
                   ) ranked
                    WHERE ranked.rn > 1
             )
            """
        )
    )
    op.create_index(
        "uq_alerts_active_system_congestion",
        "alerts",
        ["segment_id"],
        unique=True,
        postgresql_where=sa.text(PREDICATE),
    )


def downgrade() -> None:
    op.drop_index("uq_alerts_active_system_congestion", table_name="alerts")
