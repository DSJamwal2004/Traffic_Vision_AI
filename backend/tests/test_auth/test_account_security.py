"""
tests/test_auth/test_account_security.py

AUDIT-016: password change verification, token-version revocation,
login timing equalisation for unknown emails and bcrypt's 72-byte limit.
"""
import uuid
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import app.core.security as security
from app.core.security import BCRYPT_MAX_PASSWORD_BYTES, create_access_token
from app.models.user import User
from tests.conftest import login_user, make_auth_headers

ME = "/api/v1/users/me"
LOGIN = "/api/v1/auth/login"
REGISTER = "/api/v1/auth/register"


async def _token_version(db: AsyncSession, email: str) -> int:
    db.expire_all()
    return (await db.execute(select(User.token_version).where(User.email == email))).scalar_one()


# ── Password change ───────────────────────────────────────────────────────────

async def test_password_change_requires_current_password(client: AsyncClient, public_user: User) -> None:
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    resp = await client.put(ME, headers=headers, json={"password": "NewValidPass1"})
    assert resp.status_code == 422
    assert "current_password" in resp.text


async def test_wrong_current_password_is_rejected_without_logging_out(
    client: AsyncClient, public_user: User, test_db: AsyncSession
) -> None:
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    resp = await client.put(ME, headers=headers, json={"password": "NewValidPass1", "current_password": "Wrong1234"})
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "INVALID_CURRENT_PASSWORD"
    assert "Wrong1234" not in resp.text and "NewValidPass1" not in resp.text
    # Nothing changed: same session still valid, old password still works, version unchanged.
    assert (await client.get(ME, headers=headers)).status_code == 200
    assert (await client.post(LOGIN, json={"email": "testuser@example.com", "password": "TestPass1"})).status_code == 200
    assert await _token_version(test_db, "testuser@example.com") == 0


async def test_password_change_revokes_existing_tokens(
    client: AsyncClient, public_user: User, test_db: AsyncSession
) -> None:
    first = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    second = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))  # another device

    resp = await client.put(ME, headers=first, json={"password": "NewValidPass1", "current_password": "TestPass1"})
    assert resp.status_code == 200
    assert "token_version" not in resp.json() and "hashed_password" not in resp.json()
    assert await _token_version(test_db, "testuser@example.com") == 1

    for stale in (first, second):
        rejected = await client.get(ME, headers=stale)
        assert rejected.status_code == 401
        assert rejected.json()["error_code"] == "UNAUTHORIZED"

    fresh = make_auth_headers(await login_user(client, "testuser@example.com", "NewValidPass1"))
    assert (await client.get(ME, headers=fresh)).status_code == 200


async def test_name_only_update_does_not_need_or_revoke(
    client: AsyncClient, public_user: User, test_db: AsyncSession
) -> None:
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    resp = await client.put(ME, headers=headers, json={"full_name": "Renamed User"})
    assert resp.status_code == 200 and resp.json()["full_name"] == "Renamed User"
    assert (await client.get(ME, headers=headers)).status_code == 200
    assert await _token_version(test_db, "testuser@example.com") == 0


# ── Token version claim ───────────────────────────────────────────────────────

async def test_login_token_carries_token_version(client: AsyncClient, public_user: User) -> None:
    token = await login_user(client, "testuser@example.com", "TestPass1")
    assert security.decode_access_token(token)["tv"] == 0


async def test_legacy_token_without_tv_claim_valid_only_at_version_zero(
    client: AsyncClient, public_user: User, test_db: AsyncSession
) -> None:
    legacy = make_auth_headers(create_access_token(subject=str(public_user.id), additional_claims={"role": "PUBLIC_USER"}))
    assert (await client.get(ME, headers=legacy)).status_code == 200

    public_user.token_version = 3
    await test_db.commit()
    assert (await client.get(ME, headers=legacy)).status_code == 401


@pytest.mark.parametrize("bad_tv", ["0", None, 0.0, True, -1])
async def test_malformed_token_version_claim_is_rejected(
    client: AsyncClient, public_user: User, bad_tv
) -> None:
    token = create_access_token(subject=str(public_user.id), additional_claims={"tv": bad_tv})
    assert (await client.get(ME, headers=make_auth_headers(token))).status_code == 401


