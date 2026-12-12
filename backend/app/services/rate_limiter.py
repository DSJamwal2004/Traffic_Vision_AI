"""
app/services/rate_limiter.py

Database-backed rate limiting for unauthenticated / high-risk endpoints (AUDIT-015).

Design
  * Fixed windows: the counter for (rule, identifier) resets every
    `window_seconds`, so nobody is locked out permanently.
  * Counters live in the shared database (`rate_limit_buckets`) and are
    updated with one atomic upsert, so limits hold across Uvicorn workers and
    replicas. An in-memory limiter would not.
  * Increments are committed immediately: a later failure or rollback of the
    request cannot undo them.
  * Keys are HMAC-SHA256(secret, rule:identifier); raw IPs/emails are never
    stored. 429 responses contain no IP, email or counter details.
  * Expired windows are deleted opportunistically (a small fraction of hits).

Failure budgets (wrong passwords) are *reserved* atomically before the
password is verified and refunded on success, so parallel requests cannot
exceed them.

Known limits (documented): fixed windows allow up to 2x the limit across a
window boundary; per-IP limits need correct client-IP extraction behind
proxies (RATE_LIMIT_TRUSTED_PROXY_HOPS); the global per-email budget can be
exhausted by a distributed attacker, delaying that user's logins while the
attack continues (per-(email, IP) budgets keep it well above casual abuse).
"""
import hashlib
import hmac
import ipaddress
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import RateLimitExceededError
from app.core.logging import get_logger
from app.repositories.rate_limit_repository import RateLimitRepository

logger = get_logger(__name__)


@dataclass(frozen=True)
class RateLimitRule:
    name: str
    limit: int
    window_seconds: int


def login_ip_rule() -> RateLimitRule:
    return RateLimitRule("login:ip", settings.rate_limit_login_ip_limit, settings.rate_limit_login_ip_window_seconds)


def login_email_ip_failure_rule() -> RateLimitRule:
    """Strict budget for failed logins per (email, client IP)."""
    return RateLimitRule(
        "login:email-ip-failures",
        settings.rate_limit_login_email_failures,
        settings.rate_limit_login_email_window_seconds,
    )


def login_email_global_failure_rule() -> RateLimitRule:
    """Looser budget for failed logins per email across all IPs (distributed guessing)."""
    return RateLimitRule(
        "login:email-failures",
        settings.rate_limit_login_email_global_failures,
        settings.rate_limit_login_email_window_seconds,
    )


def register_ip_rule() -> RateLimitRule:
    return RateLimitRule(
        "register:ip", settings.rate_limit_register_ip_limit, settings.rate_limit_register_ip_window_seconds
    )


def password_change_failure_rule() -> RateLimitRule:
    return RateLimitRule(
        "password-change:user-failures",
        settings.rate_limit_password_change_failures,
        settings.rate_limit_password_change_window_seconds,
    )


def client_ip(request: Request, trusted_proxy_hops: int | None = None) -> str:
    """
    The client address used for per-IP limits.

    With trusted_proxy_hops = 0 the TCP peer address is used. With N > 0 the
    N-th address from the right of X-Forwarded-For is used: the one appended
    by the outermost trusted proxy (left-most entries are client-controlled
    and therefore ignored). Invalid values fall back to the peer address.
    """
    hops = settings.rate_limit_trusted_proxy_hops if trusted_proxy_hops is None else trusted_proxy_hops
    peer = request.client.host if request.client else "unknown"
    if hops <= 0:
        return rate_limit_ip_key(peer)
    # Join every X-Forwarded-For header line: some proxies append a new line
    # instead of extending the client's, which would otherwise let the client
    # control the "rightmost" value.
    raw = ",".join(request.headers.getlist("x-forwarded-for"))
    forwarded = [part.strip() for part in raw.split(",") if part.strip()]
    if not forwarded:
        return rate_limit_ip_key(peer)
    candidate = forwarded[-hops] if len(forwarded) >= hops else forwarded[0]
    try:
        ipaddress.ip_address(candidate)
    except ValueError:
        return rate_limit_ip_key(peer)
    return rate_limit_ip_key(candidate)


def rate_limit_ip_key(address: str) -> str:
    """
    Identifier for per-IP limits. IPv4 (and IPv4-mapped IPv6) addresses are used
    as-is; other IPv6 addresses are grouped by /64, because any IPv6 client
    controls at least a /64 and could otherwise rotate addresses freely.
    """
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


def normalise_email(email: str) -> str:
    return email.strip().lower()


