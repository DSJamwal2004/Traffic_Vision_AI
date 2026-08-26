"""
app/ml/__init__.py

ML sub-package for TrafficVision AI.
Provides pre-loaded model registry, feature engineering, and inference engine.
"""
from app.ml.feature_engineering import (
    FEATURE_NAMES,
    REQUIRED_LOOKBACK_STEPS,
    build_runtime_features_from_readings,
    classify_congestion,
    extract_features_for_single_window,
)
from app.ml.model_registry import (
    ModelArtifactNotFoundError,
    ModelArtifactValidationError,
    ModelRegistry,
    SUPPORTED_HORIZONS,
)
from app.ml.prediction_engine import (
    InsufficientTrainingDataError,
    InvalidForecastHorizonError,
    PredictionEngine,
)

__all__ = [
    "FEATURE_NAMES",
    "InsufficientTrainingDataError",
    "InvalidForecastHorizonError",
    "ModelArtifactNotFoundError",
    "ModelArtifactValidationError",
    "ModelRegistry",
    "PredictionEngine",
    "REQUIRED_LOOKBACK_STEPS",
    "SUPPORTED_HORIZONS",
    "build_runtime_features_from_readings",
    "classify_congestion",
    "extract_features_for_single_window",
]
