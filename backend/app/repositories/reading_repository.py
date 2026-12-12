import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import desc, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel, TrafficSegment


class ReadingRepository:
    """
    Repository for managing TrafficReading entities.
    Readings are immutable and append-only. No soft-delete logic is required.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, reading_id: int) -> TrafficReading | None:
        return await self.session.get(TrafficReading, reading_id)

    async def exists_at(self, segment_id: uuid.UUID, recorded_at: datetime) -> bool:
        """True if the segment already has a reading with exactly this timestamp."""
        result = await self.session.execute(
            select(TrafficReading.id)
            .where(TrafficReading.segment_id == segment_id, TrafficReading.recorded_at == recorded_at)
            .limit(1)
        )
        return result.first() is not None

    async def get_latest_for_segment(self, segment_id: uuid.UUID) -> TrafficReading | None:
        stmt = (
            select(TrafficReading)
            .where(TrafficReading.segment_id == segment_id)
            .order_by(desc(TrafficReading.recorded_at))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_for_segments(
        self, segment_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, TrafficReading]:
        """
        Batch-fetches the latest reading for each segment in `segment_ids` in a single query.
        Returns a mapping of {segment_id: TrafficReading}.
        """
        if not segment_ids:
            return {}

        subq = (
            select(
                TrafficReading,
                func.row_number()
                .over(
                    partition_by=TrafficReading.segment_id,
                    order_by=desc(TrafficReading.recorded_at),
                )
                .label("rn"),
            )
            .where(TrafficReading.segment_id.in_(segment_ids))
            .subquery()
        )

        reading_alias = aliased(TrafficReading, subq)
        stmt = select(reading_alias).where(subq.c.rn == 1)
        result = await self.session.execute(stmt)
        readings = result.scalars().all()
        return {r.segment_id: r for r in readings}



    async def get_all(
        self,
        segment_id: uuid.UUID | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
        congestion_level: CongestionLevel | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[TrafficReading]:
        stmt = select(TrafficReading)
        if segment_id:
            stmt = stmt.where(TrafficReading.segment_id == segment_id)
        if from_dt:
            stmt = stmt.where(TrafficReading.recorded_at >= from_dt)
        if to_dt:
            stmt = stmt.where(TrafficReading.recorded_at <= to_dt)
        if congestion_level:
            stmt = stmt.where(TrafficReading.congestion_level == congestion_level)
            
        stmt = stmt.order_by(desc(TrafficReading.recorded_at)).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def create(
        self,
        segment_id: uuid.UUID,
        vehicle_count: int,
        average_speed_kmh: float,
        congestion_level: CongestionLevel,
        occupancy_percent: float | None,
        recorded_at: datetime,
    ) -> TrafficReading:
        reading = TrafficReading(
            segment_id=segment_id,
            vehicle_count=vehicle_count,
            average_speed_kmh=average_speed_kmh,
            congestion_level=congestion_level,
            occupancy_percent=occupancy_percent,
            recorded_at=recorded_at,
        )
        self.session.add(reading)
        await self.session.flush()
        return reading

    async def get_hourly_averages(
        self,
        segment_id: uuid.UUID | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> Sequence[dict]:
        """
        Calculates hourly averages of vehicle_count and average_speed_kmh.
        """
        # date_trunc on a timestamptz truncates in the *session* time zone: on a
        # server set to IST (UTC+05:30) "hours" would start at :30 UTC. Truncate
        # in UTC and convert back, so buckets are UTC hours on any server.
        hour_expr = func.timezone(
            'UTC', func.date_trunc('hour', func.timezone('UTC', TrafficReading.recorded_at))
        ).label('hour_bucket')
        
        stmt = select(
            hour_expr,
            func.avg(TrafficReading.vehicle_count).label('avg_vehicle_count'),
            func.avg(TrafficReading.average_speed_kmh).label('avg_speed_kmh')
        )
        
        if segment_id:
            stmt = stmt.where(TrafficReading.segment_id == segment_id)
        if from_dt:
            stmt = stmt.where(TrafficReading.recorded_at >= from_dt)
        if to_dt:
            stmt = stmt.where(TrafficReading.recorded_at <= to_dt)
            
        stmt = stmt.group_by(hour_expr).order_by(hour_expr)
        
        result = await self.session.execute(stmt)
        return [
            {
                "hour": row.hour_bucket,
                "avg_vehicle_count": float(row.avg_vehicle_count) if row.avg_vehicle_count is not None else 0.0,
                "avg_speed_kmh": float(row.avg_speed_kmh) if row.avg_speed_kmh is not None else 0.0,
            }
            for row in result.all()
        ]

    @staticmethod
    def _latest_reading_id_for_segment():
        """
        Correlated scalar subquery: id of the newest reading of the enclosing
        TrafficSegment row (ties on recorded_at broken by id).

        Evaluated once per segment and served by the
        (segment_id, recorded_at DESC) index, so cost scales with the number of
        segments rather than with the size of traffic_readings (AUDIT-004).
        """
        newest = aliased(TrafficReading)
        return (
            select(newest.id)
            .where(newest.segment_id == TrafficSegment.id)
            .order_by(desc(newest.recorded_at), desc(newest.id))
            .limit(1)
            .correlate(TrafficSegment)
            .scalar_subquery()
        )

    async def get_latest_per_segment(self) -> Sequence[dict]:
        """
        Returns the latest reading for each active (non-deleted) segment.
        Segments without any reading are omitted.
        """
        stmt = (
            select(TrafficReading, TrafficSegment)
            .select_from(TrafficSegment)
            .join(TrafficReading, TrafficReading.id == self._latest_reading_id_for_segment())
            .where(TrafficSegment.deleted_at.is_(None))
        )
        result = await self.session.execute(stmt)
        return [
            {
                "segment_id": r.segment_id,
                "reading": r,
                "segment": s,
            }
            for r, s in result.all()
        ]

    async def count_by_congestion_level(self) -> dict[str, int]:
        """
        Counts the number of latest readings per congestion level across all active segments.
        """
        stmt = (
            select(TrafficReading.congestion_level, func.count().label("count"))
            .select_from(TrafficSegment)
            .join(TrafficReading, TrafficReading.id == self._latest_reading_id_for_segment())
            .where(TrafficSegment.deleted_at.is_(None))
            .group_by(TrafficReading.congestion_level)
        )

        result = await self.session.execute(stmt)
        counts = {level.value: 0 for level in CongestionLevel}
        for row in result.all():
            counts[row.congestion_level.value] = row.count

        return counts

    def _epoch_bucket_expression(self, bucket_seconds: int):
        """
        SQL expression for floor(epoch(recorded_at) / bucket_seconds) * bucket_seconds.

        Buckets are aligned to the Unix epoch, which for 5/15/30/60-minute
        buckets equals truncating the UTC minute (the previous Python behaviour).
        """
        bucket_seconds = int(bucket_seconds)  # validated upstream; int() guards formatting
        column = f"{TrafficReading.__tablename__}.recorded_at"
        dialect = self.session.bind.dialect.name if self.session.bind is not None else "postgresql"
        if dialect == "sqlite":
            # SQLite stores DateTime as text; integer / integer is integer division.
            expr = f"(CAST(strftime('%s', {column}) AS INTEGER) / {bucket_seconds}) * {bucket_seconds}"
        else:
            expr = f"floor(extract(epoch from {column}) / {bucket_seconds}) * {bucket_seconds}"
        return literal_column(expr)

    async def get_bucketed_history(
        self,
        *,
        segment_id: uuid.UUID,
        from_dt: datetime,
        to_dt: datetime,
        bucket_minutes: int,
    ) -> list[dict]:
        """
        Aggregate one segment's readings into fixed time buckets inside the database.

        Returns one dict per non-empty bucket, ordered by bucket start:
        {bucket_start, avg_vehicle_count, avg_speed_kmh, reading_count}.
        """
        bucket = self._epoch_bucket_expression(bucket_minutes * 60).label("bucket_epoch")
        stmt = (
            select(
                bucket,
                func.avg(TrafficReading.vehicle_count).label("avg_vehicle_count"),
                func.avg(TrafficReading.average_speed_kmh).label("avg_speed_kmh"),
                func.count().label("reading_count"),
            )
            .where(
                TrafficReading.segment_id == segment_id,
                TrafficReading.recorded_at >= from_dt,
                TrafficReading.recorded_at <= to_dt,
            )
            .group_by(literal_column("bucket_epoch"))
            .order_by(literal_column("bucket_epoch"))
        )
        result = await self.session.execute(stmt)
        return [
            {
                "bucket_start": datetime.fromtimestamp(float(row.bucket_epoch), UTC),
                "avg_vehicle_count": float(row.avg_vehicle_count),
                "avg_speed_kmh": float(row.avg_speed_kmh),
                "reading_count": int(row.reading_count),
            }
            for row in result.all()
        ]

    async def count_congestion_in_range(
        self, from_dt: datetime, to_dt: datetime
    ) -> dict[CongestionLevel, int]:
        """Count readings grouped by congestion_level in a date range directly via SQL."""
        stmt = (
            select(TrafficReading.congestion_level, func.count().label("cnt"))
            .where(
                TrafficReading.recorded_at >= from_dt,
                TrafficReading.recorded_at <= to_dt,
            )
            .group_by(TrafficReading.congestion_level)
        )
        result = await self.session.execute(stmt)
        dist = {level: 0 for level in CongestionLevel}
        for row in result.all():
            dist[row.congestion_level] = row.cnt
        return dist
