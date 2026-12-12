"""Per-segment query point for live traffic providers

Segments are stored as two endpoints. Querying a traffic API at the straight-line
midpoint can land on a side street (seen live: an 80 km/h road matched a local
road with a 21 km/h free-flow speed). `probe_latitude`/`probe_longitude` hold a
point on the actual road, set by `scripts/calibrate_probe_points.py`. When NULL,
providers keep using the midpoint.

Additive and nullable: no rewrite of existing rows.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-05
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: Union[str, None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("traffic_segments", sa.Column("probe_latitude", sa.Float(), nullable=True))
    op.add_column("traffic_segments", sa.Column("probe_longitude", sa.Float(), nullable=True))
    op.create_check_constraint(
        "ck_segments_probe_point",
        "traffic_segments",
        "(probe_latitude IS NULL AND probe_longitude IS NULL) OR "
        "(probe_latitude BETWEEN -90 AND 90 AND probe_longitude BETWEEN -180 AND 180)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_segments_probe_point", "traffic_segments", type_="check")
    op.drop_column("traffic_segments", "probe_longitude")
    op.drop_column("traffic_segments", "probe_latitude")
