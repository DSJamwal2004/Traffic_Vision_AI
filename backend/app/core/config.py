"""
app/core/config.py

Centralized configuration management using Pydantic BaseSettings.
All settings are loaded from environment variables (or .env file).

Extension point: Future modules may add their own settings classes
that inherit from or compose with Settings.
"""
import math
from collections import Counter
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class InsecureConfigurationError(RuntimeError):
    """
    Raised at startup when production security requirements are not met.

    Deliberately NOT a ValueError: pydantic would wrap a ValueError into a
    ValidationError whose text includes the raw settings input (and therefore
    the secret). This exception carries only a remediation message.
    """


_LIBPQ_ONLY_QUERY_PARAMS = frozenset({"channel_binding", "gssencmode", "target_session_attrs"})


def normalize_database_url(url: str) -> str:
    """
    Rewrite a provider-style PostgreSQL URL into one the asyncpg driver accepts.

    Render, Neon, Heroku and Supabase hand out ``postgres://`` or
    ``postgresql://`` URLs, often with libpq query options such as
    ``sslmode=require&channel_binding=require``. asyncpg rejects ``sslmode``
    (it uses ``ssl``) and libpq-only options, so the URL is rewritten to the
    ``postgresql+asyncpg://`` scheme, ``sslmode`` becomes ``ssl`` and the
    libpq-only options are dropped. Other URLs (e.g. SQLite) are unchanged.
    """
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    url = url.strip()
    scheme, sep, rest = url.partition("://")
    if not sep or scheme not in {"postgres", "postgresql", "postgresql+asyncpg"}:
        return url
    parts = urlsplit("postgresql+asyncpg://" + rest)
    query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key in _LIBPQ_ONLY_QUERY_PARAMS:
            continue
        query.append(("ssl" if key == "sslmode" else key, value))
    return urlunsplit(parts._replace(query=urlencode(query)))


# Fragments found in documented/example/placeholder secrets (compared lowercase).
_PLACEHOLDER_SECRET_MARKERS: tuple[str, ...] = (
    "change_me", "changeme", "change-me", "replace_me", "replace-me", "replaceme",
    "your_secret", "your-secret", "yoursecret", "secret_key_here", "placeholder",
    "example", "default", "<", ">", "ci_secret_key_for_testing",
)
_MIN_PRODUCTION_SECRET_LENGTH = 32
_MIN_PRODUCTION_SECRET_UNIQUE_CHARS = 10
_MIN_PRODUCTION_SECRET_ENTROPY_BITS = 128.0
MIN_TOMTOM_INTERVAL_SECONDS = 60
# The ingestion runner renews its lease this often (at most); see ingestion_runner.py.
LEASE_HEARTBEAT_SECONDS = 15


def _estimated_entropy_bits(value: str) -> float:
    """Shannon-entropy estimate of a string (bits/char x length)."""
    counts = Counter(value)
    length = len(value)
    per_char = -sum((n / length) * math.log2(n / length) for n in counts.values())
    return per_char * length


