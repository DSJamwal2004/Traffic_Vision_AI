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
        # The 15-minute classifier is optional since AUDIT-007 (congestion comes from the
        # speed/limit ratio); when it loads, its card is recorded, otherwise it is absent.
        assert (registry.congestion_model_h15 is not None) == ("congestion_model_h15_v1" in registry.model_cards)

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

    def test_congestion_level_is_consistent_with_predicted_speed_at_every_horizon(self) -> None:
        """AUDIT-007 (replaces the former 15-minute-classifier test): one taxonomy,
        the speed/limit ratio, for every horizon. The old classifier could report
        HEAVY next to a predicted speed that the ratio rule calls LIGHT."""
        from app.ml.feature_engineering import classify_congestion

        engine = PredictionEngine()
        base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
        for speed in (12.0, 45.0, 90.0):
            history = [_make_mock_reading(i, base_dt, speed=speed, volume=200, occupancy=0.9) for i in range(12)]
            for horizon in (15, 30, 60):
                res = engine.predict_forecast(history, horizon_minutes=horizon, speed_limit_kmh=65)
                assert res["predicted_congestion_level"] == classify_congestion(res["predicted_avg_speed_kmh"], 65)

    @pytest.mark.parametrize("limit,speed", [(40, 36.0), (50, 44.0), (60, 54.0), (80, 72.0)])
    def test_forecasts_respect_the_road_speed_scale(self, limit: int, speed: float) -> None:
        """Steady free-flowing traffic on an urban road stays near its own speed.
        Before speed-limit normalisation the freeway-trained models read a 40 km/h
        road as a jammed freeway and forecast ~60-85 km/h at every horizon."""
        engine = PredictionEngine()
        base_dt = datetime.datetime(2024, 1, 16, 9, 0, 0, tzinfo=datetime.timezone.utc)
        history = [
            _make_mock_reading(i, base_dt, speed=speed, volume=limit * 4, occupancy=25.0) for i in range(12)
        ]
        for horizon in (15, 30, 60):
            predicted = engine.predict_forecast(history, horizon_minutes=horizon, speed_limit_kmh=limit)[
                "predicted_avg_speed_kmh"
            ]
            assert predicted <= limit * 1.1, (horizon, predicted)
            assert abs(predicted - speed) <= 0.25 * limit, (horizon, predicted)

    def test_confidence_varies_with_input(self) -> None:
        """AUDIT-008: confidence is per prediction (tree agreement), not a per-horizon
        constant. Freeway-like inputs (the training domain) agree more than slow urban ones."""
        engine = PredictionEngine()
        base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
        slow = [_make_mock_reading(i, base_dt, speed=12.0, volume=200, occupancy=0.9) for i in range(12)]
        fast = [_make_mock_reading(i, base_dt, speed=100.0, volume=200, occupancy=0.05) for i in range(12)]
        c_slow = engine.predict_forecast(slow, horizon_minutes=15, speed_limit_kmh=65)["confidence_score"]
        c_fast = engine.predict_forecast(fast, horizon_minutes=15, speed_limit_kmh=65)["confidence_score"]
        assert 0.0 <= c_slow < c_fast <= 1.0

    def test_dense_readings_are_resampled_to_five_minute_steps(self) -> None:
        """AUDIT-005: 240 readings at 15 s produce the same features as their 5-minute averages."""
        from app.ml.feature_engineering import build_runtime_features_from_readings

        base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
        dense, coarse = [], []
        for step in range(12):
            speed, volume = 30.0 + 3 * step, 100 + 10 * step
            for k in range(-9, 10):  # 19 readings, 15 s apart, around each 5-minute step
                r = _make_mock_reading(step, base_dt, speed=speed, volume=volume)
                r.recorded_at = base_dt - datetime.timedelta(minutes=(11 - step) * 5, seconds=15 * k)
                if r.recorded_at <= base_dt:
                    dense.append(r)
            coarse.append(_make_mock_reading(step, base_dt, speed=speed, volume=volume))
        import numpy as np
        np.testing.assert_allclose(build_runtime_features_from_readings(dense),
                                   build_runtime_features_from_readings(coarse))

    def test_clock_jitter_is_tolerated(self) -> None:
        """Review finding M1: a 5-minute feed whose timestamps jitter (here up to
        +/- 2 minutes) must not be refused."""
        import random

        from app.ml.feature_engineering import build_runtime_features_from_readings

        rng = random.Random(3)
        base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
        for _ in range(200):
            history = _make_mock_history(12)
            for i, r in enumerate(history[:-1]):  # the newest reading is the reference
                r.recorded_at = base_dt - datetime.timedelta(minutes=(11 - i) * 5, seconds=rng.uniform(-120, 120))
            build_runtime_features_from_readings(history)  # must not raise

    def test_short_interior_gaps_are_interpolated(self) -> None:
        import numpy as np

        from app.ml.feature_engineering import (
            InsufficientRecentDataError,
            resample_readings_to_window,
        )

        base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
        history = [_make_mock_reading(i, base_dt, speed=10.0 * (i + 1)) for i in range(12)]
        two_missing = [r for i, r in enumerate(history) if i not in (4, 7)]
        window, _ = resample_readings_to_window(two_missing, now=base_dt, max_staleness_minutes=15)
        np.testing.assert_allclose(window[[4, 7], 2], [50.0, 80.0])  # linear between neighbours
        three_missing = [r for i, r in enumerate(history) if i not in (3, 4, 7)]
        with pytest.raises(InsufficientRecentDataError):
            resample_readings_to_window(three_missing, now=base_dt, max_staleness_minutes=15)
        no_oldest = history[1:]
        with pytest.raises(InsufficientRecentDataError):
            resample_readings_to_window(no_oldest, now=base_dt, max_staleness_minutes=15)

    def test_gaps_in_the_lookback_are_rejected(self) -> None:
        from app.ml.feature_engineering import InsufficientRecentDataError, build_runtime_features_from_readings

        base_dt = datetime.datetime(2024, 1, 15, 14, 0, 0, tzinfo=datetime.timezone.utc)
        gappy = _make_mock_history(12)
        for i, r in enumerate(gappy):  # one reading per day: a "3-day gap" style window
            r.recorded_at = base_dt - datetime.timedelta(days=11 - i)
        with pytest.raises(InsufficientRecentDataError):
            build_runtime_features_from_readings(gappy)

    def test_calendar_features_use_local_time(self) -> None:
        """AUDIT-006: 03:00 UTC is 08:30 in Pune (UTC+05:30), a weekday morning rush hour."""
        from app.ml.feature_engineering import build_runtime_features_from_readings

        base_dt = datetime.datetime(2024, 1, 15, 3, 0, 0, tzinfo=datetime.timezone.utc)  # Monday
        history = [_make_mock_reading(i, base_dt) for i in range(12)]
        utc = build_runtime_features_from_readings(history)[0]
        ist = build_runtime_features_from_readings(history, local_utc_offset_minutes=330)[0]
        # Calendar block is the last 8 features: [hour, dow, is_weekend, is_rush_hour, ...]
        assert (utc[-8], utc[-5]) == (3.0, 0.0)
        assert (ist[-8], ist[-5]) == (8.0, 1.0)


def test_simulated_readings_use_the_forecast_taxonomy() -> None:
    """AUDIT-007: live (simulated) readings are labelled with the same speed/limit
    ratio rule as forecasts, not a separate density scale."""
    import random
    import uuid
    from unittest.mock import MagicMock

    from app.ml.feature_engineering import classify_congestion
    from app.services.traffic_provider import SimulatedTrafficProvider

    random.seed(7)
    provider = SimulatedTrafficProvider(MagicMock())
    provider._initialized = True
    for limit, volume in ((50, 1200), (80, 200), (60, 700)):
        provider._state[uuid.uuid4()] = {"base_capacity": 600, "speed_limit": limit,
                                         "current_volume": volume, "current_speed": limit * 0.5}
    import asyncio
    for _ in range(5):
        for r in asyncio.run(provider.get_current_readings()):
            limit = provider._state[r.segment_id]["speed_limit"]
            assert r.congestion_level.value == classify_congestion(r.average_speed_kmh, limit)
