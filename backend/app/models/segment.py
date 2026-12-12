"""
app/models/segment.py

SQLAlchemy 2.x ORM model for the TrafficSegment entity.
"""
import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SegmentStatus(str, Enum):
    """
    Operational state of a traffic segment.
    """
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE"
    CLOSED = "CLOSED"


class CongestionLevel(str, Enum):
    """
    Congestion level of a traffic segment/reading.
    """
    FREE_FLOW = "FREE_FLOW"
    LIGHT = "LIGHT"
    MODERATE = "MODERATE"
    HEAVY = "HEAVY"
    STANDSTILL = "STANDSTILL"


class TrafficSegment(Base):
    """ORM model representing a monitored road segment."""

    __tablename__ = "traffic_segments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    start_point: Mapped[str] = mapped_column(String(255), nullable=False)
    end_point: Mapped[str] = mapped_column(String(255), nullable=False)

    start_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    start_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    end_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    end_longitude: Mapped[float] = mapped_column(Float, nullable=False)

    length_km: Mapped[float] = mapped_column(Float, nullable=False)
    speed_limit_kmh: Mapped[int] = mapped_column(Integer, nullable=False)
    # Uncongested speed measured by a live traffic provider (migration 0017).
    # NULL for simulated/manual data; see reference_speed_kmh.
    free_flow_speed_kmh: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    # A point on the actual road for live-traffic queries (migration 0018), set by
    # scripts/calibrate_probe_points.py. NULL: the straight-line midpoint is used.
    probe_latitude: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    probe_longitude: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)

    camera_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("traffic_cameras.id", ondelete="SET NULL"),
        nullable=True,
    )

    status: Mapped[SegmentStatus] = mapped_column(
        SAEnum(SegmentStatus, name="segment_status", native_enum=True, create_type=False),
        nullable=False,
        default=SegmentStatus.ACTIVE,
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

    @property
    def reference_speed_kmh(self) -> float:
        """
        The speed this road normally flows at, used to judge congestion and to
        scale forecasts: the measured free-flow speed when a live provider
        supplies one, otherwise the posted limit. Urban free-flow speeds are
        often well below the limit, so using the limit there would label
        empty roads as congested.
        """
        if self.free_flow_speed_kmh and self.free_flow_speed_kmh > 0:
            return float(self.free_flow_speed_kmh)
        return float(self.speed_limit_kmh)

    @property
    def midpoint(self) -> tuple[float, float]:
        return (
            (self.start_latitude + self.end_latitude) / 2,
            (self.start_longitude + self.end_longitude) / 2,
        )

    @property
    def query_point(self) -> tuple[float, float]:
        """Where live traffic providers sample this road: the calibrated point, else the midpoint."""
        if self.probe_latitude is not None and self.probe_longitude is not None:
            return (self.probe_latitude, self.probe_longitude)
        return self.midpoint

    def __repr__(self) -> str:
        return (
            f"<TrafficSegment id={self.id} name={self.name!r} "
            f"status={self.status} deleted={self.deleted_at is not None}>"
        )
