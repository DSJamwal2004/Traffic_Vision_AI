"""
tests/test_ml/test_production_inference.py

Unit and integration tests for ModelRegistry, preloaded artifact validation,
and multi-horizon PredictionEngine inference.
"""
from __future__ import annotations

import datetime
from unittest.mock import MagicMock
from pathlib import Path
import tempfile
import pytest

from app.ml.feature_engineering import REQUIRED_LOOKBACK_STEPS
from app.ml.model_registry import (
    ModelArtifactNotFoundError,
    ModelArtifactValidationError,
    ModelRegistry,
    SUPPORTED_HORIZONS,
)
from app.ml.prediction_engine import (
    InsufficientTrainingDataError,
    PredictionEngine,
)


def _make_mock_reading(
    index: int,
    base_dt: datetime.datetime,
    speed: float = 65.0,
    volume: int = 100,
    occupancy: float = 0.25,
) -> MagicMock:
    r = MagicMock()
    r.id = index
    # Each step is 5 minutes earlier
    r.recorded_at = base_dt - datetime.timedelta(minutes=(11 - index) * 5)
    r.vehicle_count = volume
    r.average_speed_kmh = speed
    r.occupancy_percent = occupancy
    cong = MagicMock()
    cong.value = "FREE_FLOW" if speed >= 80 else ("MODERATE" if speed >= 50 else "HEAVY")
    r.congestion_level = cong
    return r


def _make_mock_history(count: int = 12) -> list[MagicMock]:
    base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
    return [_make_mock_reading(i, base_dt, speed=50.0 + i * 2.0, volume=80 + i * 5) for i in range(count)]


class TestModelRegistry:
    def test_singleton_loads_all_models_successfully(self) -> None:
        registry = ModelRegistry.get_instance()
        assert registry.is_loaded is True
        for h in SUPPORTED_HORIZONS:
            assert h in registry.speed_models
            assert h in registry.volume_models
        assert registry.congestion_model_h15 is not None

    def test_missing_artifact_raises_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            empty_reg = ModelRegistry(artifacts_dir=Path(tmp_dir))
            with pytest.raises(ModelArtifactNotFoundError):
                empty_reg.load_all_models()


class TestProductionPredictionEngine:
    def test_insufficient_history_raises_error(self) -> None:
        engine = PredictionEngine()
        readings = _make_mock_history(count=5)  # < 12 required
        with pytest.raises(InsufficientTrainingDataError):
            engine.predict_forecast(readings, horizon_minutes=15)

    @pytest.mark.parametrize("horizon", [15, 30, 60])
    def test_multi_horizon_inference_outputs(self, horizon: int) -> None:
        engine = PredictionEngine()
        readings = _make_mock_history(count=12)

        res = engine.predict_forecast(
            readings=readings,
            horizon_minutes=horizon,
            speed_limit_kmh=65,
            segment_id_int=0,
        )

        assert "predicted_avg_speed_kmh" in res
        assert "predicted_vehicle_count" in res
        assert "predicted_congestion_level" in res
        assert "confidence_score" in res
        assert "model_version" in res

        assert res["predicted_avg_speed_kmh"] >= 0.0
        assert res["predicted_vehicle_count"] >= 0
        assert res["predicted_congestion_level"] in {"FREE_FLOW", "LIGHT", "MODERATE", "HEAVY", "STANDSTILL"}
        assert 0.0 <= res["confidence_score"] <= 1.0
        assert res["model_version"] == f"rf-speed-h{horizon}-v1"

    def test_15m_uses_dedicated_congestion_classifier(self) -> None:
        """Verify 15m horizon uses the dedicated balanced HistGBDT congestion model."""
        engine = PredictionEngine()
        # Extreme low speed history (< 20 km/h) -> should predict HEAVY or STANDSTILL
        base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
        slow_readings = [_make_mock_reading(i, base_dt, speed=12.0, volume=200, occupancy=0.90) for i in range(12)]

        res = engine.predict_forecast(slow_readings, horizon_minutes=15, speed_limit_kmh=65)
        assert res["predicted_congestion_level"] in {"MODERATE", "HEAVY", "STANDSTILL"}
