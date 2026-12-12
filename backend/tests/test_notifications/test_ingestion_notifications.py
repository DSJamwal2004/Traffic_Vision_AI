"""
tests/test_notifications/test_ingestion_notifications.py

AUDIT-003 regression tests: simulated ingestion must never depend on a fixed
user id. Runs on SQLite with PRAGMA foreign_keys=ON (fk_test_db), so an
invalid recipient_user_id would raise an IntegrityError.
"""
import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.notification import Notification
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel, TrafficSegment
from app.models.user import User, UserRole
from app.schemas.traffic_ingestion import TrafficReadingInput
from app.services.ingestion_service import TrafficIngestionService
from app.services.traffic_provider import TrafficProvider


class _FixedProvider(TrafficProvider):
    def __init__(self, segment_ids: list[uuid.UUID], level: CongestionLevel) -> None:
        self.segment_ids = segment_ids
        self.level = level

    async def get_current_readings(self) -> list[TrafficReadingInput]:
        return [
            TrafficReadingInput(
                segment_id=sid,
                vehicle_count=120,
                average_speed_kmh=4.0,
                congestion_level=self.level,
                occupancy_percent=95.0,
            )
            for sid in self.segment_ids
        ]


async def _segment(db: AsyncSession) -> uuid.UUID:
    seg = TrafficSegment(
        name="Ingestion FK segment",
        start_point="A",
        end_point="B",
        start_latitude=18.5,
        start_longitude=73.7,
        end_latitude=18.6,
        end_longitude=73.8,
        length_km=1.0,
        speed_limit_kmh=50,
    )
    db.add(seg)
    await db.commit()
    return seg.id


async def _user(db: AsyncSession, email: str, role: UserRole, is_active: bool = True) -> User:
    user = User(
        full_name=email.split("@")[0],
        email=email,
        hashed_password=hash_password("Recipient1"),
        role=role,
        is_active=is_active,
    )
    db.add(user)
    await db.commit()
    return user


async def _count(db: AsyncSession, model) -> int:
    return (await db.execute(select(func.count()).select_from(model))).scalar_one()


async def test_fk_enforcement_is_active(fk_test_db: AsyncSession) -> None:
    """Sanity check: the fixture really enforces foreign keys."""
    if fk_test_db.bind.dialect.name == "sqlite":  # PostgreSQL always enforces them
        assert (await fk_test_db.execute(text("PRAGMA foreign_keys"))).scalar_one() == 1
    seg_id = await _segment(fk_test_db)
    alert = Alert(
        segment_id=seg_id, title="t", alert_type=AlertType.CONGESTION,
        severity=AlertSeverity.CRITICAL, status=AlertStatus.ACTIVE,
    )
    fk_test_db.add(alert)
    await fk_test_db.commit()
    fk_test_db.add(Notification(recipient_user_id=uuid.uuid4(), alert_id=alert.id, title="t", message="m"))
    with pytest.raises(IntegrityError):
        await fk_test_db.commit()
    await fk_test_db.rollback()


async def test_fresh_database_without_users(fk_test_db: AsyncSession) -> None:
    seg_id = await _segment(fk_test_db)
    service = TrafficIngestionService(fk_test_db)

    await service.ingest_traffic_tick(_FixedProvider([seg_id], CongestionLevel.STANDSTILL))

    assert await _count(fk_test_db, TrafficReading) == 1
    alerts = (await fk_test_db.execute(select(Alert))).scalars().all()
    assert len(alerts) == 1 and alerts[0].status == AlertStatus.ACTIVE
    assert await _count(fk_test_db, Notification) == 0


async def test_admin_receives_notification(fk_test_db: AsyncSession) -> None:
    seg_id = await _segment(fk_test_db)
    admin = await _user(fk_test_db, "admin@ingest.example.com", UserRole.ADMIN)

    await TrafficIngestionService(fk_test_db).ingest_traffic_tick(
        _FixedProvider([seg_id], CongestionLevel.STANDSTILL)
    )

    notes = (await fk_test_db.execute(select(Notification))).scalars().all()
    assert [n.recipient_user_id for n in notes] == [admin.id]


async def test_traffic_controller_receives_notification(fk_test_db: AsyncSession) -> None:
    seg_id = await _segment(fk_test_db)
    controller = await _user(fk_test_db, "tc@ingest.example.com", UserRole.TRAFFIC_CONTROLLER)

    await TrafficIngestionService(fk_test_db).ingest_traffic_tick(
        _FixedProvider([seg_id], CongestionLevel.STANDSTILL)
    )

    notes = (await fk_test_db.execute(select(Notification))).scalars().all()
    assert [n.recipient_user_id for n in notes] == [controller.id]


async def test_multiple_recipients_no_duplicates_and_role_filtering(fk_test_db: AsyncSession) -> None:
    seg_id = await _segment(fk_test_db)
    admin = await _user(fk_test_db, "admin@ingest.example.com", UserRole.ADMIN)
    controller = await _user(fk_test_db, "tc@ingest.example.com", UserRole.TRAFFIC_CONTROLLER)
    await _user(fk_test_db, "public@ingest.example.com", UserRole.PUBLIC_USER)
    await _user(fk_test_db, "gone@ingest.example.com", UserRole.ADMIN, is_active=False)

    service = TrafficIngestionService(fk_test_db)
    provider = _FixedProvider([seg_id], CongestionLevel.STANDSTILL)
    await service.ingest_traffic_tick(provider)
    # A second standstill tick keeps the same active alert: no new alert, no new notifications.
    await service.ingest_traffic_tick(provider)

    assert await _count(fk_test_db, TrafficReading) == 2
    assert await _count(fk_test_db, Alert) == 1
    notes = (await fk_test_db.execute(select(Notification))).scalars().all()
    assert sorted(n.recipient_user_id for n in notes) == sorted([admin.id, controller.id])

    # Re-running notification generation for the same alert is idempotent.
    alert = (await fk_test_db.execute(select(Alert))).scalar_one()
    again = await service.notification_service.generate_notifications_for_alert(alert)
    await fk_test_db.commit()
    assert again == []
    assert await _count(fk_test_db, Notification) == 2


async def test_notification_failure_keeps_readings_and_alerts(fk_test_db: AsyncSession) -> None:
    seg_id = await _segment(fk_test_db)
    await _user(fk_test_db, "admin@ingest.example.com", UserRole.ADMIN)

    class _ExplodingNotifications:
        async def notify_alert_event(self, alert, event_type=None):  # noqa: ANN001
            raise RuntimeError("delivery backend down")

    service = TrafficIngestionService(fk_test_db, notification_service=_ExplodingNotifications())
    await service.ingest_traffic_tick(_FixedProvider([seg_id], CongestionLevel.STANDSTILL))

    assert await _count(fk_test_db, TrafficReading) == 1
    assert await _count(fk_test_db, Alert) == 1
    assert await _count(fk_test_db, Notification) == 0


async def test_recovery_still_resolves_alert(fk_test_db: AsyncSession) -> None:
    """Existing debouncing behaviour is preserved."""
    seg_id = await _segment(fk_test_db)
    service = TrafficIngestionService(fk_test_db)
    await service.ingest_traffic_tick(_FixedProvider([seg_id], CongestionLevel.STANDSTILL))
    await service.ingest_traffic_tick(_FixedProvider([seg_id], CongestionLevel.LIGHT))

    alert = (await fk_test_db.execute(select(Alert))).scalar_one()
    assert alert.status == AlertStatus.RESOLVED
    assert alert.resolved_at is not None