async def test_role_change_takes_effect_without_new_token(
    client: AsyncClient, admin_user: User, traffic_controller_user: User
) -> None:
    admin = make_auth_headers(await login_user(client, "admin@example.com", "AdminPass1"))
    tc = make_auth_headers(await login_user(client, "controller@example.com", "ControllerPass1"))
    tc_id = str(traffic_controller_user.id)
    operator_only = f"/api/v1/insights/segment/{uuid.uuid4()}"  # TRAFFIC_CONTROLLER/ADMIN only
    assert (await client.get(operator_only, headers=tc)).status_code != 403
    demote = await client.patch(f"/api/v1/users/{tc_id}/role", json={"role": "PUBLIC_USER"}, headers=admin)
    assert demote.status_code == 200
    # Roles are read from the database on every request, so the old token loses access at once.
    assert (await client.get(operator_only, headers=tc)).status_code == 403


async def test_expired_token_still_rejected(client: AsyncClient, public_user: User) -> None:
    token = create_access_token(subject=str(public_user.id), additional_claims={"tv": 0},
                                expires_delta=timedelta(seconds=-1))
    assert (await client.get(ME, headers=make_auth_headers(token))).status_code == 401


# ── Login enumeration ─────────────────────────────────────────────────────────

async def test_unknown_email_runs_a_dummy_verification(
    client: AsyncClient, public_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    original = security.verify_password_against_dummy

    def spy(password: str) -> None:
        calls.append(password)
        original(password)

    import app.services.auth_service as auth_service
    monkeypatch.setattr(auth_service, "verify_password_against_dummy", spy)

    unknown = await client.post(LOGIN, json={"email": "nobody@example.com", "password": "Whatever1"})
    wrong = await client.post(LOGIN, json={"email": "testuser@example.com", "password": "Whatever1"})
    assert calls == ["Whatever1"]  # only the unknown-email path uses the dummy hash
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["detail"] == wrong.json()["detail"]  # identical generic message
    assert unknown.json()["error_code"] == wrong.json()["error_code"]


def test_dummy_hash_is_created_once_with_the_active_context() -> None:
    security._dummy_hash = None
    security.verify_password_against_dummy("anything1")
    first = security._dummy_hash
    security.verify_password_against_dummy("anything2")
    assert first is not None and security._dummy_hash == first
    assert security._pwd_context.identify(first) is not None


# ── bcrypt 72-byte limit ─────────────────────────────────────────────────────

def _register(email: str, password: str) -> dict:
    return {"full_name": "Byte Tester", "email": email, "password": password}


async def test_registration_rejects_passwords_over_72_bytes(client: AsyncClient) -> None:
    ascii_73 = "a1" + "b" * 71                      # 73 bytes, 73 characters
    multibyte = "é1" + "é" * 36                     # 38 characters but 76 bytes
    for i, password in enumerate((ascii_73, multibyte)):
        resp = await client.post(REGISTER, json=_register(f"long{i}@example.com", password))
        assert resp.status_code == 422, password
        assert "72 bytes" in resp.text
        assert password not in resp.text           # the password is never echoed back


async def test_registration_accepts_exactly_72_bytes(client: AsyncClient) -> None:
    password = "a1" + "b" * (BCRYPT_MAX_PASSWORD_BYTES - 2)
    resp = await client.post(REGISTER, json=_register("exact72@example.com", password))
    assert resp.status_code == 201
    assert (await client.post(LOGIN, json={"email": "exact72@example.com", "password": password})).status_code == 200


async def test_password_change_rejects_passwords_over_72_bytes(client: AsyncClient, public_user: User) -> None:
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    resp = await client.put(ME, headers=headers,
                            json={"password": "a1" + "c" * 71, "current_password": "TestPass1"})
    assert resp.status_code == 422 and "72 bytes" in resp.text


async def test_concurrent_revocations_never_collapse(test_db: AsyncSession, public_user: User, tmp_path) -> None:
    """Review round 3, finding 5: two revocations that read the same stale version
    (password change racing a deactivation) must both take effect."""
    from app.repositories.user_repository import UserRepository

    stale_a = await test_db.get(User, public_user.id)
    assert stale_a.token_version == 0
    repo = UserRepository(test_db)
    await repo.increment_token_version(stale_a)
    # A second writer still holding token_version == 0 in memory:
    stale_b = User(id=public_user.id, full_name="x", email="x@example.com", hashed_password="x")
    stale_b.token_version = 0
    await repo.increment_token_version(stale_b)
    await test_db.commit()
    assert await _token_version(test_db, "testuser@example.com") == 2
