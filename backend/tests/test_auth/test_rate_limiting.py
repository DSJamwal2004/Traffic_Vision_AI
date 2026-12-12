"""
tests/test_auth/test_rate_limiting.py

AUDIT-015: database-backed rate limiting of login, registration and password
changes: 429 + Retry-After, generic messages, no permanent lockout, correct
counting across independent database connections (workers/replicas), and
safe client-IP extraction behind proxies.
"""
import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from starlette.requests import Request

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.exceptions import RateLimitExceededError
from app.dependencies.auth import get_rate_limiter
from app.main import app
from app.models.rate_limit import RateLimitBucket
from app.models.user import User
from app.services.rate_limiter import RateLimiter, RateLimitRule, client_ip
from tests.conftest import login_user, make_auth_headers

LOGIN = "/api/v1/auth/login"
REGISTER = "/api/v1/auth/register"
ME = "/api/v1/users/me"


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 11, 30, 12, 0, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch, client: AsyncClient):
    """Route the app's limiter through a controllable clock (no real waiting)."""
    from fastapi import Depends

    c = Clock()

    def override(db: AsyncSession = Depends(get_db)) -> RateLimiter:
        return RateLimiter(db, clock=c, cleanup_probability=0.0)

    app.dependency_overrides[get_rate_limiter] = override
    yield c
    app.dependency_overrides.pop(get_rate_limiter, None)


def _assert_generic_429(resp, *forbidden: str) -> None:
    assert resp.status_code == 429
    body = resp.json()
    assert body["error_code"] == "RATE_LIMITED"
    assert int(resp.headers["Retry-After"]) >= 1
    for value in forbidden:
        assert value not in resp.text  # no email, IP or password echoed


# ── Login ─────────────────────────────────────────────────────────────────────

async def test_failed_logins_per_email_are_throttled_then_recover(
    client: AsyncClient, public_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 3)
    monkeypatch.setattr(settings, "rate_limit_login_email_window_seconds", 900)
    bad = {"email": "testuser@example.com", "password": "Wrong1234"}
    for _ in range(3):
        assert (await client.post(LOGIN, json=bad)).status_code == 401

    # Throttled now, even with the right password (checked before any hashing).
    good = {"email": "TestUser@Example.com", "password": "TestPass1"}  # case-insensitive key
    resp = await client.post(LOGIN, json=good)
    _assert_generic_429(resp, "testuser@example.com", "TestPass1", "127.0.0.1")
    assert int(resp.headers["Retry-After"]) <= 900

    # Not a permanent lockout: the next window allows login again.
    clock.now += timedelta(seconds=900)
    assert (await client.post(LOGIN, json=good)).status_code == 200


async def test_email_throttle_does_not_affect_other_accounts(
    client: AsyncClient, public_user: User, admin_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 2)
    for _ in range(2):
        await client.post(LOGIN, json={"email": "testuser@example.com", "password": "Wrong1234"})
    assert (await client.post(LOGIN, json={"email": "testuser@example.com", "password": "TestPass1"})).status_code == 429
    assert (await client.post(LOGIN, json={"email": "admin@example.com", "password": "AdminPass1"})).status_code == 200


async def test_successful_logins_do_not_consume_the_email_failure_budget(
    client: AsyncClient, public_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 2)
    for _ in range(5):
        assert (await client.post(LOGIN, json={"email": "testuser@example.com", "password": "TestPass1"})).status_code == 200


async def test_unknown_emails_are_counted_too(
    client: AsyncClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 2)
    for _ in range(2):
        assert (await client.post(LOGIN, json={"email": "ghost@example.com", "password": "Guess1234"})).status_code == 401
    # Same response for unknown and known emails: no enumeration via the limiter either.
    _assert_generic_429(await client.post(LOGIN, json={"email": "ghost@example.com", "password": "Guess1234"}),
                        "ghost@example.com")


async def test_login_attempts_per_ip_are_limited(
    client: AsyncClient, public_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_ip_limit", 4)
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 100)
    for i in range(4):  # credential stuffing across many emails from one address
        assert (await client.post(LOGIN, json={"email": f"user{i}@example.com", "password": "Guess1234"})).status_code == 401
    _assert_generic_429(await client.post(LOGIN, json={"email": "testuser@example.com", "password": "TestPass1"}))
    clock.now += timedelta(seconds=settings.rate_limit_login_ip_window_seconds)
    assert (await client.post(LOGIN, json={"email": "testuser@example.com", "password": "TestPass1"})).status_code == 200


