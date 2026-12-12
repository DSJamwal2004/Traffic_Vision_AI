"""
tests/test_health/test_model_readiness.py

AUDIT-030: a failed model load never publishes a half-initialised registry,
readiness reports model status, and required-but-missing models make the
instance unready.
"""
import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.ml.model_registry import ModelArtifactNotFoundError, ModelRegistry


@pytest.fixture(autouse=True)
def _isolated_registry(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(ModelRegistry, "_instance", None)
    monkeypatch.setattr(ModelRegistry, "_last_error", None)
    monkeypatch.setattr(ModelRegistry, "_last_failure_at", 0.0)
    yield


def test_failed_load_does_not_publish_partial_registry(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    calls = {"n": 0}

    def half_load(self) -> None:
        calls["n"] += 1
        self.speed_models[15] = object()  # partially loaded ...
        raise ModelArtifactNotFoundError("volume_model_h15_v1.joblib missing")  # ... then fails

    monkeypatch.setattr(ModelRegistry, "load_all_models", half_load)
    with pytest.raises(ModelArtifactNotFoundError):
        ModelRegistry.get_instance(artifacts_dir=tmp_path)
    # Within the back-off window the failure is reported without re-reading artifacts.
    from app.ml.model_registry import ModelArtifactValidationError

    with pytest.raises(ModelArtifactValidationError):
        ModelRegistry.get_instance(artifacts_dir=tmp_path)
    assert calls["n"] == 1
    monkeypatch.setattr(ModelRegistry, "_last_failure_at", 0.0)  # back-off elapsed: retried
    with pytest.raises(ModelArtifactNotFoundError):
        ModelRegistry.get_instance(artifacts_dir=tmp_path)
    assert ModelRegistry._instance is None and calls["n"] == 2
    status = ModelRegistry.status()
    assert status["loaded"] is False and "volume_model_h15_v1" in status["error"]


async def test_readiness_is_503_when_required_models_are_missing(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "ml_models_required", True)
    resp = await client.get("/api/v1/health/ready")
    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "unready" and body["database"] == "connected"
    assert body["models"]["loaded"] is False
    assert "error" not in body["models"]  # no file paths or internals exposed


async def test_readiness_is_200_when_models_are_optional(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "ml_models_required", False)
    resp = await client.get("/api/v1/health/ready")
    assert resp.status_code == 200 and resp.json()["models"]["loaded"] is False


async def test_readiness_reports_loaded_models(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    registry = ModelRegistry.__new__(ModelRegistry)
    registry.speed_models = {15: object(), 30: object(), 60: object()}
    registry.volume_models = {}
    registry.model_cards = {"speed_model_h15_v1": {"model_version": "v1", "dataset_name": "pems08_canonical"}}
    registry._is_loaded = True
    monkeypatch.setattr(ModelRegistry, "_instance", registry)
    monkeypatch.setattr(settings, "ml_models_required", True)
    resp = await client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    models = resp.json()["models"]
    assert models["loaded"] is True and models["horizons"] == [15, 30, 60]
    assert models["artifacts"] == ["speed_model_h15_v1"]
    assert models["training_datasets"] == ["pems08_canonical"]


def test_models_required_defaults_to_production_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ml_models_required", None)
    monkeypatch.setattr(settings, "app_env", "development")
    assert settings.ml_models_are_required is False


async def test_readiness_reports_ingestion_ownership(
    client: AsyncClient, test_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import UTC, datetime, timedelta

    from app.models.job_lease import BackgroundJobLease
    from app.services.ingestion_runner import INGESTION_JOB_NAME

    monkeypatch.setattr(settings, "ml_models_required", False)
    monkeypatch.setattr(settings, "traffic_ingestion_enabled", False)
    assert (await client.get("/api/v1/health/ready")).json()["ingestion"] == {"enabled": False}

    monkeypatch.setattr(settings, "traffic_ingestion_enabled", True)
    assert (await client.get("/api/v1/health/ready")).json()["ingestion"] == {"enabled": True, "owner_active": False}

    test_db.add(BackgroundJobLease(job_name=INGESTION_JOB_NAME, owner_id="host:1:abc",
                                   acquired_at=datetime.now(UTC), expires_at=datetime.now(UTC) + timedelta(seconds=60)))
    await test_db.commit()
    test_db.expunge_all()  # force a fresh load (SQLite returns a naive expires_at)
    body = (await client.get("/api/v1/health/ready")).json()
    assert body["ingestion"] == {"enabled": True, "owner_active": True}
    assert "host:1:abc" not in str(body)  # owner identity is not exposed


async def test_ingestion_status_failure_does_not_make_instance_unready(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.repositories.job_lease_repository import JobLeaseRepository

    async def boom(self, name):  # noqa: ANN001
        raise RuntimeError("relation background_job_leases does not exist")

    monkeypatch.setattr(settings, "ml_models_required", False)
    monkeypatch.setattr(settings, "traffic_ingestion_enabled", True)
    monkeypatch.setattr(JobLeaseRepository, "get", boom)
    resp = await client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["database"] == "connected"
    assert body["ingestion"] == {"enabled": True, "owner_active": None}
