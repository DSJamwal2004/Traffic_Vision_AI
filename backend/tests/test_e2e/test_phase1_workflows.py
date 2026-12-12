"""
tests/test_e2e/test_phase1_workflows.py

Phase 1D integration review: end-to-end workflows across HTTP routes,
services and the database. Workflows 1, 10 and 11 are also covered in depth
by tests/test_users/test_admin_user_management.py,
tests/test_auth/test_rate_limiting.py and
tests/test_ingestion/test_ingestion_ownership.py (two real OS processes).
"""
import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.segment import CongestionLevel as CL
from app.models.user import User
from app.schemas.traffic_ingestion import TrafficReadingInput
from app.services.ingestion_service import TrafficIngestionService
from app.services.traffic_provider import TrafficProvider
from tests.conftest import login_user, make_auth_headers

SEGMENT = {
    "name": "Workflow Segment", "start_point": "Alpha", "end_point": "Bravo",
    "start_latitude": 18.52, "start_longitude": 73.85, "end_latitude": 18.53, "end_longitude": 73.86,
    "length_km": 1.2, "speed_limit_kmh": 60, "status": "ACTIVE",
}


class _Provider(TrafficProvider):
    def __init__(self, segment_id: uuid.UUID, level: CL) -> None:
        self.segment_id, self.level = segment_id, level

    async def get_current_readings(self):
        return [TrafficReadingInput(segment_id=self.segment_id, vehicle_count=180,
                                    average_speed_kmh=4.0, congestion_level=self.level)]


async def _segment(client: AsyncClient, admin_headers: dict) -> str:
    resp = await client.post("/api/v1/segments", json=SEGMENT, headers=admin_headers)
    assert resp.status_code == 201
    return resp.json()["id"]


