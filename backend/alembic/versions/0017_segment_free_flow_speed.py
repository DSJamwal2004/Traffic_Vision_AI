"""Measured free-flow speed per segment

Live traffic APIs report each road's uncongested ("free-flow") speed. On Pune's
urban roads it is often far below the posted limit (signals, junctions), so
judging congestion against the limit marks empty roads as congested at night.
When this column is set, congestion and forecast scaling use it instead of
`speed_limit_kmh`; when NULL (simulation, manual data) nothing changes.

Additive and nullable: no rewrite of existing rows.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-05
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("traffic_segments", sa.Column("free_flow_speed_kmh", sa.Float(), nullable=True))
    op.create_check_constraint(
        "ck_segments_free_flow_speed",
        "traffic_segments",
        "free_flow_speed_kmh IS NULL OR free_flow_speed_kmh > 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_segments_free_flow_speed", "traffic_segments", type_="check")
    op.drop_column("traffic_segments", "free_flow_speed_kmh")
