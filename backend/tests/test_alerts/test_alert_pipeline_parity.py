"""
tests/test_alerts/test_alert_pipeline_parity.py

AUDIT-010 + AUDIT-011: simulated ingestion and manual readings share one alert
pipeline, and alert events notify recipients exactly once per event.
Runs with SQLite foreign keys enforced (fk_test_db).
"""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.notification import Notification
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel as CL, TrafficSegment
from app.models.user import User, UserRole
from app.repositories.alert_repository import AlertRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.reading_repository import ReadingRepository
from app.repositories.segment_repository import SegmentRepository
from app.repositories.user_repository import UserRepository
from app.schemas.incident import IncidentCreate
from app.schemas.reading import ReadingCreate
from app.schemas.traffic_ingestion import TrafficReadingInput
from app.services.alert_evaluator import AlertEvaluatorService
from app.services.alert_service import AlertService
from app.services.incident_service import IncidentService
from app.services.ingestion_service import TrafficIngestionService
from app.services.notification_provider import LogNotificationProvider
from app.services.notification_service import AlertEventType, NotificationService, alert_event_key
from app.services.reading_service import ReadingService
from app.services.traffic_provider import TrafficProvider

SEQUENCE = [CL.FREE_FLOW, CL.HEAVY, CL.HEAVY, CL.STANDSTILL, CL.STANDSTILL, CL.HEAVY,
            CL.MODERATE, CL.STANDSTILL, CL.LIGHT, CL.HEAVY]


# ── helpers ───────────────────────────────────────────────────────────────────

def _kind(event_key: str) -> str:
    """Event key without the alert id and the per-state version suffix:
    'CREATED', 'ESCALATED:CRITICAL', 'UPDATED:<hash>'."""
    kind = event_key.split(":", 1)[1]
    return kind if kind == "CREATED" else kind.rsplit(":", 1)[0]


async def _segment(db: AsyncSession) -> uuid.UUID:
    seg = TrafficSegment(name="Parity segment", start_point="a", end_point="b", start_latitude=18.5,
                         start_longitude=73.7, end_latitude=18.6, end_longitude=73.8,
                         length_km=1.0, speed_limit_kmh=60)
    db.add(seg)
    await db.commit()
    return seg.id


async def _user(db: AsyncSession, email: str, role: UserRole, active: bool = True) -> User:
    user = User(full_name="u", email=email, hashed_password=hash_password("Recipient1"), role=role, is_active=active)
    db.add(user)
    await db.commit()
    return user


def _notification_service(db: AsyncSession) -> NotificationService:
    return NotificationService(NotificationRepository(db), UserRepository(db), LogNotificationProvider())


def _evaluator(db: AsyncSession) -> AlertEvaluatorService:
    return AlertEvaluatorService(AlertService(AlertRepository(db), SegmentRepository(db)), _notification_service(db))


class _OneReading(TrafficProvider):
    def __init__(self, segment_id: uuid.UUID) -> None:
        self.segment_id = segment_id
        self.level = CL.FREE_FLOW

    async def get_current_readings(self):
        return [TrafficReadingInput(segment_id=self.segment_id, vehicle_count=150,
                                    average_speed_kmh=12.5, congestion_level=self.level)]


async def _history(db: AsyncSession, segment_id: uuid.UUID) -> dict:
    alerts = (await db.execute(
        select(Alert).where(Alert.segment_id == segment_id).order_by(Alert.created_at)
    )).scalars().all()
    notes = (await db.execute(select(Notification).order_by(Notification.created_at))).scalars().all()
    alert_index = {a.id: i for i, a in enumerate(alerts)}
    return {
        "alerts": [(a.title, a.description, a.severity, a.status, a.alert_type, a.created_by) for a in alerts],
        "notifications": sorted(
            (alert_index[n.alert_id], _kind(n.event_key), n.title) for n in notes
        ),
    }


async def _run_simulated(db: AsyncSession, segment_id: uuid.UUID) -> None:
    provider = _OneReading(segment_id)
    service = TrafficIngestionService(db)
    for level in SEQUENCE:
        provider.level = level
        await service.ingest_traffic_tick(provider)


