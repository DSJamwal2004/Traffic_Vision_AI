"""
ml/features/schema.py

Feature and Target schemas for Traffic Vision AI machine learning models.
Defines canonical feature ordering, data types, documentation, and serialization.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

# Canonical horizons in 5-minute time steps
HORIZON_STEPS = {
    "h15": 3,   # 15 minutes = 3 steps
    "h30": 6,   # 30 minutes = 6 steps
    "h60": 12,  # 60 minutes = 12 steps
}

DEFAULT_LOOKBACK_STEPS = 12  # 60 minutes = 12 steps of 5 min

TARGET_NAMES = [
    "target_speed_h15",
    "target_speed_h30",
    "target_speed_h60",
    "target_volume_h15",
    "target_volume_h30",
    "target_volume_h60",
]


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    dtype: str
    category: str
    source_field: str
    lag_or_window: str
    description: str
    required: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Comprehensive list of features in deterministic canonical order
FEATURE_DEFINITIONS: list[FeatureSpec] = [
    # 1. Spatial Identifier
    FeatureSpec(
        name="segment_id",
        dtype="int32",
        category="spatial",
        source_field="segment_id",
        lag_or_window="current",
        description="Detector station / road segment integer identifier",
    ),
    # 2. Speed Causal Lags
    FeatureSpec("speed_t0", "float32", "lag", "speed", "t0", "Speed at cutoff t0 (km/h)"),
    FeatureSpec("speed_t_minus_5m", "float32", "lag", "speed", "t-5m", "Speed 1 step prior (km/h)"),
    FeatureSpec("speed_t_minus_10m", "float32", "lag", "speed", "t-10m", "Speed 2 steps prior (km/h)"),
    FeatureSpec("speed_t_minus_15m", "float32", "lag", "speed", "t-15m", "Speed 3 steps prior (km/h)"),
    FeatureSpec("speed_t_minus_30m", "float32", "lag", "speed", "t-30m", "Speed 6 steps prior (km/h)"),
    FeatureSpec("speed_t_minus_60m", "float32", "lag", "speed", "t-60m", "Speed 12 steps prior (km/h)"),
    # 3. Volume Causal Lags
    FeatureSpec("volume_t0", "float32", "lag", "volume", "t0", "Vehicle volume flow count at cutoff t0"),
    FeatureSpec("volume_t_minus_5m", "float32", "lag", "volume", "t-5m", "Vehicle volume flow 1 step prior"),
    FeatureSpec("volume_t_minus_10m", "float32", "lag", "volume", "t-10m", "Vehicle volume flow 2 steps prior"),
    FeatureSpec("volume_t_minus_15m", "float32", "lag", "volume", "t-15m", "Vehicle volume flow 3 steps prior"),
    FeatureSpec("volume_t_minus_30m", "float32", "lag", "volume", "t-30m", "Vehicle volume flow 6 steps prior"),
    FeatureSpec("volume_t_minus_60m", "float32", "lag", "volume", "t-60m", "Vehicle volume flow 12 steps prior"),
    # 4. Occupancy Causal Lags
    FeatureSpec("occupancy_t0", "float32", "lag", "occupancy", "t0", "Road occupancy percentage at cutoff t0"),
    FeatureSpec("occupancy_t_minus_5m", "float32", "lag", "occupancy", "t-5m", "Road occupancy percentage 1 step prior"),
    FeatureSpec("occupancy_t_minus_15m", "float32", "lag", "occupancy", "t-15m", "Road occupancy percentage 3 steps prior"),
    FeatureSpec("occupancy_t_minus_30m", "float32", "lag", "occupancy", "t-30m", "Road occupancy percentage 6 steps prior"),
    FeatureSpec("occupancy_t_minus_60m", "float32", "lag", "occupancy", "t-60m", "Road occupancy percentage 12 steps prior"),
    # 5. Causal Rolling Statistics (Speed)
    FeatureSpec("speed_mean_15m", "float32", "rolling", "speed", "15m", "Mean speed over prior 15 minutes (t-2 to t0)"),
    FeatureSpec("speed_mean_30m", "float32", "rolling", "speed", "30m", "Mean speed over prior 30 minutes (t-5 to t0)"),
    FeatureSpec("speed_mean_60m", "float32", "rolling", "speed", "60m", "Mean speed over prior 60 minutes (t-11 to t0)"),
    FeatureSpec("speed_std_30m", "float32", "rolling", "speed", "30m", "Standard deviation of speed over prior 30 minutes"),
    FeatureSpec("speed_std_60m", "float32", "rolling", "speed", "60m", "Standard deviation of speed over prior 60 minutes"),
    FeatureSpec("speed_min_30m", "float32", "rolling", "speed", "30m", "Minimum speed over prior 30 minutes"),
    FeatureSpec("speed_max_30m", "float32", "rolling", "speed", "30m", "Maximum speed over prior 30 minutes"),
    # 6. Causal Rolling Statistics (Volume)
    FeatureSpec("volume_mean_15m", "float32", "rolling", "volume", "15m", "Mean volume over prior 15 minutes"),
    FeatureSpec("volume_mean_30m", "float32", "rolling", "volume", "30m", "Mean volume over prior 30 minutes"),
    FeatureSpec("volume_mean_60m", "float32", "rolling", "volume", "60m", "Mean volume over prior 60 minutes"),
    FeatureSpec("volume_std_30m", "float32", "rolling", "volume", "30m", "Standard deviation of volume over prior 30 minutes"),
    FeatureSpec("volume_std_60m", "float32", "rolling", "volume", "60m", "Standard deviation of volume over prior 60 minutes"),
    FeatureSpec("volume_min_30m", "float32", "rolling", "volume", "30m", "Minimum volume over prior 30 minutes"),
    FeatureSpec("volume_max_30m", "float32", "rolling", "volume", "30m", "Maximum volume over prior 30 minutes"),
    # 7. Momentum & Trend Features
    FeatureSpec("speed_delta_15m", "float32", "trend", "speed", "15m", "Speed difference (speed_t0 - speed_t-15m)"),
    FeatureSpec("speed_delta_30m", "float32", "trend", "speed", "30m", "Speed difference (speed_t0 - speed_t-30m)"),
    FeatureSpec("volume_delta_15m", "float32", "trend", "volume", "15m", "Volume difference (volume_t0 - volume_t-15m)"),
    FeatureSpec("volume_delta_30m", "float32", "trend", "volume", "30m", "Volume difference (volume_t0 - volume_t-30m)"),
    # 8. Calendar & Cyclical Features
    FeatureSpec("hour_of_day", "int32", "calendar", "timestamp", "current", "Hour of day (0-23) at cutoff t0"),
    FeatureSpec("day_of_week", "int32", "calendar", "timestamp", "current", "Day of week (0=Mon, 6=Sun) at cutoff t0"),
    FeatureSpec("is_weekend", "int32", "calendar", "timestamp", "current", "Binary indicator (1 if Sat/Sun, else 0)"),
    FeatureSpec("is_rush_hour", "int32", "calendar", "timestamp", "current", "Binary indicator for peak traffic hours"),
    FeatureSpec("sin_hour", "float32", "cyclical", "timestamp", "current", "Sine encoded hour of day"),
    FeatureSpec("cos_hour", "float32", "cyclical", "timestamp", "current", "Cosine encoded hour of day"),
    FeatureSpec("sin_dow", "float32", "cyclical", "timestamp", "current", "Sine encoded day of week"),
    FeatureSpec("cos_dow", "float32", "cyclical", "timestamp", "current", "Cosine encoded day of week"),
]

FEATURE_NAMES = [f.name for f in FEATURE_DEFINITIONS]


def export_feature_schema_json(target_path: Path | str = "ml/features/feature_schema.json") -> Path:
    """Serialize the canonical feature and target specifications to JSON."""
    dst = Path(target_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    schema_data = {
        "sampling_interval_minutes": 5,
        "default_lookback_minutes": 60,
        "default_lookback_steps": DEFAULT_LOOKBACK_STEPS,
        "forecasting_horizons_minutes": [15, 30, 60],
        "forecasting_horizons_steps": HORIZON_STEPS,
        "num_features": len(FEATURE_NAMES),
        "num_targets": len(TARGET_NAMES),
        "target_names": TARGET_NAMES,
        "feature_names": FEATURE_NAMES,
        "features": [f.to_dict() for f in FEATURE_DEFINITIONS],
    }

    with open(dst, "w", encoding="utf-8") as f:
        json.dump(schema_data, f, indent=2)

    return dst
