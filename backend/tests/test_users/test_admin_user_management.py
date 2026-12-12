"""
tests/test_users/test_admin_user_management.py

AUDIT-002: ADMIN-only user management and registration privilege-escalation tests.
"""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.user import User, UserRole
from tests.conftest import login_user, make_auth_headers

USERS = "/api/v1/users"


async def _admin_headers(client: AsyncClient) -> dict[str, str]:
    return make_auth_headers(await login_user(client, "admin@example.com", "AdminPass1"))


async def _make_user(
    db: AsyncSession,
    email: str,
    role: UserRole = UserRole.PUBLIC_USER,
    is_active: bool = True,
) -> User:
    user = User(
        full_name="Managed User",
        email=email,
        hashed_password=hash_password("ManagedPass1"),
        role=role,
        is_active=is_active,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


# ── Public registration cannot escalate privileges ────────────────────────────

async def test_registration_always_assigns_public_user(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "New Person", "email": "new@example.com", "password": "NewPass123"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "PUBLIC_USER"


@pytest.mark.parametrize("injected", [{"role": "ADMIN"}, {"role": "TRAFFIC_CONTROLLER"}, {"is_active": False, "role": "ADMIN"}])
async def test_registration_ignores_client_supplied_role(
    client: AsyncClient, test_db: AsyncSession, injected: dict
) -> None:
    payload = {"full_name": "Sneaky Person", "email": "sneaky@example.com", "password": "Sneaky123", **injected}
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    assert response.json()["role"] == "PUBLIC_USER"
    stored = (await test_db.execute(select(User).where(User.email == "sneaky@example.com"))).scalar_one()
    assert stored.role == UserRole.PUBLIC_USER


async def test_self_profile_update_cannot_change_role(client: AsyncClient, public_user) -> None:
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    response = await client.put("/api/v1/users/me", json={"role": "ADMIN"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["role"] == "PUBLIC_USER"


# ── RBAC on the admin endpoints ───────────────────────────────────────────────

@pytest.mark.parametrize(
    "method,path_suffix,body",
    [
        ("GET", "", None),
        ("GET", "/{id}", None),
        ("PATCH", "/{id}/role", {"role": "ADMIN"}),
        ("PATCH", "/{id}/status", {"is_active": False}),
    ],
)
@pytest.mark.parametrize(
    "fixture_email,fixture_password",
    [("testuser@example.com", "TestPass1"), ("controller@example.com", "ControllerPass1")],
)
async def test_non_admins_are_rejected(
    client: AsyncClient,
    public_user,
    traffic_controller_user,
    method: str,
    path_suffix: str,
    body: dict | None,
    fixture_email: str,
    fixture_password: str,
) -> None:
    headers = make_auth_headers(await login_user(client, fixture_email, fixture_password))
    path = USERS + path_suffix.format(id=public_user.id)
    response = await client.request(method, path, json=body, headers=headers)
    assert response.status_code == 403
    assert response.json()["error_code"] == "FORBIDDEN"


async def test_unauthenticated_and_invalid_token_rejected(client: AsyncClient) -> None:
    assert (await client.get(USERS)).status_code == 403  # missing bearer (project convention)
    assert (await client.get(USERS, headers=make_auth_headers("bad.token.x"))).status_code == 401


async def test_controller_cannot_promote_self(client: AsyncClient, traffic_controller_user) -> None:
    headers = make_auth_headers(await login_user(client, "controller@example.com", "ControllerPass1"))
    response = await client.patch(
        f"{USERS}/{traffic_controller_user.id}/role", json={"role": "ADMIN"}, headers=headers
    )
    assert response.status_code == 403


# ── ADMIN operations ──────────────────────────────────────────────────────────

async def test_admin_lists_users_without_sensitive_fields(
    client: AsyncClient, admin_user, public_user, traffic_controller_user
) -> None:
    response = await client.get(USERS, headers=await _admin_headers(client))
    assert response.status_code == 200
    users = response.json()
    assert {u["email"] for u in users} >= {"admin@example.com", "testuser@example.com", "controller@example.com"}
    for u in users:
        assert "hashed_password" not in u
        assert "password" not in u


async def test_admin_list_filters_and_pagination(
    client: AsyncClient, test_db: AsyncSession, admin_user
) -> None:
    for i in range(5):
        await _make_user(test_db, f"pub{i}@example.com")
    await _make_user(test_db, "off@example.com", is_active=False)
    headers = await _admin_headers(client)

    page = await client.get(f"{USERS}?skip=1&limit=2", headers=headers)
    assert page.status_code == 200 and len(page.json()) == 2

    admins = await client.get(f"{USERS}?role=ADMIN", headers=headers)
    assert [u["email"] for u in admins.json()] == ["admin@example.com"]

    inactive = await client.get(f"{USERS}?is_active=false", headers=headers)
    assert [u["email"] for u in inactive.json()] == ["off@example.com"]


@pytest.mark.parametrize("query", ["limit=0", "limit=201", "skip=-1", "role=SUPERUSER"])
async def test_admin_list_rejects_invalid_parameters(client: AsyncClient, admin_user, query: str) -> None:
    response = await client.get(f"{USERS}?{query}", headers=await _admin_headers(client))
    assert response.status_code == 422


async def test_admin_gets_single_user_and_404_for_unknown(client: AsyncClient, admin_user, public_user) -> None:
    headers = await _admin_headers(client)
    ok = await client.get(f"{USERS}/{public_user.id}", headers=headers)
    assert ok.status_code == 200 and ok.json()["email"] == "testuser@example.com"
    missing = await client.get(f"{USERS}/{uuid.uuid4()}", headers=headers)
    assert missing.status_code == 404
    bad = await client.get(f"{USERS}/not-a-uuid", headers=headers)
    assert bad.status_code == 422


async def test_users_me_still_resolves_to_profile(client: AsyncClient, admin_user) -> None:
    response = await client.get(f"{USERS}/me", headers=await _admin_headers(client))
    assert response.status_code == 200
    assert response.json()["email"] == "admin@example.com"


async def test_admin_changes_role_and_it_takes_effect(
    client: AsyncClient, admin_user, public_user
) -> None:
    headers = await _admin_headers(client)
    response = await client.patch(
        f"{USERS}/{public_user.id}/role", json={"role": "TRAFFIC_CONTROLLER"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["role"] == "TRAFFIC_CONTROLLER"

    # The promoted user can now use a TRAFFIC_CONTROLLER-only endpoint.
    user_headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    insight = await client.get(f"/api/v1/insights/segment/{uuid.uuid4()}", headers=user_headers)
    assert insight.status_code != 403


@pytest.mark.parametrize("body", [{"role": "SUPERUSER"}, {"role": None}, {}, {"role": "ADMIN", "extra": 1}])
async def test_role_update_validation(client: AsyncClient, admin_user, public_user, body: dict) -> None:
    response = await client.patch(
        f"{USERS}/{public_user.id}/role", json=body, headers=await _admin_headers(client)
    )
    assert response.status_code == 422


async def test_role_update_unknown_user(client: AsyncClient, admin_user) -> None:
    response = await client.patch(
        f"{USERS}/{uuid.uuid4()}/role", json={"role": "ADMIN"}, headers=await _admin_headers(client)
    )
    assert response.status_code == 404


async def test_deactivate_and_reactivate_account(client: AsyncClient, admin_user, public_user) -> None:
    user_id = public_user.id  # captured before error responses roll back (and expire) the shared session
    headers = await _admin_headers(client)
    user_token = await login_user(client, "testuser@example.com", "TestPass1")

    off = await client.patch(f"{USERS}/{user_id}/status", json={"is_active": False}, headers=headers)
    assert off.status_code == 200 and off.json()["is_active"] is False

    # Existing token is rejected immediately; new logins are refused.
    me = await client.get(f"{USERS}/me", headers=make_auth_headers(user_token))
    assert me.status_code == 403 and me.json()["error_code"] == "ACCOUNT_INACTIVE"
    login = await client.post("/api/v1/auth/login", json={"email": "testuser@example.com", "password": "TestPass1"})
    assert login.status_code == 403

    on = await client.patch(f"{USERS}/{user_id}/status", json={"is_active": True}, headers=headers)
    assert on.status_code == 200 and on.json()["is_active"] is True
    # AUDIT-016: deactivation revoked the old token; reactivation does not revive it.
    stale = await client.get(f"{USERS}/me", headers=make_auth_headers(user_token))
    assert stale.status_code == 401
    fresh = await login_user(client, "testuser@example.com", "TestPass1")
    assert (await client.get(f"{USERS}/me", headers=make_auth_headers(fresh))).status_code == 200


async def test_status_update_validation(client: AsyncClient, admin_user, public_user) -> None:
    response = await client.patch(
        f"{USERS}/{public_user.id}/status", json={"is_active": "maybe"}, headers=await _admin_headers(client)
    )
    assert response.status_code == 422


# ── Last active administrator protection ─────────────────────────────────────

async def test_cannot_demote_last_active_admin(client: AsyncClient, admin_user) -> None:
    response = await client.patch(
        f"{USERS}/{admin_user.id}/role", json={"role": "PUBLIC_USER"}, headers=await _admin_headers(client)
    )
    assert response.status_code == 409
    assert response.json()["error_code"] == "LAST_ACTIVE_ADMIN"


async def test_cannot_deactivate_last_active_admin(client: AsyncClient, admin_user) -> None:
    response = await client.patch(
        f"{USERS}/{admin_user.id}/status", json={"is_active": False}, headers=await _admin_headers(client)
    )
    assert response.status_code == 409
    assert response.json()["error_code"] == "LAST_ACTIVE_ADMIN"


async def test_inactive_admin_does_not_count_as_remaining_admin(
    client: AsyncClient, test_db: AsyncSession, admin_user
) -> None:
    await _make_user(test_db, "dormant-admin@example.com", role=UserRole.ADMIN, is_active=False)
    response = await client.patch(
        f"{USERS}/{admin_user.id}/status", json={"is_active": False}, headers=await _admin_headers(client)
    )
    assert response.status_code == 409


async def test_admin_can_be_demoted_when_another_active_admin_exists(
    client: AsyncClient, test_db: AsyncSession, admin_user
) -> None:
    second = await _make_user(test_db, "second-admin@example.com", role=UserRole.ADMIN)
    headers = await _admin_headers(client)

    demote = await client.patch(f"{USERS}/{second.id}/role", json={"role": "TRAFFIC_CONTROLLER"}, headers=headers)
    assert demote.status_code == 200 and demote.json()["role"] == "TRAFFIC_CONTROLLER"

    # Now admin_user is the last one again.
    again = await client.patch(f"{USERS}/{admin_user.id}/role", json={"role": "PUBLIC_USER"}, headers=headers)
    assert again.status_code == 409


async def test_noop_role_change_on_last_admin_is_allowed(client: AsyncClient, admin_user) -> None:
    response = await client.patch(
        f"{USERS}/{admin_user.id}/role", json={"role": "ADMIN"}, headers=await _admin_headers(client)
    )
    assert response.status_code == 200
