"""
app/services/incident_service.py

Service for handling manual incident reports (e.g. accidents, road closures).
"""
import uuid

from app.core.logging import get_logger
from app.models.alert import AlertType
from app.models.user import User
from app.schemas.alert import AlertCreate, AlertUpdate
from app.schemas.incident import IncidentCreate
from app.services.alert_service import AlertService
from app.services.notification_service import AlertEventType, NotificationService

logger = get_logger(__name__)


class IncidentService:
    def __init__(
        self,
        alert_service: AlertService,
        notification_service: NotificationService,
    ) -> None:
        self._alert_service = alert_service
        self._notification_service = notification_service

    async def report_incident(self, data: IncidentCreate, user: User) -> None:
        """
        Ingest a manual incident report.
        Idempotent: updates existing alert of the same type on the segment if active.
        """
        # 1. Serialize with other incident reports and alert evaluation for this
        #    segment (PostgreSQL advisory lock; AUDIT-025): two concurrent reports
        #    can no longer both miss the existing alert and insert duplicates.
        await self._alert_service.alert_repo.lock_segment_for_alert_evaluation(data.segment_id)

        # 2. Check for existing active alert
        active_alert = await self._alert_service.alert_repo.get_active_for_segment_and_type(
            segment_id=data.segment_id,
            alert_type=data.incident_type,
            for_update=True
        )

        if not active_alert:
            # Create new
            create_data = AlertCreate(
                segment_id=data.segment_id,
                title=data.title,
                description=data.description,
                alert_type=data.incident_type,
                severity=data.severity,
            )
            alert = await self._alert_service.create_alert(data=create_data, created_by=user.id)
            logger.info("IncidentService: Created new %s alert %s", data.incident_type, alert.id)
            
            # Generate notifications for the CREATED event
            await self._notification_service.notify_alert_event(alert, AlertEventType.CREATED)
        elif (
            active_alert.title == data.title
            and active_alert.description == data.description
            and active_alert.severity == data.severity
        ):
            # Identical re-report of the same incident: nothing changed, nothing to notify.
            logger.info("IncidentService: duplicate report ignored for alert %s", active_alert.id)
        else:
            # Update existing
            update_data = AlertUpdate(
                title=data.title,
                description=data.description,
                severity=data.severity,
            )
            alert = await self._alert_service.update_alert(alert_id=active_alert.id, data=update_data)
            logger.info("IncidentService: Updated existing %s alert %s", data.incident_type, alert.id)
            
            # Notify the UPDATED event. Its key hashes title/description/severity, so a
            # repeated identical report is deduplicated while real changes notify (AUDIT-011).
            await self._notification_service.notify_alert_event(alert, AlertEventType.UPDATED)