@dataclass(frozen=True)
class Reservation:
    key_hash: str
    window_start: datetime


class RateLimiter:
    def __init__(
        self,
        db: AsyncSession,
        *,
        enabled: bool | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        cleanup_probability: float = 0.02,
        rng: Callable[[], float] = random.random,
    ) -> None:
        self._db = db
        self._repo = RateLimitRepository(db)
        self._enabled = settings.rate_limit_enabled if enabled is None else enabled
        self._clock = clock
        self._cleanup_probability = cleanup_probability
        self._rng = rng

    # ── keys and windows ────────────────────────────────────────────────────

    @staticmethod
    def key_hash(rule: RateLimitRule, identifier: str) -> str:
        message = f"{rule.name}:{identifier}".encode("utf-8")
        return hmac.new(settings.jwt_secret_key.encode("utf-8"), message, hashlib.sha256).hexdigest()

    def _window(self, rule: RateLimitRule) -> tuple[datetime, datetime]:
        now = self._clock()
        epoch = int(now.timestamp())
        start_ts = epoch - (epoch % rule.window_seconds)
        start = datetime.fromtimestamp(start_ts, tz=UTC)
        return start, start + timedelta(seconds=rule.window_seconds)

    def _retry_after(self, window_end: datetime) -> int:
        return max(1, int((window_end - self._clock()).total_seconds() + 0.999))

    # ── operations ──────────────────────────────────────────────────────────

    async def hit(self, rule: RateLimitRule, identifier: str) -> int:
        """Count one event and commit immediately. Returns the count in this window."""
        if not self._enabled:
            return 0
        start, end = self._window(rule)
        count = await self._repo.increment(self.key_hash(rule, identifier), start, end)
        if self._rng() < self._cleanup_probability:
            deleted = await self._repo.delete_expired(self._clock())
            if deleted:
                logger.debug("Rate limiter cleanup | deleted=%d", deleted)
        await self._db.commit()
        return count

    async def enforce(self, rule: RateLimitRule, identifier: str) -> None:
        """Count this attempt; reject it with 429 if it exceeds the limit."""
        if not self._enabled:
            return
        count = await self.hit(rule, identifier)
        if count > rule.limit:
            _, end = self._window(rule)
            logger.warning("Rate limit exceeded | rule=%s", rule.name)
            raise RateLimitExceededError(self._retry_after(end))

    async def reserve(self, rule: RateLimitRule, identifier: str) -> "Reservation | None":
        """
        Atomically take one unit of a *failure* budget before the guarded
        operation runs (e.g. password verification); reject with 429 if the
        budget is exhausted. Call `refund` if the operation succeeds.

        Reserving first (instead of checking, then counting the failure
        afterwards) closes the race in which many parallel requests all pass
        a read-only check before any failure is recorded.
        """
        if not self._enabled:
            return None
        start, end = self._window(rule)
        key = self.key_hash(rule, identifier)
        count = await self._repo.increment(key, start, end)
        await self._db.commit()
        if count > rule.limit:
            logger.warning("Rate limit exceeded | rule=%s", rule.name)
            raise RateLimitExceededError(self._retry_after(end))
        return Reservation(key, start)

    async def refund(self, reservation: "Reservation | None") -> None:
        """Return a reserved unit (the guarded operation succeeded)."""
        if reservation is None:
            return
        await self._repo.decrement(reservation.key_hash, reservation.window_start)
        await self._db.commit()

    async def refund_after_error(self, *reservations: "Reservation | None") -> None:
        """
        Return reserved units after the guarded operation failed for a reason
        other than wrong credentials. The request's work is rolled back first
        (never committed half-way), and a refund failure is only logged so the
        original exception is what the caller re-raises.
        """
        try:
            await self._db.rollback()
            for reservation in reservations:
                if reservation is not None:
                    await self._repo.decrement(reservation.key_hash, reservation.window_start)
            await self._db.commit()
        except Exception:  # noqa: BLE001 - never mask the original error
            logger.warning("Rate limiter refund failed after an error; the window will expire normally")

    async def check(self, rule: RateLimitRule, identifier: str) -> None:
        """Reject with 429 if the limit is already reached, without counting (used for failure-only rules)."""
        if not self._enabled:
            return
        start, end = self._window(rule)
        if await self._repo.get_count(self.key_hash(rule, identifier), start) >= rule.limit:
            logger.warning("Rate limit exceeded | rule=%s", rule.name)
            raise RateLimitExceededError(self._retry_after(end))
