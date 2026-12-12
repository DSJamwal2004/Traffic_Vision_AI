"""
tests/test_analytics/test_analytics_security.py

AUDIT-004 regression tests:
  - authentication on the four previously public analytics endpoints
  - bounded date windows for history and peak hours
  - database-side history aggregation (no ORM materialisation)

Note: peak-hours uses PostgreSQL date_trunc, which SQLite lacks; its router
auth tests stub ReadingRepository.get_hourly_averages so that only the
authentication layer is exercised here. Window bounds for peak hours are
tested at service level.
"""
import uuid
from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AnalyticsInvalidBucketError,
    AnalyticsRangeExceededError,
    InvalidDateRangeError,
)
from app.core.security import create_access_token, hash_password
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel, TrafficSegment
from app.models.user import User, UserRole
from app.repositories.reading_repository import ReadingRepository
from app.services.analytics_service import (
    AnalyticsService,
    DEFAULT_ANALYTICS_WINDOW,
    PEAK_HOURS_MAX_RANGE,
    resolve_time_window,
)
from tests.conftest import login_user, make_auth_headers


SEGMENT_ID = uuid.UUID("a1b2c3d4-e5f6-4a7b-8c9d-aabbccddeeff")  # contains letters: SQLite gives the PG UUID type NUMERIC affinity

PUBLIC_ENDPOINTS = [
    "/api/v1/analytics/summary",
    "/api/v1/analytics/congestion-heatmap",
    "/api/v1/analytics/peak-hours",
    f"/api/v1/analytics/segments/{SEGMENT_ID}/history",
]


# ── Fixtures / helpers ────────────────────────────────────────────────────────

@pytest.fixture
def stub_hourly_averages(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    stub = AsyncMock(return_value=[])
    monkeypatch.setattr(ReadingRepository, "get_hourly_averages", stub)
    return stub


async def _add_segment(db: AsyncSession, segment_id: uuid.UUID = SEGMENT_ID) -> None:
    db.add(
        TrafficSegment(
            id=segment_id,
            name="Analytics security segment",
            start_point="A",
            end_point="B",
            start_latitude=18.5,
            start_longitude=73.8,
            end_latitude=18.6,
            end_longitude=73.9,
            length_km=1.2,
            speed_limit_kmh=60,
        )
    )
    await db.commit()


def _reading(at: datetime, vehicles: int = 100, speed: float = 40.0) -> TrafficReading:
    return TrafficReading(
        segment_id=SEGMENT_ID,
        vehicle_count=vehicles,
        average_speed_kmh=speed,
        congestion_level=CongestionLevel.MODERATE,
        recorded_at=at,
    )


async def _headers_for(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    return make_auth_headers(await login_user(client, email, password))


def _history_url(**params: str) -> str:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"/api/v1/analytics/segments/{SEGMENT_ID}/history"
    return f"{url}?{query}" if query else url


def _iso(dt: datetime) -> str:
    return dt.isoformat().replace("+", "%2B")


# ── Authentication ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", PUBLIC_ENDPOINTS)
async def test_missing_token_is_rejected(client: AsyncClient, path: str) -> None:
    # Established project contract: HTTPBearer rejects a missing token with 403.
    response = await client.get(path)
    assert response.status_code == 403


@pytest.mark.parametrize("path", PUBLIC_ENDPOINTS)
async def test_invalid_token_is_rejected(client: AsyncClient, path: str) -> None:
    response = await client.get(path, headers=make_auth_headers("not.a.jwt"))
    assert response.status_code == 401


@pytest.mark.parametrize("path", PUBLIC_ENDPOINTS)
async def test_inactive_user_is_rejected(client: AsyncClient, inactive_user, path: str) -> None:
    token = create_access_token(subject=str(inactive_user.id), additional_claims={"role": "PUBLIC_USER"})
    response = await client.get(path, headers=make_auth_headers(token))
    assert response.status_code == 403
    assert response.json()["error_code"] == "ACCOUNT_INACTIVE"


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.TRAFFIC_CONTROLLER, UserRole.PUBLIC_USER])
@pytest.mark.parametrize("path", PUBLIC_ENDPOINTS)
async def test_every_authenticated_role_can_read(
    client: AsyncClient,
    test_db: AsyncSession,
    stub_hourly_averages: AsyncMock,
    role: UserRole,
    path: str,
) -> None:
    email = f"{role.value.lower()}@roles.example.com"
    test_db.add(
        User(
            full_name=f"{role.value} reader",
            email=email,
            hashed_password=hash_password("RolePass1"),
            role=role,
            is_active=True,
        )
    )
    await _add_segment(test_db)
    response = await client.get(path, headers=await _headers_for(client, email, "RolePass1"))
    assert response.status_code == 200, response.text


