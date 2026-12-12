"""
tests/test_e2e/test_phase2_hardening.py

Regression tests for the Phase 2 hardening of remaining audit findings:
AUDIT-022 (request bounds), AUDIT-023 (camera delete), AUDIT-024 (route
integrity), AUDIT-025 (integrity conflicts) and AUDIT-029 (X-Request-ID).
"""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.middleware import sanitize_request_id
from app.models.user import User
from tests.conftest import login_user, make_auth_headers


async def _admin(client: AsyncClient) -> dict:
    return make_auth_headers(await login_user(client, "admin@example.com", "AdminPass1"))


async def _segment(client: AsyncClient, headers: dict, start: tuple, end: tuple, length: float, **extra) -> str:
    body = {"name": f"Seg {uuid.uuid4().hex[:6]}", "start_point": "Alpha", "end_point": "Bravo",
            "start_latitude": start[0], "start_longitude": start[1], "end_latitude": end[0], "end_longitude": end[1],
            "length_km": length, "speed_limit_kmh": 60, **extra}
    resp = await client.post("/api/v1/segments", json=body, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _route(client: AsyncClient, headers: dict) -> str:
    resp = await client.post("/api/v1/routes", json={"name": "Integrity route", "origin_name": "Alpha",
                                                      "destination_name": "Charlie", "total_distance_km": 99.0},
                             headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


# ── AUDIT-024: route integrity ────────────────────────────────────────────────

async def test_segment_cannot_appear_twice_in_a_route(client: AsyncClient, admin_user: User) -> None:
    h = await _admin(client)
    seg = await _segment(client, h, (18.50, 73.80), (18.51, 73.81), 1.5)
    route = await _route(client, h)
    assert (await client.post(f"/api/v1/routes/{route}/segments", json={"segment_id": seg, "sequence_order": 1},
                              headers=h)).status_code == 201
    dup = await client.post(f"/api/v1/routes/{route}/segments", json={"segment_id": seg, "sequence_order": 2},
                            headers=h)
    assert dup.status_code == 409


async def test_route_distance_follows_its_segments(client: AsyncClient, admin_user: User) -> None:
    h = await _admin(client)
    a = await _segment(client, h, (18.50, 73.80), (18.51, 73.81), 1.5)
    b = await _segment(client, h, (18.51, 73.81), (18.52, 73.82), 2.25)
    route = await _route(client, h)
    for order, seg in ((1, a), (2, b)):
        await client.post(f"/api/v1/routes/{route}/segments", json={"segment_id": seg, "sequence_order": order},
                          headers=h)
    assert (await client.get(f"/api/v1/routes/{route}", headers=h)).json()["total_distance_km"] == pytest.approx(3.75)
    await client.delete(f"/api/v1/routes/{route}/segments/{a}", headers=h)
    assert (await client.get(f"/api/v1/routes/{route}", headers=h)).json()["total_distance_km"] == pytest.approx(2.25)


async def test_contiguity_is_enforced_when_configured(
    client: AsyncClient, admin_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "route_contiguity_max_gap_km", 0.1)
    h = await _admin(client)
    a = await _segment(client, h, (18.50, 73.80), (18.51, 73.81), 1.5)
    joined = await _segment(client, h, (18.51, 73.81), (18.52, 73.82), 1.5)
    far = await _segment(client, h, (18.70, 73.95), (18.71, 73.96), 1.5)
    route = await _route(client, h)
    add = lambda seg, order: client.post(f"/api/v1/routes/{route}/segments",  # noqa: E731
                                         json={"segment_id": seg, "sequence_order": order}, headers=h)
    assert (await add(a, 1)).status_code == 201
    resp = await add(far, 2)
    assert resp.status_code == 422 and resp.json()["error_code"] == "ROUTE_NOT_CONTIGUOUS"
    assert (await add(joined, 2)).status_code == 201


# ── AUDIT-023: camera delete ──────────────────────────────────────────────────

async def test_camera_linked_to_a_segment_cannot_be_deleted(client: AsyncClient, admin_user: User) -> None:
    h = await _admin(client)
    cam = await client.post("/api/v1/cameras", json={"name": "Cam 1", "location_name": "Junction",
                                                     "latitude": 18.5, "longitude": 73.8}, headers=h)
    assert cam.status_code == 201, cam.text
    cam_id = cam.json()["id"]
    await _segment(client, h, (18.50, 73.80), (18.51, 73.81), 1.0, camera_id=cam_id)
    # The old raw-SQL check compared a dashed UUID string and missed the link on SQLite.
    assert (await client.delete(f"/api/v1/cameras/{cam_id}", headers=h)).status_code == 409


async def test_camera_delete_check_does_not_swallow_database_errors(
    test_db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.models.camera import TrafficCamera
    from app.repositories.camera_repository import CameraRepository
    from app.services.camera_service import CameraService

    cam = TrafficCamera(name="Cam 2", location_name="X", latitude=18.5, longitude=73.8)
    test_db.add(cam)
    await test_db.commit()
    service = CameraService(CameraRepository(test_db))
    original = test_db.execute

    async def failing_execute(stmt, *a, **kw):  # noqa: ANN001
        if "count" in str(stmt).lower():
            raise ConnectionError("database went away")
        return await original(stmt, *a, **kw)

    monkeypatch.setattr(test_db, "execute", failing_execute)
    with pytest.raises(ConnectionError):
        await service.delete_camera(cam.id)
    monkeypatch.undo()
    await test_db.refresh(cam)
    assert cam.deleted_at is None  # not deleted after a failed safety check


# ── AUDIT-022: request bounds ─────────────────────────────────────────────────

async def test_route_compare_is_bounded(client: AsyncClient, public_user: User) -> None:
    h = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    ids = "&".join(f"route_ids={uuid.uuid4()}" for _ in range(11))
    assert (await client.get(f"/api/v1/routes/compare?{ids}", headers=h)).status_code == 422


async def test_notification_page_size_is_bounded(client: AsyncClient, public_user: User) -> None:
    h = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    assert (await client.get("/api/v1/notifications/me?limit=100000", headers=h)).status_code == 422
    assert (await client.get("/api/v1/notifications/me?limit=200", headers=h)).status_code == 200


# ── AUDIT-025: integrity conflicts are 409, not 500 ───────────────────────────

async def test_integrity_errors_map_to_conflict(client: AsyncClient) -> None:
    from sqlalchemy.exc import IntegrityError

    from app.main import app

    @app.get("/__test_integrity")
    async def _boom() -> None:
        raise IntegrityError("INSERT ...", {}, Exception("duplicate key value violates unique constraint"))

    try:
        resp = await client.get("/__test_integrity")
        assert resp.status_code == 409 and resp.json()["error_code"] == "CONFLICT"
        assert "duplicate key" not in resp.text and "INSERT" not in resp.text
    finally:
        app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != "/__test_integrity"]


# ── AUDIT-029: X-Request-ID ───────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("value", "kept"),
    [
        ("3f2b8c1e-9a4d-4c2e-8f1a-2b3c4d5e6f70", True),
        ("trace.abc-123_XYZ", True),
        ("short", False),                       # too short
        ("x" * 65, False),                      # too long
        ("evil\nINJECTED log line", False),     # control characters
        ("<script>alert(1)</script>", False),
        (None, False),
    ],
)
def test_request_id_sanitisation(value, kept: bool) -> None:
    result = sanitize_request_id(value)
    assert (result == value) is kept
    if not kept:
        uuid.UUID(result)


async def test_unsafe_request_id_is_replaced_in_responses(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/health", headers={"X-Request-ID": "a" * 200})
    assert resp.headers["X-Request-ID"] != "a" * 200
    uuid.UUID(resp.headers["X-Request-ID"])


# ── AUDIT-025: duplicate manual readings (non-destructive) ────────────────────

async def test_exact_duplicate_reading_is_rejected(client: AsyncClient, admin_user: User) -> None:
    from datetime import UTC, datetime, timedelta

    h = await _admin(client)
    seg = await _segment(client, h, (18.50, 73.80), (18.51, 73.81), 1.0)
    at = (datetime.now(UTC) - timedelta(minutes=3)).replace(microsecond=0)
    body = {"segment_id": seg, "vehicle_count": 50, "average_speed_kmh": 40.0,
            "congestion_level": "MODERATE", "recorded_at": at.isoformat()}
    assert (await client.post("/api/v1/readings", json=body, headers=h)).status_code == 201
    dup = await client.post("/api/v1/readings", json=body, headers=h)                 # client retry
    assert dup.status_code == 409 and dup.json()["error_code"] == "DUPLICATE_READING"
    same_instant_other_zone = {**body, "recorded_at": at.astimezone(__import__("datetime").timezone(timedelta(hours=5, minutes=30))).isoformat()}
    assert (await client.post("/api/v1/readings", json=same_instant_other_zone, headers=h)).status_code == 409
    later = {**body, "recorded_at": (at + timedelta(seconds=1)).isoformat()}
    assert (await client.post("/api/v1/readings", json=later, headers=h)).status_code == 201


async def test_database_key_catches_a_concurrent_duplicate(
    client: AsyncClient, admin_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If two identical requests both pass the application check, the unique index answers 409, not 500."""
    from datetime import UTC, datetime, timedelta

    from app.repositories.reading_repository import ReadingRepository

    h = await _admin(client)
    seg = await _segment(client, h, (18.52, 73.82), (18.53, 73.83), 1.0)
    at = (datetime.now(UTC) - timedelta(minutes=2)).replace(microsecond=0).isoformat()
    body = {"segment_id": seg, "vehicle_count": 5, "average_speed_kmh": 30.0, "congestion_level": "MODERATE", "recorded_at": at}
    assert (await client.post("/api/v1/readings", json=body, headers=h)).status_code == 201

    async def race_lost(self, segment_id, recorded_at):  # noqa: ANN001
        return False  # the other request had not committed yet when this one checked

    monkeypatch.setattr(ReadingRepository, "exists_at", race_lost)
    resp = await client.post("/api/v1/readings", json=body, headers=h)
    assert resp.status_code == 409