async def _run_manual(db: AsyncSession, segment_id: uuid.UUID) -> None:
    service = ReadingService(ReadingRepository(db), SegmentRepository(db), alert_evaluator=_evaluator(db))
    start = datetime.now(UTC) - timedelta(minutes=30)
    for i, level in enumerate(SEQUENCE):
        await service.submit_reading(ReadingCreate(
            segment_id=segment_id, vehicle_count=150, average_speed_kmh=12.5,
            congestion_level=level, recorded_at=start + timedelta(minutes=i),
        ))
        await db.commit()  # what get_db does at the end of each request


# ── AUDIT-010: one pipeline ──────────────────────────────────────────────────

async def test_simulated_and_manual_sources_produce_identical_alert_histories(tmp_path) -> None:
    from sqlalchemy import event
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.core.database import Base

    histories = []
    for name, runner in (("sim", _run_simulated), ("manual", _run_manual)):
        engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / name}.db")

        @event.listens_for(engine.sync_engine, "connect")
        def _fk(dbapi_connection, _record):  # noqa: ANN001
            dbapi_connection.execute("PRAGMA foreign_keys=ON")

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            await _user(db, "admin@parity.example.com", UserRole.ADMIN)
            await _user(db, "tc@parity.example.com", UserRole.TRAFFIC_CONTROLLER)
            seg = await _segment(db)
            await runner(db, seg)
            histories.append(await _history(db, seg))
        await engine.dispose()

    sim, manual = histories
    assert sim == manual
    # Expected lifecycle: HIGH -> escalated CRITICAL -> resolved; CRITICAL -> resolved; HIGH active.
    assert [(a[2], a[3]) for a in sim["alerts"]] == [
        (AlertSeverity.CRITICAL, AlertStatus.RESOLVED),
        (AlertSeverity.CRITICAL, AlertStatus.RESOLVED),
        (AlertSeverity.HIGH, AlertStatus.ACTIVE),
    ]
    # 2 recipients x (created, escalated) + 2 x created + 2 x created
    assert len(sim["notifications"]) == 8


