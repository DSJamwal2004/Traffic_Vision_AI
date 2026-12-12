"""
tests/test_alerts/test_alert_pagination.py

AUDIT-018: alert filtering and pagination happen on the server, with an
accurate total, stable page order, and network-wide counts that are not
truncated by the default page size.
"""
import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.segment import TrafficSegment
from app.models.user import User
from app.repositories.alert_repository import AlertRepository
from tests.conftest import login_user, make_auth_headers

NON_CONGESTION = [AlertType.ACCIDENT, AlertType.WEATHER, AlertType.ROADWORKS, AlertType.EMERGENCY,
                  AlertType.ROAD_CLOSURE]


async def _segment(db: AsyncSession) -> uuid.UUID:
    seg = TrafficSegment(name=f"Pag {uuid.uuid4().hex[:6]}", start_point="a", end_point="b", start_latitude=18.5,
                         start_longitude=73.7, end_latitude=18.6, end_longitude=73.8,
                         length_km=1.0, speed_limit_kmh=60)
    db.add(seg)
    await db.commit()
    return seg.id


async def _seed(db: AsyncSession, seg: uuid.UUID, *, active: int, resolved: int, same_time: bool = False) -> None:
    base = datetime.now(UTC) - timedelta(hours=1)
    for i in range(active + resolved):
        stamp = base if same_time else base + timedelta(seconds=i)
        db.add(Alert(segment_id=seg, title=f"Alert {i:03d}", alert_type=NON_CONGESTION[i % len(NON_CONGESTION)],
                     severity=AlertSeverity.HIGH,
                     status=AlertStatus.ACTIVE if i < active else AlertStatus.RESOLVED,
                     created_at=stamp, updated_at=stamp))
    await db.commit()


async def test_status_filter_and_total_are_server_side(
    client: AsyncClient, test_db: AsyncSession, public_user: User
) -> None:
    seg = await _segment(test_db)
    await _seed(test_db, seg, active=7, resolved=5)
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))

    resp = await client.get(f"/api/v1/alerts?segment_id={seg}&status=ACTIVE&limit=3", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 3 and all(a["status"] == "ACTIVE" for a in body)
    assert resp.headers["X-Total-Count"] == "7"

    resp = await client.get(f"/api/v1/alerts?segment_id={seg}&status=RESOLVED", headers=headers)
    assert resp.headers["X-Total-Count"] == "5" and len(resp.json()) == 5

    resp = await client.get(f"/api/v1/alerts?segment_id={seg}&alert_type=ACCIDENT", headers=headers)
    assert int(resp.headers["X-Total-Count"]) == len(resp.json()) == 3  # indexes 0, 5, 10


async def test_pages_are_disjoint_and_complete_even_with_equal_timestamps(
    client: AsyncClient, test_db: AsyncSession, public_user: User
) -> None:
    seg = await _segment(test_db)
    await _seed(test_db, seg, active=10, resolved=0, same_time=True)
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))

    seen: list[str] = []
    for skip in (0, 4, 8):
        resp = await client.get(f"/api/v1/alerts?segment_id={seg}&skip={skip}&limit=4", headers=headers)
        assert resp.headers["X-Total-Count"] == "10"
        seen += [a["id"] for a in resp.json()]
    assert len(seen) == 10 and len(set(seen)) == 10


async def test_total_header_is_exposed_to_browsers(client: AsyncClient, public_user: User) -> None:
    from app.core.config import settings

    origins = settings.cors_origins_list
    assert origins, "test configuration should allow at least one CORS origin"
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    headers["Origin"] = origins[0]
    resp = await client.get("/api/v1/alerts", headers=headers)
    assert resp.headers["access-control-allow-origin"] == origins[0]
    assert "X-Total-Count" in resp.headers["access-control-expose-headers"]


async def test_active_severity_scan_is_not_truncated_by_page_size(test_db: AsyncSession) -> None:
    seg_old, seg_new = await _segment(test_db), await _segment(test_db)
    base = datetime.now(UTC) - timedelta(days=1)
    # Oldest alert is the only CRITICAL; 120 newer HIGH alerts push it past get_all's default limit of 100.
    test_db.add(Alert(segment_id=seg_old, title="Old critical", alert_type=AlertType.ACCIDENT,
                      severity=AlertSeverity.CRITICAL, status=AlertStatus.ACTIVE, created_at=base, updated_at=base))
    for i in range(120):
        stamp = base + timedelta(minutes=i + 1)
        test_db.add(Alert(segment_id=seg_new, title=f"High {i}", alert_type=NON_CONGESTION[i % 5],
                          severity=AlertSeverity.HIGH, status=AlertStatus.ACTIVE, created_at=stamp, updated_at=stamp))
    test_db.add(Alert(segment_id=seg_new, title="Resolved critical", alert_type=AlertType.WEATHER,
                      severity=AlertSeverity.CRITICAL, status=AlertStatus.RESOLVED))
    await test_db.commit()

    repo = AlertRepository(test_db)
    assert all(a.segment_id != seg_old for a in await repo.get_all(status=AlertStatus.ACTIVE))  # the old bug
    rows = await repo.get_active_segment_severities([AlertSeverity.CRITICAL, AlertSeverity.HIGH])
    assert (seg_old, AlertSeverity.CRITICAL) in rows
    assert len(rows) == 121
    assert (seg_new, AlertSeverity.CRITICAL) not in rows