def _recent(minutes: int) -> str:
    return (datetime.now(UTC) - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


# 2. Public registration → login → permitted dashboard access only
async def test_public_registration_login_and_permitted_access(client: AsyncClient) -> None:
    reg = await client.post("/api/v1/auth/register",
                            json={"full_name": "Pat Public", "email": "pat@example.com", "password": "PublicPass1"})
    assert reg.status_code == 201 and reg.json()["role"] == "PUBLIC_USER"
    headers = make_auth_headers(await login_user(client, "pat@example.com", "PublicPass1"))

    assert (await client.get("/api/v1/users/me", headers=headers)).status_code == 200
    alerts = await client.get("/api/v1/alerts?status=ACTIVE", headers=headers)
    assert alerts.status_code == 200 and "X-Total-Count" in alerts.headers
    # Operator-only endpoints stay forbidden (the frontend no longer calls them for this role).
    assert (await client.get(f"/api/v1/insights/segment/{uuid.uuid4()}", headers=headers)).status_code == 403
    assert (await client.get("/api/v1/users", headers=headers)).status_code == 403


# 3 + 5 + 7. Simulation → ingestion → reading → alert → escalation → notifications → active-alert views
async def test_simulation_to_alert_to_notification_to_active_views(
    client: AsyncClient, test_db: AsyncSession, admin_user: User, traffic_controller_user: User
) -> None:
    admin = make_auth_headers(await login_user(client, "admin@example.com", "AdminPass1"))
    tc = make_auth_headers(await login_user(client, "controller@example.com", "ControllerPass1"))
    seg = uuid.UUID(await _segment(client, admin))

    service = TrafficIngestionService(test_db)
    await service.ingest_traffic_tick(_Provider(seg, CL.HEAVY))       # creates HIGH
    await service.ingest_traffic_tick(_Provider(seg, CL.STANDSTILL))  # escalates to CRITICAL

    active = await client.get(f"/api/v1/alerts?segment_id={seg}&status=ACTIVE", headers=tc)
    assert active.headers["X-Total-Count"] == "1"
    alert = active.json()[0]
    assert (alert["severity"], alert["alert_type"], alert["created_by"]) == ("CRITICAL", "CONGESTION", None)

    for headers in (admin, tc):
        notes = (await client.get("/api/v1/notifications/me", headers=headers)).json()
        mine = [n for n in notes if n["alert_id"] == alert["id"]]
        assert len(mine) == 2  # created + escalated, once each per recipient
        assert any(n["title"].startswith("Alert escalated to CRITICAL") for n in mine)

    # Replaying the same state does not notify again.
    await service.ingest_traffic_tick(_Provider(seg, CL.STANDSTILL))
    notes = (await client.get("/api/v1/notifications/me", headers=tc)).json()
    assert len([n for n in notes if n["alert_id"] == alert["id"]]) == 2

    # Recovery auto-resolves; the active view empties while history keeps the alert.
    await service.ingest_traffic_tick(_Provider(seg, CL.FREE_FLOW))
    assert (await client.get(f"/api/v1/alerts?segment_id={seg}&status=ACTIVE", headers=tc)).headers["X-Total-Count"] == "0"
    assert (await client.get(f"/api/v1/alerts?segment_id={seg}", headers=tc)).headers["X-Total-Count"] == "1"


# 4. Manual reading → same alert rules as simulation
async def test_manual_readings_follow_the_same_rules(
    client: AsyncClient, admin_user: User, traffic_controller_user: User
) -> None:
    admin = make_auth_headers(await login_user(client, "admin@example.com", "AdminPass1"))
    tc = make_auth_headers(await login_user(client, "controller@example.com", "ControllerPass1"))
    seg = await _segment(client, admin)

    def reading(level: str, minutes_ago: int) -> dict:
        return {"segment_id": seg, "vehicle_count": 180, "average_speed_kmh": 5,
                "congestion_level": level, "recorded_at": _recent(minutes_ago)}

    assert (await client.post("/api/v1/readings", json=reading("HEAVY", 10), headers=tc)).status_code == 201
    assert (await client.post("/api/v1/readings", json=reading("STANDSTILL", 5), headers=tc)).status_code == 201
    active = (await client.get(f"/api/v1/alerts?segment_id={seg}&status=ACTIVE", headers=tc)).json()
    assert [(a["severity"], a["alert_type"]) for a in active] == [("CRITICAL", "CONGESTION")]

    # A back-filled older reading does not resolve the live alert ...
    await client.post("/api/v1/readings", json=reading("FREE_FLOW", 30), headers=tc)
    assert len((await client.get(f"/api/v1/alerts?segment_id={seg}&status=ACTIVE", headers=tc)).json()) == 1
    # ... but a newer recovery reading does (manual path now auto-resolves too).
    await client.post("/api/v1/readings", json=reading("LIGHT", 1), headers=tc)
    assert (await client.get(f"/api/v1/alerts?segment_id={seg}&status=ACTIVE", headers=tc)).json() == []


# 6. Incident update → notification delivery (once per distinct change)
async def test_incident_updates_notify_recipients(
    client: AsyncClient, admin_user: User, traffic_controller_user: User
) -> None:
    admin = make_auth_headers(await login_user(client, "admin@example.com", "AdminPass1"))
    tc = make_auth_headers(await login_user(client, "controller@example.com", "ControllerPass1"))
    seg = await _segment(client, admin)
    report = {"segment_id": seg, "title": "Collision near exit 4", "description": "2 cars",
              "incident_type": "ACCIDENT", "severity": "HIGH"}

    for body in (report, {**report, "description": "3 cars"}, {**report, "description": "3 cars"}):
        assert (await client.post("/api/v1/incidents", json=body, headers=tc)).status_code == 201

    notes = (await client.get("/api/v1/notifications/me", headers=admin)).json()
    titles = sorted(n["title"].split(":")[0] for n in notes)
    assert len(notes) == 2, titles  # created + one update; the identical re-report is a no-op


# 8 + 9. Profile update → password change → old token rejected → new login
async def test_profile_and_password_change_lifecycle(client: AsyncClient, public_user: User) -> None:
    old = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    renamed = await client.put("/api/v1/users/me", headers=old, json={"full_name": "Taylor Renamed"})
    assert renamed.status_code == 200 and renamed.json()["full_name"] == "Taylor Renamed"
    assert (await client.get("/api/v1/users/me", headers=old)).status_code == 200  # name change keeps the session

    changed = await client.put("/api/v1/users/me", headers=old,
                               json={"password": "Brand1New", "current_password": "TestPass1"})
    assert changed.status_code == 200
    assert (await client.get("/api/v1/users/me", headers=old)).status_code == 401
    assert (await client.post("/api/v1/auth/login",
                              json={"email": "testuser@example.com", "password": "TestPass1"})).status_code == 401
    new = make_auth_headers(await login_user(client, "testuser@example.com", "Brand1New"))
    me = await client.get("/api/v1/users/me", headers=new)
    assert me.status_code == 200 and me.json()["full_name"] == "Taylor Renamed"
