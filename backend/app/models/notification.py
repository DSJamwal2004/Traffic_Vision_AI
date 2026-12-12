"""
app/models/notification.py

SQLAlchemy 2.x ORM model for the Notification entity.
"""
import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class NotificationStatus(str, Enum):
    """Tracks the status of a notification."""
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"


def _default_event_key(context) -> str:  # noqa: ANN001
    """Rows inserted without an explicit event key represent the alert's creation."""
    return f"{context.get_current_parameters()['alert_id']}:CREATED"


class Notification(Base):
    """ORM model representing a user notification.

    Deduplication is per alert *event* (AUDIT-011): one notification per
    (recipient, event_key). Event keys are built by NotificationService, e.g.
    "<alert_id>:CREATED", "<alert_id>:ESCALATED:CRITICAL",
    "<alert_id>:UPDATED:<content-hash>".
    """

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("recipient_user_id", "event_key", name="uq_notifications_recipient_event"),
        Index("ix_notifications_alert_id", "alert_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    alert_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("alerts.id", ondelete="CASCADE"),
        nullable=False,
    )

    event_key: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        default=_default_event_key,
        doc="Identity of the alert event this notification reports (dedup key).",
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[NotificationStatus] = mapped_column(
        SAEnum(NotificationStatus, name="notification_status", create_type=False, native_enum=True),
        nullable=False,
        default=NotificationStatus.PENDING,
    )

    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    def __repr__(self) -> str:
        return (
            f"<Notification id={self.id} recipient={self.recipient_user_id} "
            f"alert={self.alert_id} status={self.status}>"
        )