async def test_per_ip_limit_uses_trusted_forwarded_address(
    client: AsyncClient, public_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_ip_limit", 2)
    monkeypatch.setattr(settings, "rate_limit_trusted_proxy_hops", 1)
    creds = {"email": "testuser@example.com", "password": "TestPass1"}
    a = {"X-Forwarded-For": "203.0.113.7"}
    b = {"X-Forwarded-For": "198.51.100.9"}
    for _ in range(2):
        assert (await client.post(LOGIN, json=creds, headers=a)).status_code == 200
    _assert_generic_429(await client.post(LOGIN, json=creds, headers=a), "203.0.113.7")
    assert (await client.post(LOGIN, json=creds, headers=b)).status_code == 200  # different client behind the proxy
    # Spoofing extra left-hand entries does not escape the limit.
    spoofed = {"X-Forwarded-For": "10.9.9.9, 203.0.113.7"}
    assert (await client.post(LOGIN, json=creds, headers=spoofed)).status_code == 429


# ── Registration ──────────────────────────────────────────────────────────────

async def test_registration_is_limited_per_ip(
    client: AsyncClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_register_ip_limit", 2)
    def body(i: int) -> dict:
        return {"full_name": "Rate Test", "email": f"r{i}@example.com", "password": "Register1"}
    assert (await client.post(REGISTER, json=body(1))).status_code == 201
    assert (await client.post(REGISTER, json=body(2))).status_code == 201
    _assert_generic_429(await client.post(REGISTER, json=body(3)), "r3@example.com")
    clock.now += timedelta(seconds=settings.rate_limit_register_ip_window_seconds)
    assert (await client.post(REGISTER, json=body(3))).status_code == 201


# ── Password change ───────────────────────────────────────────────────────────

async def test_wrong_current_password_attempts_are_limited_per_user(
    client: AsyncClient, public_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_password_change_failures", 2)
    headers = make_auth_headers(await login_user(client, "testuser@example.com", "TestPass1"))
    wrong = {"password": "NewValid1", "current_password": "Wrong1234"}
    for _ in range(2):
        assert (await client.put(ME, headers=headers, json=wrong)).status_code == 400
    right = {"password": "NewValid1", "current_password": "TestPass1"}
    _assert_generic_429(await client.put(ME, headers=headers, json=right), "TestPass1", "NewValid1")
    # Name-only updates are not affected by the password throttle.
    assert (await client.put(ME, headers=headers, json={"full_name": "Still Works"})).status_code == 200
    clock.now += timedelta(seconds=settings.rate_limit_password_change_window_seconds)
    assert (await client.put(ME, headers=headers, json=right)).status_code == 200


# ── Storage, privacy, cleanup ─────────────────────────────────────────────────

async def test_counters_store_only_hashed_keys(
    client: AsyncClient, test_db: AsyncSession, clock: Clock
) -> None:
    await client.post(LOGIN, json={"email": "private@example.com", "password": "Guess1234"})
    rows = (await test_db.execute(select(RateLimitBucket))).scalars().all()
    assert rows, "attempts should be recorded"
    for row in rows:
        assert len(row.key_hash) == 64
        assert "private" not in row.key_hash and "127.0.0.1" not in row.key_hash


async def test_expired_windows_are_cleaned_up(test_db: AsyncSession) -> None:
    c = Clock()
    rule = RateLimitRule("cleanup-test", 5, 60)
    limiter = RateLimiter(test_db, enabled=True, clock=c, cleanup_probability=1.0)
    await limiter.hit(rule, "a")
    c.now += timedelta(seconds=120)
    await limiter.hit(rule, "a")  # cleanup runs on this hit and removes the expired first window
    remaining = (await test_db.execute(select(func.count()).select_from(RateLimitBucket))).scalar_one()
    assert remaining == 1


async def test_disabled_limiter_is_a_no_op(test_db: AsyncSession) -> None:
    limiter = RateLimiter(test_db, enabled=False)
    rule = RateLimitRule("off", 1, 60)
    for _ in range(5):
        await limiter.enforce(rule, "x")
    assert (await test_db.execute(select(func.count()).select_from(RateLimitBucket))).scalar_one() == 0


async def test_limit_holds_across_independent_connections(tmp_path: Path) -> None:
    """Two 'workers' (separate engines/connection pools on one database) race
    for the same key: exactly `limit` attempts are admitted in total."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'rl.db'}"
    engines = [create_async_engine(url, poolclass=NullPool, connect_args={"timeout": 30}) for _ in range(2)]
    async with engines[0].begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factories = [async_sessionmaker(e, expire_on_commit=False) for e in engines]
    rule = RateLimitRule("race", 7, 3600)
    c = Clock()

    async def attempt(i: int) -> bool:
        async with factories[i % 2]() as session:
            try:
                await RateLimiter(session, enabled=True, clock=c, cleanup_probability=0.0).enforce(rule, "victim")
                return True
            except RateLimitExceededError:
                return False

    results = await asyncio.gather(*(attempt(i) for i in range(20)))
    assert sum(results) == 7
    async with factories[1]() as session:
        assert (await session.execute(select(RateLimitBucket.count))).scalar_one() == 20
    for e in engines:
        await e.dispose()


# ── Client IP extraction ──────────────────────────────────────────────────────

def _request(peer: str, xff: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff is not None else []
    return Request({"type": "http", "client": (peer, 1234), "headers": headers})


@pytest.mark.parametrize(
    ("hops", "xff", "expected"),
    [
        (0, "203.0.113.7", "10.0.0.1"),                  # untrusted header ignored
        (1, "203.0.113.7", "203.0.113.7"),
        (1, "6.6.6.6, 203.0.113.7", "203.0.113.7"),      # client-supplied prefix ignored
        (2, "203.0.113.7, 10.1.1.1", "203.0.113.7"),
        (2, "203.0.113.7", "203.0.113.7"),               # fewer entries than hops
        (1, "not-an-ip", "10.0.0.1"),                    # garbage falls back to the peer
        (1, None, "10.0.0.1"),
        (1, "2001:db8::1", "2001:db8::/64"),            # IPv6 grouped by /64 (rotation-resistant)
        (1, "2001:db8::abcd:1", "2001:db8::/64"),
        (1, "::ffff:203.0.113.7", "203.0.113.7"),        # IPv4-mapped folds back to IPv4
    ],
)
def test_client_ip(hops: int, xff: str | None, expected: str) -> None:
    assert client_ip(_request("10.0.0.1", xff), trusted_proxy_hops=hops) == expected


def test_client_ip_uses_all_forwarded_header_lines() -> None:
    """Review round 3, finding 2: a proxy that appends a separate header line
    must still win over a client-supplied first line."""
    request = Request({"type": "http", "client": ("10.0.0.1", 1), "headers": [
        (b"x-forwarded-for", b"6.6.6.6"),          # sent by the client
        (b"x-forwarded-for", b"203.0.113.7"),      # appended by the trusted proxy
    ]})
    assert client_ip(request, trusted_proxy_hops=1) == "203.0.113.7"


# ── Review round 3 regressions ────────────────────────────────────────────────

async def test_parallel_failures_cannot_exceed_the_reserved_budget(tmp_path: Path) -> None:
    """Finding 1: failure budgets are reserved atomically *before* verification,
    so a burst of parallel guesses from several 'workers' admits at most `limit`."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'burst.db'}"
    engines = [create_async_engine(url, poolclass=NullPool, connect_args={"timeout": 30}) for _ in range(3)]
    async with engines[0].begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factories = [async_sessionmaker(e, expire_on_commit=False) for e in engines]
    rule = RateLimitRule("burst", 3, 900)
    c = Clock()

    async def guess(i: int) -> bool:
        async with factories[i % 3]() as session:
            try:
                await RateLimiter(session, enabled=True, clock=c, cleanup_probability=0.0).reserve(rule, "victim")
            except RateLimitExceededError:
                return False
            await asyncio.sleep(0)  # the (failed) password check would run here
            return True

    results = await asyncio.gather(*(guess(i) for i in range(30)))
    assert sum(results) == 3
    for e in engines:
        await e.dispose()


async def test_successful_operation_refunds_its_reservation(test_db: AsyncSession) -> None:
    c = Clock()
    rule = RateLimitRule("refund", 2, 900)
    limiter = RateLimiter(test_db, enabled=True, clock=c, cleanup_probability=0.0)
    for _ in range(10):  # ten successes never exhaust a budget of 2
        await limiter.refund(await limiter.reserve(rule, "user"))
    await limiter.reserve(rule, "user")
    await limiter.reserve(rule, "user")
    with pytest.raises(RateLimitExceededError):
        await limiter.reserve(rule, "user")


async def test_attacker_ip_exhausts_only_its_own_email_budget(
    client: AsyncClient, public_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Finding 4: the strict failure budget is per (email, IP); the victim's own
    IP keeps working until the much larger global per-email budget is reached."""
    monkeypatch.setattr(settings, "rate_limit_trusted_proxy_hops", 1)
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 3)
    monkeypatch.setattr(settings, "rate_limit_login_email_global_failures", 6)
    attacker = {"X-Forwarded-For": "198.51.100.66"}
    victim = {"X-Forwarded-For": "203.0.113.10"}
    bad = {"email": "testuser@example.com", "password": "Guess1234"}
    good = {"email": "testuser@example.com", "password": "TestPass1"}
    for _ in range(3):
        assert (await client.post(LOGIN, json=bad, headers=attacker)).status_code == 401
    assert (await client.post(LOGIN, json=bad, headers=attacker)).status_code == 429
    assert (await client.post(LOGIN, json=good, headers=victim)).status_code == 200

    # A distributed attack eventually hits the global per-email budget (bounded guessing).
    for i in range(3):
        await client.post(LOGIN, json=bad, headers={"X-Forwarded-For": f"192.0.2.{i + 1}"})
    assert (await client.post(LOGIN, json=good, headers=victim)).status_code == 429
    clock.now += timedelta(seconds=settings.rate_limit_login_email_window_seconds)
    assert (await client.post(LOGIN, json=good, headers=victim)).status_code == 200


async def test_inactive_account_does_not_consume_failure_budget(
    client: AsyncClient, public_user: User, test_db: AsyncSession, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 1)
    public_user.is_active = False
    await test_db.commit()
    for _ in range(3):
        assert (await client.post(LOGIN, json={"email": "testuser@example.com", "password": "TestPass1"})).status_code == 403


async def test_retry_after_is_readable_by_the_browser(
    client: AsyncClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_login_ip_limit", 1)
    origin = settings.cors_origins_list[0]
    body = {"email": "x@example.com", "password": "Guess1234"}
    await client.post(LOGIN, json=body, headers={"Origin": origin})
    resp = await client.post(LOGIN, json=body, headers={"Origin": origin})
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers["access-control-expose-headers"]


async def test_refund_after_error_rolls_back_and_never_masks_the_error(test_db: AsyncSession) -> None:
    """Round-3 verification follow-up: refunds after a non-credential error roll
    back pending work first and swallow their own failures."""
    from app.models.user import UserRole

    c = Clock()
    rule = RateLimitRule("err", 1, 900)
    limiter = RateLimiter(test_db, enabled=True, clock=c, cleanup_probability=0.0)
    reservation = await limiter.reserve(rule, "k")
    test_db.add(User(full_name="Half Done", email="half@example.com", hashed_password="x", role=UserRole.PUBLIC_USER))
    await limiter.refund_after_error(reservation)
    assert (await test_db.execute(select(func.count()).select_from(User))).scalar_one() == 0  # not committed
    await limiter.reserve(rule, "k")  # the unit was returned

    class Broken:
        async def rollback(self):
            raise RuntimeError("connection lost")

    broken = RateLimiter(test_db, enabled=True, clock=c)
    broken._db = Broken()  # type: ignore[assignment]
    await broken.refund_after_error(reservation)  # logs, does not raise


async def test_global_429_does_not_charge_the_pair_budget(
    client: AsyncClient, public_user: User, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "rate_limit_trusted_proxy_hops", 1)
    monkeypatch.setattr(settings, "rate_limit_login_email_failures", 2)
    monkeypatch.setattr(settings, "rate_limit_login_email_global_failures", 2)
    bad = {"email": "testuser@example.com", "password": "Guess1234"}
    for i in range(2):  # distributed: exhausts only the global budget
        await client.post(LOGIN, json=bad, headers={"X-Forwarded-For": f"192.0.2.{i + 1}"})
    victim = {"X-Forwarded-For": "203.0.113.10"}
    for _ in range(3):  # rejected by the global budget; the victim's pair budget stays untouched
        assert (await client.post(LOGIN, json=bad, headers=victim)).status_code == 429
    # Same window, global budget raised: the victim still has the full pair budget (2).
    monkeypatch.setattr(settings, "rate_limit_login_email_global_failures", 100)
    assert (await client.post(LOGIN, json=bad, headers=victim)).status_code == 401
    assert (await client.post(LOGIN, json=bad, headers=victim)).status_code == 401
    assert (await client.post(LOGIN, json=bad, headers=victim)).status_code == 429
