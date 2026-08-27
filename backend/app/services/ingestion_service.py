import uuid
from datetime import datetime, UTC
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.services.traffic_provider import TrafficProvider
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.notification import Notification
from app.core.logging import get_logger

logger = get_logger(__name__)

class TrafficIngestionService:
    """
    Consumes traffic reading inputs from a TrafficProvider, persisting them to the database
    and evaluating simple rules (e.g. alert debouncing).
    """
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def ingest_traffic_tick(self, provider: TrafficProvider) -> None:
        """Fetch readings from provider and write to DB safely."""
        readings = await provider.get_current_readings()
        now = datetime.now(UTC)
        
        db_readings = []
        for r in readings:
            db_readings.append(
                TrafficReading(
                    segment_id=r.segment_id,
                    vehicle_count=r.vehicle_count,
                    average_speed_kmh=r.average_speed_kmh,
                    congestion_level=r.congestion_level,
                    occupancy_percent=r.occupancy_percent,
                    recorded_at=now
                )
            )
        
        self.session.add_all(db_readings)
        await self.session.commit()

        # Handle Alert Debouncing
        await self._evaluate_alerts(readings)

    async def _evaluate_alerts(self, readings: list) -> None:
        """
        Evaluate traffic against congestion thresholds.
        If STANDSTILL, ensure an active alert exists.
        If MODERATE/LIGHT/FREE_FLOW, resolve active congestion alerts.
        """
        now = datetime.now(UTC)
        
        # Get active congestion alerts to compare state
        stmt = (
            select(Alert)
            .where(Alert.status == AlertStatus.ACTIVE)
            .where(Alert.alert_type == AlertType.CONGESTION)
        )
        active_alerts_result = await self.session.execute(stmt)
        active_alerts = {a.segment_id: a for a in active_alerts_result.scalars().all()}

        for r in readings:
            is_critical = r.congestion_level in [CongestionLevel.STANDSTILL]
            is_recovered = r.congestion_level in [
                CongestionLevel.FREE_FLOW, 
                CongestionLevel.LIGHT, 
                CongestionLevel.MODERATE
            ]

            if is_critical and r.segment_id not in active_alerts:
                # Create a new alert
                alert = Alert(
                    id=uuid.uuid4(),
                    segment_id=r.segment_id,
                    title="Severe Traffic Congestion Detected",
                    description="Live simulation detected a standstill.",
                    severity=AlertSeverity.CRITICAL,
                    status=AlertStatus.ACTIVE,
                    alert_type=AlertType.CONGESTION
                )
                self.session.add(alert)
                
                # We usually add a notification too for UI updates, simulating system alerts
                admin_id = uuid.UUID('4cb9a4fe-f6d7-4838-9b66-005603b4653f') # Documented admin uuid
                notif = Notification(
                    id=uuid.uuid4(),
                    recipient_user_id=admin_id,
                    alert_id=alert.id,
                    title=alert.title,
                    message=alert.description
                )
                self.session.add(notif)
                logger.info(f"Created new CONGESTION alert for segment {r.segment_id}")

            elif is_recovered and r.segment_id in active_alerts:
                # Resolve the alert
                alert = active_alerts[r.segment_id]
                alert.status = AlertStatus.RESOLVED
                alert.resolved_at = now
                alert.updated_at = now
                logger.info(f"Resolved CONGESTION alert for segment {r.segment_id}")

        await self.session.commit()