def _is_repetition(value: str) -> bool:
    """True when the value is a short pattern repeated (e.g. 'abcabcabc...')."""
    length = len(value)
    for size in range(1, length // 2 + 1):
        if length % size == 0 and value[:size] * (length // size) == value:
            return True
    return False


def jwt_secret_problems(secret: str) -> list[str]:
    """
    Return human-readable reasons why `secret` is unfit for production.
    Never includes the secret itself.
    """
    problems: list[str] = []
    lowered = secret.lower()
    if len(secret) < _MIN_PRODUCTION_SECRET_LENGTH:
        problems.append(f"shorter than {_MIN_PRODUCTION_SECRET_LENGTH} characters")
    if any(marker in lowered for marker in _PLACEHOLDER_SECRET_MARKERS):
        problems.append("looks like a placeholder/example value")
    if len(set(secret)) < _MIN_PRODUCTION_SECRET_UNIQUE_CHARS:
        problems.append("uses too few distinct characters")
    if secret and _is_repetition(secret):
        problems.append("is a repeated pattern")
    if secret and _estimated_entropy_bits(secret) < _MIN_PRODUCTION_SECRET_ENTROPY_BITS:
        problems.append("has too little entropy")
    return problems


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    All fields are typed and validated by Pydantic v2.
    Add new settings as class attributes; they are automatically
    pulled from .env or the process environment.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Ignore unknown env vars (safe for multi-module .env)
        hide_input_in_errors=True,  # Never echo raw values (e.g. JWT_SECRET_KEY) in validation errors
    )

    # ─── Application ─────────────────────────────────────────────────────────
    app_name: str = Field(default="TrafficVision AI", description="Human-readable app name")
    app_version: str = Field(default="1.4.0", description="Semantic version string")
    app_env: Literal["development", "staging", "production"] = Field(default="development")
    debug: bool = Field(default=False, description="Enable debug mode (never True in prod)")

    # ─── API ─────────────────────────────────────────────────────────────────
    api_v1_prefix: str = Field(default="/api/v1", description="URL prefix for v1 API routes")

    # ─── Database ────────────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/trafficvision",
        description="Async PostgreSQL connection string (asyncpg driver)",
    )

    # ─── JWT ─────────────────────────────────────────────────────────────────
    jwt_secret_key: str = Field(
        ...,
        min_length=32,
        description="Secret key for signing JWTs. Must be at least 32 chars.",
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    jwt_access_token_expire_minutes: int = Field(
        default=30,
        gt=0,
        description="Number of minutes before an access token expires",
    )

    # ─── CORS ────────────────────────────────────────────────────────────────
    allowed_origins: str = Field(
        default="http://localhost:3000",
        description="Comma-separated list of allowed CORS origins",
    )

    # ─── Traffic Ingestion ───────────────────────────────────────────────────
    traffic_ingestion_enabled: bool = Field(
        default=False,
        description="Enable background traffic simulation/ingestion. Never True in production by default.",
    )
    traffic_provider: Literal["simulation", "tomtom"] = Field(
        default="simulation",
        description=(
            "Traffic data source for background ingestion: 'simulation' (demo random walk) or "
            "'tomtom' (TomTom Traffic API flow data; needs TOMTOM_API_KEY). Any other value is "
            "rejected at startup instead of being silently ignored."
        ),
    )
    tomtom_api_key: SecretStr = Field(
        default=SecretStr(""),
        description="TomTom Traffic API key. Secret: set it in the environment, never commit it.",
    )
    tomtom_base_url: str = Field(default="https://api.tomtom.com")
    tomtom_min_confidence: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        description="Skip a segment for a tick when TomTom's confidence in its speed is below this.",
    )
    tomtom_max_concurrency: int = Field(default=4, ge=1, le=20)
    traffic_simulation_interval_seconds: int = Field(
        default=15,
        gt=0,
        description="Interval in seconds between traffic ingestion ticks",
    )
    route_contiguity_max_gap_km: float | None = Field(
        default=None,
        gt=0,
        description=(
            "If set, a segment added to a route must start within this straight-line distance of the "
            "previous segment's end (and end near the next one's start). Off by default because existing "
            "routes may use approximate geometry (AUDIT-024)."
        ),
    )

    # ── Forecasting (AUDIT-005/006/030) ─────────────────────────────────────
    forecast_max_reading_age_minutes: int = Field(
        default=15,
        gt=0,
        description="Forecasts require a reading at most this old and data in each of the last 12 five-minute intervals.",
    )
    traffic_local_utc_offset_minutes: int = Field(
        default=330,
        ge=-720,
        le=840,
        description=(
            "UTC offset of the monitored corridor (default 330 = IST, UTC+05:30; no DST). Calendar features "
            "(hour of day, rush hour, weekday) are computed in this local time, as in training."
        ),
    )
    ml_models_required: bool | None = Field(
        default=None,
        description=(
            "If true, the app refuses to start when ML artifacts fail to load and readiness reports 503 "
            "without them. Unset = true in production, false elsewhere."
        ),
    )

    # ── Rate limiting (AUDIT-015) ─────────────────────────────────────────────
    rate_limit_enabled: bool = Field(
        default=True,
        description="Database-backed limits on login, registration and password changes.",
    )
    rate_limit_trusted_proxy_hops: int = Field(
        default=0,
        ge=0,
        le=5,
        description=(
            "Number of reverse proxies in front of the API whose X-Forwarded-For entries are trusted "
            "for client-IP rate limits. 0 = use the TCP peer address. Behind one load balancer "
            "(Render, Heroku, ECS ALB) set 1; otherwise every client shares the proxy's address."
        ),
    )
    rate_limit_login_ip_limit: int = Field(default=30, gt=0, description="Login attempts per client IP per window.")
    rate_limit_login_ip_window_seconds: int = Field(default=300, gt=0)
    rate_limit_login_email_failures: int = Field(
        default=10, gt=0, description="Failed logins per (email, client IP) per window."
    )
    rate_limit_login_email_global_failures: int = Field(
        default=50, gt=0, description="Failed logins per email across all client IPs per window."
    )
    rate_limit_login_email_window_seconds: int = Field(default=900, gt=0)
    rate_limit_register_ip_limit: int = Field(default=10, gt=0, description="Registrations per client IP per window.")
    rate_limit_register_ip_window_seconds: int = Field(default=3600, gt=0)
    rate_limit_password_change_failures: int = Field(
        default=5, gt=0, description="Wrong current-password attempts per user per window."
    )
    rate_limit_password_change_window_seconds: int = Field(default=900, gt=0)

    alert_evaluation_max_reading_age_minutes: int = Field(
        default=60,
        gt=0,
        description=(
            "Manually submitted readings older than this (or older than the segment's newest "
            "reading) are stored but do not change live alert state."
        ),
    )
    traffic_ingestion_embedded: bool = Field(
        default=True,
        description=(
            "Run the ingestion runner inside each web worker (lease-guarded: only one "
            "process ingests). Set false when a dedicated worker "
            "(python -m app.workers.ingestion_worker) is deployed."
        ),
    )
    traffic_ingestion_lease_ttl_seconds: int | None = Field(
        default=None,
        gt=0,
        description="Ingestion lease TTL. Default: max(60, 4 x heartbeat), where heartbeat = min(interval, 15 s). Must exceed the heartbeat.",
    )

    # ─── API documentation ───────────────────────────────────────────────────
    api_docs_enabled: bool | None = Field(
        default=None,
        description=(
            "Serve /docs, /redoc and the OpenAPI schema. Unset = enabled outside "
            "production, disabled in production. Set explicitly to override."
        ),
    )

    # ─── Logging ─────────────────────────────────────────────────────────────
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Logging verbosity level",
    )

    # ─── Analytics (Milestone 3) ─────────────────────────────────────────────
    trend_increasing_threshold_percent: float = Field(
        default=5.0,
        ge=0.0,
        description="Percentage threshold above which a trend is considered INCREASING.",
    )
    trend_decreasing_threshold_percent: float = Field(
        default=-5.0,
        le=0.0,
        description="Percentage threshold below which a trend is considered DECREASING.",
    )

    # ─── Maps / Routing (Milestone 2) ─────────────────────────────────────────
    maps_provider_url: str = Field(
        default="http://router.project-osrm.org",
        description="Base URL for the external routing/maps provider (OSRM).",
    )
    maps_api_key: str = Field(
        default="",
        description="API key for the maps provider. Empty string = no key (OSRM public server).",
    )
    maps_routing_enabled: bool = Field(
        default=False,
        description=(
            "AUDIT-021: when true, route travel-time estimates use the maps provider's free-flow "
            "duration for segments without a live reading (cached per segment geometry), falling "
            "back to length / speed limit on any provider error. Off by default: enabling it sends "
            "segment coordinates to MAPS_PROVIDER_URL (the public OSRM demo server is rate-limited "
            "and not meant for production; host your own OSRM or use a licensed provider)."
        ),
    )
    maps_cache_ttl_seconds: int = Field(default=86_400, gt=0)

    @field_validator("database_url", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        """Accept a database URL as hosting providers hand it out."""
        return normalize_database_url(v)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: str) -> str:
        """Validate and strip comma-separated origins string."""
        if not isinstance(v, str):
            raise ValueError("allowed_origins must be a string")
        return v.strip()

    @model_validator(mode="after")
    def validate_ingestion_lease(self) -> "Settings":
        # The runner renews the lease every min(interval, 15 s) (heartbeat), so the
        # TTL only has to outlast one heartbeat, not a whole polling interval.
        heartbeat = min(self.traffic_simulation_interval_seconds, LEASE_HEARTBEAT_SECONDS)
        if (
            self.traffic_ingestion_lease_ttl_seconds is not None
            and self.traffic_ingestion_lease_ttl_seconds <= heartbeat
        ):
            raise ValueError(
                f"TRAFFIC_INGESTION_LEASE_TTL_SECONDS must be greater than the lease heartbeat "
                f"({heartbeat:g} s: the smaller of TRAFFIC_SIMULATION_INTERVAL_SECONDS and {LEASE_HEARTBEAT_SECONDS} s)"
            )
        return self

    @model_validator(mode="after")
    def validate_tomtom_provider(self) -> "Settings":
        if self.traffic_provider != "tomtom":
            return self
        if not self.tomtom_api_key.get_secret_value():
            raise ValueError("TRAFFIC_PROVIDER=tomtom requires TOMTOM_API_KEY")
        # Each tick makes one request per active segment; a simulator-style 15 s
        # interval would exhaust a daily API quota within hours.
        if self.traffic_simulation_interval_seconds < MIN_TOMTOM_INTERVAL_SECONDS:
            raise ValueError(
                f"TRAFFIC_PROVIDER=tomtom needs TRAFFIC_SIMULATION_INTERVAL_SECONDS >= "
                f"{MIN_TOMTOM_INTERVAL_SECONDS} (300 recommended: one request per segment per tick)"
            )
        return self

    @model_validator(mode="after")
    def enforce_production_security(self) -> "Settings":
        """Fail fast when a production deployment uses insecure configuration."""
        if self.app_env != "production":
            return self

        problems = [f"JWT_SECRET_KEY {reason}" for reason in jwt_secret_problems(self.jwt_secret_key)]
        if "*" in self.cors_origins_list:
            problems.append("ALLOWED_ORIGINS must list explicit origins, not '*'")
        if problems:
            raise InsecureConfigurationError(
                "Refusing to start with APP_ENV=production: "
                + "; ".join(problems)
                + ". Generate a secret with: "
                'python -c "import secrets; print(secrets.token_urlsafe(64))"'
            )
        return self

    @property
    def ml_models_are_required(self) -> bool:
        if self.ml_models_required is not None:
            return self.ml_models_required
        return self.is_production

    @property
    def ingestion_lease_ttl_seconds(self) -> int:
        if self.traffic_ingestion_lease_ttl_seconds is not None:
            return self.traffic_ingestion_lease_ttl_seconds
        return max(60, 4 * min(self.traffic_simulation_interval_seconds, LEASE_HEARTBEAT_SECONDS))

    @property
    def docs_enabled(self) -> bool:
        """Whether interactive API docs and the OpenAPI schema are served."""
        if self.api_docs_enabled is not None:
            return self.api_docs_enabled
        return not self.is_production

    @property
    def sql_echo_enabled(self) -> bool:
        """SQL statement echo: only with DEBUG and never in production."""
        return self.debug and not self.is_production

    @property
    def cors_origins_list(self) -> list[str]:
        """Return CORS origins as a Python list."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        """True when running in production environment."""
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        """True when running in development environment."""
        return self.app_env == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return a cached singleton Settings instance.

    Using lru_cache ensures the .env file is read only once
    and the same Settings object is reused across the application.

    Usage:
        from app.core.config import get_settings
        settings = get_settings()
    """
    return Settings()


# Module-level singleton for convenience imports
settings: Settings = get_settings()