async def test_heavy_traffic_from_simulation_now_raises_high_alert(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    provider = _OneReading(seg)
    provider.level = CL.HEAVY
    await TrafficIngestionService(fk_test_db).ingest_traffic_tick(provider)
    alert = (await fk_test_db.execute(select(Alert))).scalar_one()
    assert (alert.severity, alert.status, alert.created_by) == (AlertSeverity.HIGH, AlertStatus.ACTIVE, None)


async def test_manual_readings_now_auto_resolve(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    ev = _evaluator(fk_test_db)
    await ev.evaluate(segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    event = await ev.evaluate(segment_id=seg, congestion_level=CL.LIGHT, vehicle_count=1, average_speed_kmh=40.0)
    assert event.action == "RESOLVED" and event.notify_as is None
    assert (await fk_test_db.execute(select(Alert))).scalar_one().status == AlertStatus.RESOLVED


async def test_operator_created_congestion_alert_is_not_auto_resolved(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    operator = await _user(fk_test_db, "tc@ops.example.com", UserRole.TRAFFIC_CONTROLLER)
    fk_test_db.add(Alert(segment_id=seg, created_by=operator.id, title="Manual congestion",
                         alert_type=AlertType.CONGESTION, severity=AlertSeverity.HIGH, status=AlertStatus.ACTIVE))
    await fk_test_db.commit()
    event = await _evaluator(fk_test_db).evaluate(
        segment_id=seg, congestion_level=CL.FREE_FLOW, vehicle_count=1, average_speed_kmh=60.0)
    assert event is None
    assert (await fk_test_db.execute(select(Alert))).scalar_one().status == AlertStatus.ACTIVE


async def test_severity_is_not_lowered_while_active(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    ev = _evaluator(fk_test_db)
    await ev.evaluate(segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    assert await ev.evaluate(segment_id=seg, congestion_level=CL.HEAVY, vehicle_count=1, average_speed_kmh=9.0) is None
    assert (await fk_test_db.execute(select(Alert))).scalar_one().severity == AlertSeverity.CRITICAL


async def test_multiple_active_operator_congestion_alerts_do_not_break_evaluation(fk_test_db: AsyncSession) -> None:
    # Operator-created alerts are not covered by the one-active-system-alert index,
    # so several may be active on one segment; evaluation must not fail on them.
    seg = await _segment(fk_test_db)
    operator = await _user(fk_test_db, "tc@dup.example.com", UserRole.TRAFFIC_CONTROLLER)
    for _ in range(2):
        fk_test_db.add(Alert(segment_id=seg, created_by=operator.id, title="Operator duplicate",
                             alert_type=AlertType.CONGESTION, severity=AlertSeverity.CRITICAL,
                             status=AlertStatus.ACTIVE))
    await fk_test_db.commit()
    event = await _evaluator(fk_test_db).evaluate(
        segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    assert event is None  # no MultipleResultsFound, no third alert


async def test_database_allows_one_active_system_congestion_alert_per_segment(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    operator = await _user(fk_test_db, "tc@uq.example.com", UserRole.TRAFFIC_CONTROLLER)

    def alert(**kw) -> Alert:
        data = dict(segment_id=seg, title="System congestion", alert_type=AlertType.CONGESTION,
                    severity=AlertSeverity.HIGH, status=AlertStatus.ACTIVE)
        data.update(kw)
        return Alert(**data)

    # Allowed alongside the first system alert: resolved ones, operator ones, other types.
    fk_test_db.add_all([alert(), alert(status=AlertStatus.RESOLVED), alert(created_by=operator.id),
                        alert(alert_type=AlertType.ACCIDENT)])
    await fk_test_db.commit()

    fk_test_db.add(alert(title="Concurrent duplicate"))
    with pytest.raises(IntegrityError):
        await fk_test_db.commit()
    await fk_test_db.rollback()


async def test_escalating_operator_alert_keeps_operator_text(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    operator = await _user(fk_test_db, "tc@esc.example.com", UserRole.TRAFFIC_CONTROLLER)
    fk_test_db.add(Alert(segment_id=seg, created_by=operator.id, title="Crash near exit 4",
                         description="Two lanes blocked", alert_type=AlertType.CONGESTION,
                         severity=AlertSeverity.HIGH, status=AlertStatus.ACTIVE))
    await fk_test_db.commit()
    event = await _evaluator(fk_test_db).evaluate(
        segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    assert event.action == "ESCALATED"
    alert = (await fk_test_db.execute(select(Alert))).scalar_one()
    assert (alert.title, alert.description, alert.severity, alert.created_by) == (
        "Crash near exit 4", "Two lanes blocked", AlertSeverity.CRITICAL, operator.id)


# ── AUDIT-010: back-dated manual readings ────────────────────────────────────

def _reading_service(db: AsyncSession) -> ReadingService:
    return ReadingService(ReadingRepository(db), SegmentRepository(db), alert_evaluator=_evaluator(db))


def _manual(seg: uuid.UUID, level: CL, at: datetime) -> ReadingCreate:
    return ReadingCreate(segment_id=seg, vehicle_count=150, average_speed_kmh=5.0,
                         congestion_level=level, recorded_at=at)


async def test_stale_manual_reading_is_stored_but_does_not_raise_alert(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    await _reading_service(fk_test_db).submit_reading(
        _manual(seg, CL.STANDSTILL, datetime.now(UTC) - timedelta(hours=3)))
    await fk_test_db.commit()
    assert len((await fk_test_db.execute(select(TrafficReading))).scalars().all()) == 1
    assert (await fk_test_db.execute(select(Alert))).scalars().all() == []


async def test_backfilled_reading_older_than_latest_does_not_change_live_state(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    svc = _reading_service(fk_test_db)
    now = datetime.now(UTC)
    await svc.submit_reading(_manual(seg, CL.STANDSTILL, now - timedelta(minutes=2)))   # live: CRITICAL
    await fk_test_db.commit()
    await svc.submit_reading(_manual(seg, CL.FREE_FLOW, now - timedelta(minutes=10)))   # older back-fill
    await fk_test_db.commit()
    alert = (await fk_test_db.execute(select(Alert))).scalar_one()
    assert (alert.severity, alert.status) == (AlertSeverity.CRITICAL, AlertStatus.ACTIVE)

    await svc.submit_reading(_manual(seg, CL.FREE_FLOW, now - timedelta(minutes=1)))    # newest: recovery
    await fk_test_db.commit()
    await fk_test_db.refresh(alert)
    assert alert.status == AlertStatus.RESOLVED


# ── AUDIT-011: event-aware notifications ─────────────────────────────────────

async def _notes(db: AsyncSession) -> list[Notification]:
    return list((await db.execute(select(Notification))).scalars().all())


async def test_escalation_notifies_each_recipient_again(fk_test_db: AsyncSession) -> None:
    admin = await _user(fk_test_db, "a@n.example.com", UserRole.ADMIN)
    tc = await _user(fk_test_db, "t@n.example.com", UserRole.TRAFFIC_CONTROLLER)
    await _user(fk_test_db, "p@n.example.com", UserRole.PUBLIC_USER)
    await _user(fk_test_db, "off@n.example.com", UserRole.ADMIN, active=False)
    seg = await _segment(fk_test_db)
    ev = _evaluator(fk_test_db)

    for level in (CL.HEAVY, CL.STANDSTILL):
        event = await ev.evaluate(segment_id=seg, congestion_level=level, vehicle_count=1, average_speed_kmh=5.0)
        await ev.notify([event])
        await fk_test_db.commit()

    notes = await _notes(fk_test_db)
    assert sorted((n.recipient_user_id, _kind(n.event_key)) for n in notes) == sorted([
        (admin.id, "CREATED"), (tc.id, "CREATED"),
        (admin.id, "ESCALATED:CRITICAL"), (tc.id, "ESCALATED:CRITICAL"),
    ])
    escalated = [n for n in notes if "ESCALATED" in n.event_key]
    assert all(n.title.startswith("Alert escalated to CRITICAL") for n in escalated)


async def test_repeated_event_processing_is_idempotent(fk_test_db: AsyncSession) -> None:
    await _user(fk_test_db, "a@n.example.com", UserRole.ADMIN)
    seg = await _segment(fk_test_db)
    ev = _evaluator(fk_test_db)
    created = await ev.evaluate(segment_id=seg, congestion_level=CL.HEAVY, vehicle_count=1, average_speed_kmh=5.0)
    escalated = await ev.evaluate(segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    svc = ev.notification_service
    first = await ev.notify([created, escalated])
    second = await ev.notify([created, escalated])                       # same events again
    third = len(await svc.notify_alert_event(escalated.alert, AlertEventType.ESCALATED))
    await fk_test_db.commit()
    assert (first, second, third) == (2, 0, 0)
    assert len(await _notes(fk_test_db)) == 2


async def test_no_recipients_is_a_no_op(fk_test_db: AsyncSession) -> None:
    seg = await _segment(fk_test_db)
    ev = _evaluator(fk_test_db)
    event = await ev.evaluate(segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    assert await ev.notify([event]) == 0
    await fk_test_db.commit()
    assert await _notes(fk_test_db) == []


async def test_incident_updates_notify_once_per_distinct_change(fk_test_db: AsyncSession) -> None:
    admin = await _user(fk_test_db, "a@i.example.com", UserRole.ADMIN)
    await _user(fk_test_db, "t@i.example.com", UserRole.TRAFFIC_CONTROLLER)
    seg = await _segment(fk_test_db)
    incidents = IncidentService(AlertService(AlertRepository(fk_test_db), SegmentRepository(fk_test_db)),
                                _notification_service(fk_test_db))

    def report(**overrides) -> IncidentCreate:
        data = {"segment_id": seg, "title": "Collision on northbound lane", "description": "2 cars",
                "incident_type": AlertType.ACCIDENT, "severity": AlertSeverity.HIGH}
        data.update(overrides)
        return IncidentCreate(**data)

    await incidents.report_incident(report(), admin)                      # create  -> 2
    await incidents.report_incident(report(description="3 cars"), admin)  # update  -> 2
    await incidents.report_incident(report(description="3 cars"), admin)  # same update again -> 0
    await incidents.report_incident(report(description="3 cars", severity=AlertSeverity.CRITICAL), admin)  # -> 2
    await fk_test_db.commit()

    kinds = sorted(n.event_key.split(":")[1] for n in await _notes(fk_test_db))
    assert kinds == ["CREATED", "CREATED", "UPDATED", "UPDATED", "UPDATED", "UPDATED"]
    assert len((await fk_test_db.execute(select(Alert))).scalars().all()) == 1


async def test_event_keys_are_deterministic_and_distinct() -> None:
    t1 = datetime(2026, 11, 30, 12, 0, 0, 1, tzinfo=UTC)
    alert = Alert(id=uuid.uuid4(), title="Same", description="d", severity=AlertSeverity.HIGH,
                  created_at=t1, updated_at=t1)
    created = alert_event_key(alert, AlertEventType.CREATED)
    updated = alert_event_key(alert, AlertEventType.UPDATED)
    assert created == f"{alert.id}:CREATED"
    assert updated == alert_event_key(alert, AlertEventType.UPDATED)     # same state -> same key
    alert.description = "changed"
    assert alert_event_key(alert, AlertEventType.UPDATED) != updated     # content changed
    alert.description = "d"
    alert.updated_at = t1 + timedelta(microseconds=1)
    assert alert_event_key(alert, AlertEventType.UPDATED) != updated     # A -> B -> A is a new event
    alert.severity = AlertSeverity.CRITICAL
    escalated = alert_event_key(alert, AlertEventType.ESCALATED)
    assert _kind(escalated) == "ESCALATED:CRITICAL"
    alert.updated_at = t1 + timedelta(seconds=5)                         # re-escalation later
    assert alert_event_key(alert, AlertEventType.ESCALATED) != escalated
    naive = Alert(id=alert.id, title="Same", description="d", severity=AlertSeverity.CRITICAL,
                  updated_at=(t1 + timedelta(seconds=5)).replace(tzinfo=None))
    assert alert_event_key(naive, AlertEventType.ESCALATED) == alert_event_key(alert, AlertEventType.ESCALATED)
    assert all(len(k) <= 120 for k in (created, updated, escalated))


async def test_re_escalation_after_operator_downgrade_notifies_again(fk_test_db: AsyncSession) -> None:
    from app.schemas.alert import AlertUpdate

    await _user(fk_test_db, "a@re.example.com", UserRole.ADMIN)
    seg = await _segment(fk_test_db)
    ev = _evaluator(fk_test_db)
    for level in (CL.HEAVY, CL.STANDSTILL):
        await ev.notify([await ev.evaluate(segment_id=seg, congestion_level=level, vehicle_count=1, average_speed_kmh=2.0)])
        await fk_test_db.commit()
    alert = (await fk_test_db.execute(select(Alert))).scalar_one()
    await ev.alert_service.update_alert(alert.id, AlertUpdate(severity=AlertSeverity.HIGH))  # operator lowers it
    await fk_test_db.commit()
    event = await ev.evaluate(segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    assert event.action == "ESCALATED"
    assert await ev.notify([event]) == 1
    await fk_test_db.commit()
    assert sorted(_kind(n.event_key) for n in await _notes(fk_test_db)) == [
        "CREATED", "ESCALATED:CRITICAL", "ESCALATED:CRITICAL"]


async def test_incident_content_returning_to_earlier_state_notifies(fk_test_db: AsyncSession) -> None:
    admin = await _user(fk_test_db, "a@aba.example.com", UserRole.ADMIN)
    seg = await _segment(fk_test_db)
    incidents = IncidentService(AlertService(AlertRepository(fk_test_db), SegmentRepository(fk_test_db)),
                                _notification_service(fk_test_db))

    def report(description: str) -> IncidentCreate:
        return IncidentCreate(segment_id=seg, title="Lane closure on ring road", description=description,
                              incident_type=AlertType.ROAD_CLOSURE, severity=AlertSeverity.HIGH)

    for description in ("lane 1", "lanes 1-2", "lane 1"):   # A -> B -> A
        await incidents.report_incident(report(description), admin)
        await fk_test_db.commit()
    kinds = [_kind(n.event_key).split(":")[0] for n in await _notes(fk_test_db)]
    assert sorted(kinds) == ["CREATED", "UPDATED", "UPDATED"]


async def test_database_enforces_one_notification_per_recipient_event(fk_test_db: AsyncSession) -> None:
    admin = await _user(fk_test_db, "a@db.example.com", UserRole.ADMIN)
    seg = await _segment(fk_test_db)
    alert = Alert(segment_id=seg, title="Constraint test", alert_type=AlertType.CONGESTION,
                  severity=AlertSeverity.HIGH, status=AlertStatus.ACTIVE)
    fk_test_db.add(alert)
    await fk_test_db.commit()
    admin_id, alert_id = admin.id, alert.id  # captured before the rollback below expires the instances

    # Same alert, different events: allowed.
    fk_test_db.add(Notification(recipient_user_id=admin.id, alert_id=alert.id, title="t", message="m"))
    fk_test_db.add(Notification(recipient_user_id=admin.id, alert_id=alert.id, event_key=f"{alert.id}:ESCALATED:CRITICAL",
                                title="t", message="m"))
    await fk_test_db.commit()

    # Same event for the same recipient: rejected by the database.
    fk_test_db.add(Notification(recipient_user_id=admin.id, alert_id=alert.id, title="dup", message="m"))
    with pytest.raises(IntegrityError):
        await fk_test_db.commit()
    await fk_test_db.rollback()

    # The repository's race-safe path returns None instead of failing.
    repo = NotificationRepository(fk_test_db)
    assert await repo.create_if_absent(recipient_user_id=admin_id, alert_id=alert_id,
                                       event_key=f"{alert_id}:CREATED", title="t", message="m") is None


async def test_evaluator_manages_its_own_alert_when_operator_adds_one(fk_test_db: AsyncSession) -> None:
    """Review round 2, finding 1: a newer operator CONGESTION alert on the same
    segment must not hide the system alert from recovery or escalation."""
    seg = await _segment(fk_test_db)
    operator = await _user(fk_test_db, "tc@mix.example.com", UserRole.TRAFFIC_CONTROLLER)
    ev = _evaluator(fk_test_db)
    created = await ev.evaluate(segment_id=seg, congestion_level=CL.HEAVY, vehicle_count=1, average_speed_kmh=5.0)
    await fk_test_db.commit()
    system_id = created.alert.id
    later = datetime.now(UTC) + timedelta(seconds=5)
    fk_test_db.add(Alert(segment_id=seg, created_by=operator.id, title="Operator congestion note",
                         alert_type=AlertType.CONGESTION, severity=AlertSeverity.MEDIUM,
                         status=AlertStatus.ACTIVE, created_at=later, updated_at=later))
    await fk_test_db.commit()

    escalated = await ev.evaluate(segment_id=seg, congestion_level=CL.STANDSTILL, vehicle_count=1, average_speed_kmh=1.0)
    assert escalated.action == "ESCALATED" and escalated.alert.id == system_id
    recovered = await ev.evaluate(segment_id=seg, congestion_level=CL.FREE_FLOW, vehicle_count=1, average_speed_kmh=60.0)
    assert recovered.action == "RESOLVED" and recovered.alert.id == system_id
    await fk_test_db.commit()
    by_owner = {a.created_by: a for a in (await fk_test_db.execute(select(Alert))).scalars().all()}
    assert by_owner[None].status == AlertStatus.RESOLVED
    assert by_owner[operator.id].status == AlertStatus.ACTIVE          # operator alert untouched
    assert by_owner[operator.id].severity == AlertSeverity.MEDIUM
