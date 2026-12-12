"""
tests/core/test_security_config.py

AUDIT-015 (Phase 0 scope): production configuration guards.
"""
import logging
import secrets

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

import app.core.database as database_module
import app.core.logging as logging_module
import app.core.middleware as middleware_module
import app.main as main_module
from app.core.config import InsecureConfigurationError, Settings, jwt_secret_problems

DOCUMENTED_PLACEHOLDER = "CHANGE_ME_use_a_long_random_secret_key_at_least_64_chars"
STRONG_SECRET = secrets.token_urlsafe(64)


def _settings(**overrides) -> Settings:
    values = {
        "jwt_secret_key": STRONG_SECRET,
        "app_env": "development",
        "database_url": "sqlite+aiosqlite:///:memory:",
        "allowed_origins": "https://frontend.example.test",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


# ── JWT secret validation ─────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "secret",
    [
        DOCUMENTED_PLACEHOLDER,
        "ci_secret_key_for_testing_purposes_only_min_32_characters",
        "a" * 64,
        "abcdefghij" * 7,
        "<secure-random-secret>-padded-to-be-long-enough-xxxxxxxxxxx",
        "my-default-production-secret-value-for-the-traffic-app",
    ],
)
def test_production_rejects_placeholder_and_weak_secrets(secret: str) -> None:
    with pytest.raises(InsecureConfigurationError) as excinfo:
        _settings(app_env="production", jwt_secret_key=secret)
    message = str(excinfo.value)
    assert secret not in message
    assert "JWT_SECRET_KEY" in message
    assert "secrets.token_urlsafe" in message


def test_production_accepts_generated_secret() -> None:
    settings = _settings(app_env="production", jwt_secret_key=STRONG_SECRET)
    assert settings.is_production
    assert jwt_secret_problems(STRONG_SECRET) == []
    assert jwt_secret_problems(secrets.token_hex(64)) == []


@pytest.mark.parametrize("env", ["development", "staging"])
def test_non_production_keeps_existing_behaviour(env: str) -> None:
    settings = _settings(app_env=env, jwt_secret_key=DOCUMENTED_PLACEHOLDER)
    assert settings.jwt_secret_key == DOCUMENTED_PLACEHOLDER


def test_short_secret_error_does_not_echo_value() -> None:
    short = "tooShortSecret123"
    with pytest.raises(ValidationError) as excinfo:
        _settings(jwt_secret_key=short)
    assert short not in str(excinfo.value)


def test_production_rejects_wildcard_cors_origin() -> None:
    with pytest.raises(InsecureConfigurationError) as excinfo:
        _settings(app_env="production", allowed_origins="*")
    assert "ALLOWED_ORIGINS" in str(excinfo.value)


# ── API documentation exposure ────────────────────────────────────────────────

async def _get(app: FastAPI, path: str) -> int:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        return (await client.get(path)).status_code


async def test_docs_disabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main_module, "settings", _settings(app_env="production"))
    app = main_module.create_application()
    assert await _get(app, "/docs") == 404
    assert await _get(app, "/redoc") == 404
    assert await _get(app, "/api/v1/openapi.json") == 404
    # The API itself is unaffected.
    assert await _get(app, "/api/v1/health/live") == 200


async def test_docs_available_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main_module, "settings", _settings(app_env="development"))
    app = main_module.create_application()
    assert await _get(app, "/docs") == 200
    assert await _get(app, "/api/v1/openapi.json") == 200


async def test_docs_can_be_enabled_explicitly_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main_module, "settings", _settings(app_env="production", api_docs_enabled=True))
    app = main_module.create_application()
    assert await _get(app, "/api/v1/openapi.json") == 200


# ── SQL echo ─────────────────────────────────────────────────────────────────

def test_sql_echo_never_enabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    prod = _settings(app_env="production", debug=True)
    assert prod.sql_echo_enabled is False
    monkeypatch.setattr(database_module, "settings", prod)
    assert database_module._create_engine().echo is False


def test_sql_echo_follows_debug_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    dev = _settings(app_env="development", debug=True)
    assert dev.sql_echo_enabled is True
    monkeypatch.setattr(database_module, "settings", dev)
    assert database_module._create_engine().echo is True


def test_sqlalchemy_logger_silenced_in_production_even_with_debug(monkeypatch: pytest.MonkeyPatch) -> None:
    engine_logger = logging.getLogger("sqlalchemy.engine")
    root = logging.getLogger()
    saved_level, saved_handlers, saved_root_level = engine_logger.level, list(root.handlers), root.level
    try:
        engine_logger.setLevel(logging.NOTSET)
        monkeypatch.setattr(logging_module, "settings", _settings(app_env="production", debug=True, log_level="DEBUG"))
        logging_module.setup_logging()
        assert engine_logger.level == logging.WARNING
    finally:
        engine_logger.setLevel(saved_level)
        root.handlers[:] = saved_handlers
        root.setLevel(saved_root_level)


# ── CORS ─────────────────────────────────────────────────────────────────────

def _cors_app(monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    monkeypatch.setattr(
        middleware_module, "settings", _settings(allowed_origins="https://frontend.example.test")
    )
    app = FastAPI()

    @app.get("/ping")
    async def ping() -> dict:
        return {"ok": True}

    middleware_module.register_middleware(app)
    return app


async def test_cors_allows_only_configured_origin_without_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _cors_app(monkeypatch)
    preflight_headers = {"Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        allowed = await client.options("/ping", headers={"Origin": "https://frontend.example.test", **preflight_headers})
        assert allowed.headers.get("access-control-allow-origin") == "https://frontend.example.test"
        assert "access-control-allow-credentials" not in allowed.headers
        assert "authorization" in allowed.headers.get("access-control-allow-headers", "").lower()

        denied = await client.options("/ping", headers={"Origin": "https://evil.example.test", **preflight_headers})
        assert "access-control-allow-origin" not in denied.headers

        simple = await client.get("/ping", headers={"Origin": "https://evil.example.test"})
        assert "access-control-allow-origin" not in simple.headers


def test_unknown_traffic_provider_is_rejected() -> None:
    """Discrepancy fix: TRAFFIC_PROVIDER was documented as a selector but ignored."""
    import pytest
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(traffic_provider="external", jwt_secret_key="k" * 8 + "Zx9!q2Lm#Pv7Rt4Ws1Yb6Nc3")
