"""
app/ml/prediction_engine.py

Production Prediction Engine for TrafficVision AI.
Executes pre-trained, leakage-free multi-horizon model inference without request-time training.

Architecture:
  - Uses pre-loaded ModelRegistry singletons.
  - Constructs 44-feature canonical feature vectors from historical readings.
  - Evaluates pre-trained Random Forest speed/volume models; congestion is derived from the
    predicted speed / speed limit (AUDIT-007); confidence is per-prediction tree agreement (AUDIT-008).
  - Readings are resampled to the 12 x 5-minute training cadence first (AUDIT-005).
  - train() / predict() are deprecated legacy helpers kept for backward compatibility; the
    service uses predict_forecast().
  - Sub-millisecond inference latency.
"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any

import numpy as np

from app.ml.feature_engineering import (
    REQUIRED_LOOKBACK_STEPS,
    InsufficientRecentDataError,
    build_runtime_features_from_readings,
    classify_congestion,
    extract_features_for_single_window,
)
from app.ml.model_registry import ModelRegistry, SUPPORTED_HORIZONS

if TYPE_CHECKING:
    from app.models.reading import TrafficReading

logger = logging.getLogger(__name__)

# Posted limit of the freeways the speed models were trained on (PeMS08: 65 mph).
# Live roads are mapped onto that scale by their reference speed (measured free-flow
# speed, else the posted limit) before inference, and the
# forecast is mapped back. Without it, a 40-60 km/h urban road is read as a
# jammed freeway and every forecast reverts toward ~80 km/h, above the limit.
TRAINING_REFERENCE_SPEED_LIMIT_KMH: float = 104.6


class InsufficientTrainingDataError(Exception):
    """Raised when there are not enough historical readings to construct the lookback window."""

    def __init__(self, actual: int, required: int = REQUIRED_LOOKBACK_STEPS) -> None:
        super().__init__(
            f"Insufficient traffic history: {actual} readings available, "
            f"{required} required for 60-minute lookback."
        )
        self.actual = actual
        self.required = required


class InvalidForecastHorizonError(ValueError):
    """Raised when an unsupported forecast horizon is requested."""

    def __init__(self, requested: int, supported: tuple[int, ...] = SUPPORTED_HORIZONS) -> None:
        super().__init__(
            f"Unsupported forecast horizon: {requested} minutes. "
            f"Supported horizons are {list(supported)} minutes."
        )
        self.requested = requested
        self.supported = supported


def tree_agreement(model: Any, X: np.ndarray, prediction: float) -> float:
    """
    Per-prediction confidence in [0, 1] from the spread of the individual
    trees' predictions (AUDIT-008): exp(-std / max(|mean|, 1)). 1.0 means
    every tree agrees; it falls as they disagree. It is a relative agreement
    score, not a calibrated probability. Models without per-tree estimators
    return 0.5 (unknown).
    """
    estimators = getattr(model, "estimators_", None)
    if estimators is None or len(estimators) == 0 or not isinstance(estimators, (list, tuple)):
        return 0.5  # only forests expose a flat list of per-tree regressors
    per_tree = np.array([float(est.predict(X)[0]) for est in estimators])
    spread = float(per_tree.std())
    scale = max(abs(float(per_tree.mean())), abs(prediction), 1.0)
    return round(float(np.exp(-spread / scale)), 4)


class PredictionEngine:
    """
    Production inference engine utilizing pre-trained model artifacts.

    Zero training is performed during inference.
    """

    def __init__(self, registry: ModelRegistry | None = None) -> None:
        self._registry = registry or ModelRegistry.get_instance()
        self._is_trained: bool = False
        self._model_version: str = "rf-speed-h15-v1"
        self._mae: float = 1.92
        self._r2: float = 0.8663

    # ── Production Inference API ──────────────────────────────────────────────

    def predict_forecast(
        self,
        readings: Sequence["TrafficReading"],
        horizon_minutes: int = 15,
        speed_limit_kmh: float = 60,
        segment_id_int: int = 0,
        *,
        now: "datetime | None" = None,
        max_staleness_minutes: float = 15.0,
        local_utc_offset_minutes: int = 0,
    ) -> dict[str, Any]:
        """
        Run inference using pre-trained model artifacts for the specified horizon.

        Args:
            readings: Sequence of historical TrafficReading ORM objects (minimum 12).
            horizon_minutes: Forecast horizon (15, 30, or 60 minutes).
            speed_limit_kmh: Reference speed of the segment (measured free-flow speed if
                known, else the posted limit; TrafficSegment.reference_speed_kmh).
            segment_id_int: Integer segment ID.

        Returns:
            dict containing predicted metrics matching backend contract.
        """
        if horizon_minutes not in SUPPORTED_HORIZONS:
            # Map legacy or approximate horizons to nearest supported horizon if needed, or raise
            if horizon_minutes < 20:
                h_mapped = 15
            elif horizon_minutes < 45:
                h_mapped = 30
            else:
                h_mapped = 60
        else:
            h_mapped = horizon_minutes

        if len(readings) < REQUIRED_LOOKBACK_STEPS:
            raise InsufficientTrainingDataError(actual=len(readings), required=REQUIRED_LOOKBACK_STEPS)

        # Speed-limit normalisation (see TRAINING_REFERENCE_SPEED_LIMIT_KMH).
        speed_scale = (
            TRAINING_REFERENCE_SPEED_LIMIT_KMH / speed_limit_kmh if speed_limit_kmh > 0 else 1.0
        )

        # 1. Build the 44-feature vector from readings resampled to 12 x 5-minute
        #    buckets (AUDIT-005) with calendar features in local time (AUDIT-006).
        X = build_runtime_features_from_readings(
            readings,
            segment_id_int=segment_id_int,
            now=now,
            max_staleness_minutes=max_staleness_minutes,
            local_utc_offset_minutes=local_utc_offset_minutes,
            speed_scale=speed_scale,
        )

        # 2. Select pre-trained models
        speed_model = self._registry.speed_models[h_mapped]
        volume_model = self._registry.volume_models[h_mapped]

        # 3. Predict Speed & Volume
        model_speed = max(0.0, float(speed_model.predict(X)[0]))
        predicted_speed = model_speed / speed_scale
        predicted_volume = int(round(max(0.0, float(volume_model.predict(X)[0]))))

        # 4. Congestion level: ONE taxonomy for every horizon and for live
        #    readings: the speed / speed-limit ratio (AUDIT-007). The 15-minute
        #    classifier was trained on absolute freeway thresholds, could not
        #    output LIGHT and disagreed with the 30/60-minute results.
        predicted_congestion = classify_congestion(predicted_speed, speed_limit_kmh)

        # 5. Confidence (AUDIT-008): agreement between the forest's trees for
        #    this input, not a constant from offline metrics. See tree_agreement().
        confidence = tree_agreement(speed_model, X, model_speed)

        model_ver = f"rf-speed-h{h_mapped}-v1"
        return {
            "predicted_avg_speed_kmh": round(predicted_speed, 2),
            "predicted_vehicle_count": predicted_volume,
            "predicted_congestion_level": predicted_congestion,
            "confidence_score": confidence,
            "model_version": model_ver,
        }

    # ── Backward-Compatible Legacy Methods (No-Op Training) ───────────────────

    def train(self, readings: Sequence["TrafficReading"]) -> None:
        """
        Legacy no-op compatibility method.
        Validates sufficient historical lookback observations exist.
        """
        n = len(readings)
        if n < REQUIRED_LOOKBACK_STEPS:
            raise InsufficientTrainingDataError(actual=n, required=REQUIRED_LOOKBACK_STEPS)

        self._is_trained = True
        self._model_version = f"rf-v2-{n}-pretrained"
        self._mae = 1.92
        self._r2 = 0.8663

    def predict(
        self,
        *,
        target_hour: int,
        target_day_of_week: int,
        latest_vehicle_count: float,
        latest_speed_kmh: float,
        latest_occupancy: float | None,
        latest_congestion_value: str,
        speed_limit_kmh: float,
        horizon_minutes: int = 15,
    ) -> dict[str, Any]:
        """Legacy direct prediction helper constructing a synthetic 12-step steady window."""
        if not self._is_trained:
            raise RuntimeError("PredictionEngine.predict() called before train().")

        if horizon_minutes not in SUPPORTED_HORIZONS:
            raise InvalidForecastHorizonError(horizon_minutes)  # no silent snapping (legacy helper)

        # Create steady synthetic 12-step window if raw readings are not provided
        vols = np.full(12, latest_vehicle_count)
        occs = np.full(12, latest_occupancy if latest_occupancy is not None else 0.0)
        spds = np.full(12, latest_speed_kmh)
        window = np.column_stack([vols, occs, spds])

        cutoff_dt = f"2024-01-15T{target_hour:02d}:00:00Z"
        X = extract_features_for_single_window(window, cutoff_dt, segment_id=0).reshape(1, -1)

        h_mapped = horizon_minutes
        speed_model = self._registry.speed_models[h_mapped]
        predicted_speed = max(0.0, float(speed_model.predict(X)[0]))

        congestion_str = classify_congestion(predicted_speed, speed_limit_kmh)
        speed_ratio = (predicted_speed / latest_speed_kmh) if latest_speed_kmh > 0 else 1.0
        predicted_count = max(0, int(latest_vehicle_count / max(speed_ratio, 0.1)))

        return {
            "predicted_avg_speed_kmh": round(predicted_speed, 2),
            "predicted_vehicle_count": predicted_count,
            "predicted_congestion_level": congestion_str,
            "confidence_score": tree_agreement(speed_model, X, predicted_speed),
            "model_version": f"rf-speed-h{h_mapped}-v1",
        }

    @property
    def model_version(self) -> str | None:
        return self._model_version

    @property
    def mae(self) -> float | None:
        return self._mae

    @property
    def r2(self) -> float | None:
        return self._r2

    @property
    def is_trained(self) -> bool:
        return self._is_trained
