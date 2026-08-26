"""
ml/features/pune_schema.py

Authoritative feature schema for Indian Heterogeneous Traffic Flow Forecasting (Pune dataset).
Defines causal lags, class-specific compositions, directional context, and session temporal features.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

PUNE_APPROACHES: list[str] = [
    "AlankarChowk_a2",
    "AlankarChowk_a3",
    "JehangirChowk_j1",
    "JehangirChowk_j2",
    "JehangirChowk_j3",
    "RTOChowk_r1",
    "RTOChowk_r2",
    "RTOChowk_r3",
]

PUNE_DIRECTIONS: list[str] = ["DOWN", "LEFT", "RIGHT", "UP"]

PUNE_FEATURE_NAMES: list[str] = [
    "approach_id",
    "direction_id",
    # Total flow causal lags (5)
    "total_flow_t0",
    "total_flow_t_minus_5m",
    "total_flow_t_minus_10m",
    "total_flow_t_minus_15m",
    "total_flow_t_minus_30m",
    # Class-specific causal lags (10)
    "motorbike_flow_t0",
    "motorbike_flow_t_minus_5m",
    "motorbike_flow_t_minus_15m",
    "car_flow_t0",
    "car_flow_t_minus_5m",
    "car_flow_t_minus_15m",
    "truck_flow_t0",
    "truck_flow_t_minus_5m",
    "bus_flow_t0",
    "bus_flow_t_minus_5m",
    # Heterogeneous modal composition ratios (3)
    "motorbike_ratio_t0",
    "car_ratio_t0",
    "heavy_vehicle_ratio_t0",
    # Rolling statistics within morning session (5)
    "total_flow_mean_15m",
    "total_flow_mean_30m",
    "total_flow_std_30m",
    "total_flow_min_30m",
    "total_flow_max_30m",
    # Momentum trend deltas (2)
    "total_flow_delta_15m",
    "total_flow_delta_30m",
    # Session temporal / calendar features (3)
    "session_minute",
    "hour_of_day",
    "day_of_week",
]

PUNE_TARGET_NAMES: list[str] = [
    "target_total_flow_h15",
    "target_total_flow_h30",
    "target_motorbike_flow_h15",
    "target_car_flow_h15",
    "target_bus_flow_h15",
    "target_truck_flow_h15",
]

LOOKBACK_STEPS: int = 6  # 30 minutes (6 steps of 5-min intervals)


def export_pune_feature_schema_json(out_path: Path | str = "ml/features/pune_feature_schema.json") -> Path:
    """Export Pune feature schema to JSON artifact."""
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "dataset_name": "pune_heterogeneous_traffic",
        "schema_version": "1.0.0",
        "total_features": len(PUNE_FEATURE_NAMES),
        "total_targets": len(PUNE_TARGET_NAMES),
        "lookback_steps": LOOKBACK_STEPS,
        "features": PUNE_FEATURE_NAMES,
        "targets": PUNE_TARGET_NAMES,
        "approaches": PUNE_APPROACHES,
        "directions": PUNE_DIRECTIONS,
    }
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return out_p
