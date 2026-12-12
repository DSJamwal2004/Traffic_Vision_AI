"""Event-aware notification deduplication (AUDIT-011)

Replaces UNIQUE (recipient_user_id, alert_id) with UNIQUE (recipient_user_id,
event_key) so that alert escalations and incident updates can notify again
while re-processing the same event stays idempotent. Existing rows were all
"alert created" notifications and are backfilled as "<alert_id>:CREATED".

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("notifications", sa.Column("event_key", sa.String(length=120), nullable=True))
    # The suffix is a bound parameter: a literal ':CREATED' inside text() would be
    # parsed as a bind placeholder.
    op.execute(
        sa.text(
            "UPDATE notifications SET event_key = CAST(alert_id AS VARCHAR) || :suffix "
            "WHERE event_key IS NULL"
        ).bindparams(suffix=":CREATED")
    )
    op.alter_column("notifications", "event_key", existing_type=sa.String(length=120), nullable=False)
    op.drop_constraint("uq_notifications_recipient_alert", "notifications", type_="unique")
    op.create_unique_constraint(
        "uq_notifications_recipient_event", "notifications", ["recipient_user_id", "event_key"]
    )
    op.create_index("ix_notifications_alert_id", "notifications", ["alert_id"], unique=False)


def downgrade() -> None:
    # Only one notification per (recipient, alert) may survive the old constraint:
    # keep the CREATED notification and drop event notifications (escalations/updates).
    op.drop_index("ix_notifications_alert_id", table_name="notifications")
    op.execute(
        sa.text("DELETE FROM notifications WHERE event_key NOT LIKE :pattern").bindparams(pattern="%:CREATED")
    )
    op.drop_constraint("uq_notifications_recipient_event", "notifications", type_="unique")
    op.create_unique_constraint(
        "uq_notifications_recipient_alert", "notifications", ["recipient_user_id", "alert_id"]
    )
    op.drop_column("notifications", "event_key")