async def test_restricted_analytics_still_reject_public_user(client: AsyncClient, public_user) -> None:
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    response = await client.get(
        f"/api/v1/analytics/segments/{SEGMENT_ID}/trends", headers=headers
    )
    assert response.status_code == 403


# ── History windows (router) ──────────────────────────────────────────────────

async def test_history_defaults_to_last_24_hours(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    now = datetime.now(UTC)
    test_db.add_all([_reading(now - timedelta(hours=1)), _reading(now - timedelta(hours=30))])
    await test_db.commit()

    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    response = await client.get(_history_url(), headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert sum(b["reading_count"] for b in data) == 1


async def test_history_with_only_from_dt(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    now = datetime.now(UTC)
    test_db.add_all([_reading(now - timedelta(hours=1)), _reading(now - timedelta(hours=30))])
    await test_db.commit()

    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    response = await client.get(
        _history_url(from_dt=_iso(now - timedelta(hours=48))), headers=headers
    )
    assert response.status_code == 200
    assert sum(b["reading_count"] for b in response.json()) == 2


async def test_history_with_only_to_dt(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    now = datetime.now(UTC)
    test_db.add_all([_reading(now - timedelta(hours=1)), _reading(now - timedelta(hours=30))])
    await test_db.commit()

    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    # Window = [to_dt - 24h, to_dt] -> only the 30h-old reading.
    response = await client.get(_history_url(to_dt=_iso(now - timedelta(hours=25))), headers=headers)
    assert response.status_code == 200
    assert sum(b["reading_count"] for b in response.json()) == 1


async def test_history_maximum_range_is_accepted(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    to_dt = datetime(2026, 6, 1, tzinfo=UTC)
    from_dt = to_dt - timedelta(days=90)
    response = await client.get(
        _history_url(from_dt=_iso(from_dt), to_dt=_iso(to_dt), bucket_minutes="60"), headers=headers
    )
    assert response.status_code == 200
    assert response.json() == []


async def test_history_range_exceeding_maximum_is_rejected(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    to_dt = datetime(2026, 6, 1, tzinfo=UTC)
    from_dt = to_dt - timedelta(days=90, minutes=1)
    response = await client.get(
        _history_url(from_dt=_iso(from_dt), to_dt=_iso(to_dt)), headers=headers
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "ANALYTICS_RANGE_EXCEEDED"


async def test_history_single_bound_cannot_bypass_maximum(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    from_dt = datetime.now(UTC) - timedelta(days=400)
    response = await client.get(_history_url(from_dt=_iso(from_dt)), headers=headers)
    assert response.status_code == 422
    assert response.json()["error_code"] == "ANALYTICS_RANGE_EXCEEDED"


async def test_history_reversed_dates_are_rejected(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    now = datetime.now(UTC)
    response = await client.get(
        _history_url(from_dt=_iso(now), to_dt=_iso(now - timedelta(hours=1))), headers=headers
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "INVALID_DATE_RANGE"


@pytest.mark.parametrize("bucket", ["0", "7", "-5", "120"])
async def test_history_invalid_bucket_is_rejected(client, test_db, public_user, bucket: str) -> None:
    await _add_segment(test_db)
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    response = await client.get(_history_url(bucket_minutes=bucket), headers=headers)
    assert response.status_code == 422
    assert response.json()["error_code"] == "ANALYTICS_INVALID_BUCKET"


async def test_history_too_many_buckets_is_rejected(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    to_dt = datetime(2026, 6, 1, tzinfo=UTC)
    from_dt = to_dt - timedelta(days=60)  # 60 days / 5 min = 17,280 buckets > 10,000
    response = await client.get(
        _history_url(from_dt=_iso(from_dt), to_dt=_iso(to_dt), bucket_minutes="5"), headers=headers
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "ANALYTICS_RESULT_LIMIT"


async def test_history_empty_dataset_returns_empty_list(client, test_db, public_user) -> None:
    await _add_segment(test_db)
    headers = await _headers_for(client, "testuser@example.com", "TestPass1")
    response = await client.get(_history_url(), headers=headers)
    assert response.status_code == 200
    assert response.json() == []


# ── History aggregation (repository / service) ────────────────────────────────

async def test_history_aggregates_large_dataset_in_database(
    test_db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """5,000 readings over 24h are aggregated in SQL into hourly buckets."""
    await _add_segment(test_db)
    end = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    start = end - timedelta(hours=24)
    step = (end - start) / 5000
    readings = [
        _reading(start + step * i, vehicles=i % 200, speed=20.0 + (i % 40))
        for i in range(5000)
    ]
    test_db.add_all(readings)
    await test_db.commit()

    # The service must not fall back to loading ORM rows.
    async def _forbidden(*args, **kwargs):
        raise AssertionError("history must not materialise individual readings")

    monkeypatch.setattr(ReadingRepository, "get_all", _forbidden)

    from app.repositories.alert_repository import AlertRepository
    from app.repositories.prediction_repository import PredictionRepository
    from app.repositories.segment_repository import SegmentRepository

    service = AnalyticsService(
        ReadingRepository(test_db),
        AlertRepository(test_db),
        SegmentRepository(test_db),
        PredictionRepository(test_db),
    )
    history = await service.get_segment_history(SEGMENT_ID, start, end, 60)

    assert len(history) == 24
    assert sum(b.reading_count for b in history) == 5000

    # Cross-check every bucket against an independent Python computation.
    expected: dict[datetime, list[TrafficReading]] = {}
    for r in readings:
        key = r.recorded_at.replace(minute=0, second=0, microsecond=0)
        expected.setdefault(key, []).append(r)
    for bucket in history:
        rows = expected[bucket.bucket_start]
        assert bucket.reading_count == len(rows)
        assert bucket.avg_vehicle_count == pytest.approx(sum(r.vehicle_count for r in rows) / len(rows))
        assert bucket.avg_speed_kmh == pytest.approx(sum(r.average_speed_kmh for r in rows) / len(rows))


async def test_history_bucket_alignment_matches_minute_truncation(test_db: AsyncSession) -> None:
    await _add_segment(test_db)
    base = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    test_db.add_all(
        [
            _reading(base + timedelta(minutes=7), vehicles=10),
            _reading(base + timedelta(minutes=14, seconds=59), vehicles=20),
            _reading(base + timedelta(minutes=16), vehicles=30),
        ]
    )
    await test_db.commit()

    rows = await ReadingRepository(test_db).get_bucketed_history(
        segment_id=SEGMENT_ID,
        from_dt=base,
        to_dt=base + timedelta(hours=1),
        bucket_minutes=15,
    )
    assert [(r["bucket_start"], r["reading_count"]) for r in rows] == [
        (base, 2),
        (base + timedelta(minutes=15), 1),
    ]
    assert rows[0]["avg_vehicle_count"] == pytest.approx(15.0)
    assert rows[0]["bucket_start"].tzinfo is not None


# ── Window resolution (pure) ──────────────────────────────────────────────────

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
MAX = timedelta(days=90)


def test_window_defaults_to_last_24_hours() -> None:
    assert resolve_time_window(None, None, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW) == (
        NOW - timedelta(hours=24),
        NOW,
    )


def test_window_only_from_ends_now() -> None:
    start = NOW - timedelta(days=3)
    assert resolve_time_window(start, None, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW) == (start, NOW)


def test_window_only_to_uses_default_length() -> None:
    end = NOW - timedelta(days=10)
    assert resolve_time_window(None, end, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW) == (
        end - timedelta(hours=24),
        end,
    )


def test_window_naive_datetimes_are_utc_and_offsets_are_normalised() -> None:
    naive = datetime(2026, 11, 30, 6, 0)
    ist = datetime(2026, 11, 30, 12, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    start, end = resolve_time_window(naive, ist, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW)
    assert start == datetime(2026, 11, 30, 6, 0, tzinfo=UTC)
    assert end == datetime(2026, 11, 30, 7, 0, tzinfo=UTC)
    assert end.utcoffset() == timedelta(0)


def test_window_equal_bounds_rejected() -> None:
    with pytest.raises(InvalidDateRangeError):
        resolve_time_window(NOW, NOW, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW)


def test_window_future_from_without_to_rejected() -> None:
    with pytest.raises(InvalidDateRangeError):
        resolve_time_window(NOW + timedelta(hours=1), None, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW)


def test_window_exact_maximum_allowed_and_one_second_more_rejected() -> None:
    resolve_time_window(NOW - MAX, NOW, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW)
    with pytest.raises(AnalyticsRangeExceededError):
        resolve_time_window(
            NOW - MAX - timedelta(seconds=1), NOW, default_window=DEFAULT_ANALYTICS_WINDOW, max_range=MAX, now=NOW
        )


# ── Peak hours bounds (service level; date_trunc is PostgreSQL-only) ──────────

def _service_with_reading_repo(reading_repo) -> AnalyticsService:
    return AnalyticsService(reading_repo, AsyncMock(), AsyncMock(), AsyncMock())


async def test_peak_hours_default_window_is_bounded() -> None:
    repo = AsyncMock()
    repo.get_hourly_averages.return_value = []
    await _service_with_reading_repo(repo).get_peak_hour_averages()
    kwargs = repo.get_hourly_averages.await_args.kwargs
    assert kwargs["from_dt"] is not None and kwargs["to_dt"] is not None
    assert kwargs["to_dt"] - kwargs["from_dt"] == DEFAULT_ANALYTICS_WINDOW


async def test_peak_hours_only_from_dt_is_bounded_and_capped() -> None:
    repo = AsyncMock()
    repo.get_hourly_averages.return_value = []
    service = _service_with_reading_repo(repo)
    await service.get_peak_hour_averages(from_dt=datetime.now(UTC) - timedelta(days=2))
    assert repo.get_hourly_averages.await_args.kwargs["to_dt"] is not None

    with pytest.raises(AnalyticsRangeExceededError):
        await service.get_peak_hour_averages(from_dt=datetime.now(UTC) - PEAK_HOURS_MAX_RANGE - timedelta(hours=1))


async def test_peak_hours_reversed_range_rejected() -> None:
    service = _service_with_reading_repo(AsyncMock())
    now = datetime.now(UTC)
    with pytest.raises(InvalidDateRangeError):
        await service.get_peak_hour_averages(from_dt=now, to_dt=now - timedelta(hours=1))


async def test_history_service_validates_bucket_before_querying() -> None:
    segment_repo = AsyncMock()
    segment_repo.get_by_id.return_value = object()
    reading_repo = AsyncMock()
    service = AnalyticsService(reading_repo, AsyncMock(), segment_repo, AsyncMock())
    with pytest.raises(AnalyticsInvalidBucketError):
        await service.get_segment_history(SEGMENT_ID, None, None, 7)
    reading_repo.get_bucketed_history.assert_not_awaited()
