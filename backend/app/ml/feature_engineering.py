"""
app/ml/feature_engineering.py

Production runtime feature engineering for TrafficVision AI forecasting models.
Constructs the exact 44-feature canonical schema matching offline ML training (ml/features/schema.py).

Guarantees 100% mathematical and ordering parity with offline training.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Sequence

import numpy as np

if TYPE_CHECKING:
    from app.models.reading import TrafficReading

# ── Canonical 44-Feature Names (Authoritative Contract) ───────────────────────

FEATURE_NAMES: list[str] = [
    "segment_id",
    "speed_t0",
    "speed_t_minus_5m",
    "speed_t_minus_10m",
    "speed_t_minus_15m",
    "speed_t_minus_30m",
    "speed_t_minus_60m",
    "volume_t0",
    "volume_t_minus_5m",
    "volume_t_minus_10m",
    "volume_t_minus_15m",
    "volume_t_minus_30m",
    "volume_t_minus_60m",
    "occupancy_t0",
    "occupancy_t_minus_5m",
    "occupancy_t_minus_15m",
    "occupancy_t_minus_30m",
    "occupancy_t_minus_60m",
    "speed_mean_15m",
    "speed_mean_30m",
    "speed_mean_60m",
    "speed_std_30m",
    "speed_std_60m",
    "speed_min_30m",
    "speed_max_30m",
    "volume_mean_15m",
    "volume_mean_30m",
    "volume_mean_60m",
    "volume_std_30m",
    "volume_std_60m",
    "volume_min_30m",
    "volume_max_30m",
    "speed_delta_15m",
    "speed_delta_30m",
    "volume_delta_15m",
    "volume_delta_30m",
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "is_rush_hour",
    "sin_hour",
    "cos_hour",
    "sin_dow",
    "cos_dow",
]

# Minimum required lookback readings (12 steps of 5-min intervals = 60 minutes)
REQUIRED_LOOKBACK_STEPS: int = 12
MIN_TRAINING_SAMPLES: int = REQUIRED_LOOKBACK_STEPS


# ── Calendar & Cyclical Transformation ────────────────────────────────────────

def extract_single_timestamp_calendar_features(ts: str | datetime) -> list[float]:
    """
    Extract 8 calendar features from a single timestamp:
    [hour, dow, is_weekend, is_rush_hour, sin_hour, cos_hour, sin_dow, cos_dow]
    """
    if isinstance(ts, str):
        clean_ts = ts.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean_ts)
    else:
        dt = ts

    hour = float(dt.hour)
    minute = float(dt.minute)
    dow = float(dt.weekday())  # 0 = Monday, 6 = Sunday

    is_weekend = 1.0 if dow in (5.0, 6.0) else 0.0
    morning_peak = (7.0 <= hour <= 9.0)
    evening_peak = (16.0 <= hour <= 18.0)
    is_rush_hour = 1.0 if ((morning_peak or evening_peak) and is_weekend == 0.0) else 0.0

    hour_float = hour + minute / 60.0
    sin_hour = float(np.sin(2.0 * np.pi * hour_float / 24.0))
    cos_hour = float(np.cos(2.0 * np.pi * hour_float / 24.0))

    sin_dow = float(np.sin(2.0 * np.pi * dow / 7.0))
    cos_dow = float(np.cos(2.0 * np.pi * dow / 7.0))

    return [hour, dow, is_weekend, is_rush_hour, sin_hour, cos_hour, sin_dow, cos_dow]


# ── Feature Construction for a Single 12-Step Window ─────────────────────────

def extract_features_for_single_window(
    window_series: np.ndarray,
    cutoff_timestamp: str | datetime,
    segment_id: int = 0,
) -> np.ndarray:
    """
    Extract exact 44 canonical features for a single 12-step lookback window.

    Args:
        window_series: Array of shape (12, 3) where columns are:
                       [0]: volume, [1]: occupancy_percent, [2]: speed_kmh.
                       Row 11 is t0 (latest), Row 0 is t - 55m.
        cutoff_timestamp: Timestamp at t0.
        segment_id: Integer segment identifier.

    Returns:
        1D float array of shape (44,) in exact FEATURE_NAMES order.
    """
    if window_series.shape != (12, 3):
        raise ValueError(f"Expected window_series shape (12, 3), got {window_series.shape}")

    vol_window = window_series[:, 0]
    occ_window = window_series[:, 1]
    spd_window = window_series[:, 2]

    # Causal lag indices from end:
    # 0m  -> idx 11
    # 5m  -> idx 10
    # 10m -> idx 9
    # 15m -> idx 8
    # 30m -> idx 5
    # 60m -> idx 0
    features: list[float] = [
        float(segment_id),
        # Speed lags (6)
        float(spd_window[11]),
        float(spd_window[10]),
        float(spd_window[9]),
        float(spd_window[8]),
        float(spd_window[5]),
        float(spd_window[0]),
        # Volume lags (6)
        float(vol_window[11]),
        float(vol_window[10]),
        float(vol_window[9]),
        float(vol_window[8]),
        float(vol_window[5]),
        float(vol_window[0]),
        # Occupancy lags (5)
        float(occ_window[11]),
        float(occ_window[10]),
        float(occ_window[8]),
        float(occ_window[5]),
        float(occ_window[0]),
        # Speed rolling stats (7)
        float(np.mean(spd_window[-3:])),  # mean 15m (3 steps)
        float(np.mean(spd_window[-6:])),  # mean 30m (6 steps)
        float(np.mean(spd_window)),       # mean 60m (12 steps)
        float(np.std(spd_window[-6:])),   # std 30m
        float(np.std(spd_window)),        # std 60m
        float(np.min(spd_window[-6:])),   # min 30m
        float(np.max(spd_window[-6:])),   # max 30m
        # Volume rolling stats (7)
        float(np.mean(vol_window[-3:])),
        float(np.mean(vol_window[-6:])),
        float(np.mean(vol_window)),
        float(np.std(vol_window[-6:])),
        float(np.std(vol_window)),
        float(np.min(vol_window[-6:])),
        float(np.max(vol_window[-6:])),
        # Momentum deltas (4)
        float(spd_window[11] - spd_window[8]),  # speed delta 15m
        float(spd_window[11] - spd_window[5]),  # speed delta 30m
        float(vol_window[11] - vol_window[8]),  # volume delta 15m
        float(vol_window[11] - vol_window[5]),  # volume delta 30m
    ]

    # Calendar features (8)
    cal_feats = extract_single_timestamp_calendar_features(cutoff_timestamp)
    features.extend(cal_feats)

    assert len(features) == 44, f"Feature length mismatch: {len(features)} != 44"
    return np.array(features, dtype=np.float64)


LOOKBACK_BUCKET_MINUTES: int = 5
# Interior 5-minute steps that may be empty and are then linearly interpolated.
MAX_INTERPOLATED_STEPS: int = 2


class InsufficientRecentDataError(ValueError):
    """Recent readings cannot fill the 12 x 5-minute lookback window (AUDIT-005)."""

    def __init__(self, message: str, *, filled_buckets: int = 0) -> None:
        super().__init__(message)
        self.filled_buckets = filled_buckets


def _as_utc(ts: datetime) -> datetime:
    return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)


def resample_readings_to_window(
    readings: Sequence["TrafficReading"],
    *,
    now: datetime,
    max_staleness_minutes: float,
    steps: int = REQUIRED_LOOKBACK_STEPS,
    bucket_minutes: int = LOOKBACK_BUCKET_MINUTES,
) -> tuple[np.ndarray, datetime]:
    """
    Resample raw readings onto the cadence the models were trained on (AUDIT-005).

    The models expect 12 consecutive 5-minute steps (60 minutes). Live readings
    arrive every few seconds (ingestion) or irregularly (manual), so taking the
    "last 12 rows" mis-specifies every lag feature. Each reading is averaged into
    the nearest of 12 steps spaced 5 minutes apart ending at the newest reading
    (tolerating clock jitter); the newest and oldest steps must have data, at most
    MAX_INTERPOLATED_STEPS interior steps may be empty (interpolated), and the
    newest reading must be at most `max_staleness_minutes` old.

    Returns (window of shape (12, 3) [volume, occupancy, speed], cutoff time UTC).
    """
    if not readings:
        raise InsufficientRecentDataError("No traffic readings are available for this segment.")
    ordered = sorted(readings, key=lambda r: _as_utc(r.recorded_at))
    cutoff = _as_utc(ordered[-1].recorded_at)
    age_minutes = (_as_utc(now) - cutoff).total_seconds() / 60.0
    if age_minutes > max_staleness_minutes:
        raise InsufficientRecentDataError(
            f"The newest reading is {age_minutes:.0f} minutes old; forecasts need data from the "
            f"last {max_staleness_minutes:.0f} minutes."
        )

    # Each reading is assigned to the NEAREST 5-minute step behind the newest
    # reading (step 0 = newest ... step 11 = oldest), so clock jitter of up to
    # +/- half a step never moves a reading out of its interval.
    width = timedelta(minutes=bucket_minutes)
    sums = np.zeros((steps, 3))
    counts = np.zeros(steps)
    for r in ordered:
        steps_back = int(np.floor((cutoff - _as_utc(r.recorded_at)) / width + 0.5))
        if not 0 <= steps_back < steps:
            continue
        idx = steps - 1 - steps_back
        sums[idx] += (
            float(r.vehicle_count),
            float(r.occupancy_percent) if r.occupancy_percent is not None else 0.0,
            float(r.average_speed_kmh),
        )
        counts[idx] += 1

    filled = counts > 0
    n_filled = int(filled.sum())
    missing_interior = int((~filled[1:-1]).sum())
    if not (filled[0] and filled[-1]) or missing_interior > MAX_INTERPOLATED_STEPS:
        raise InsufficientRecentDataError(
            f"Forecasts need readings covering the last {steps} {bucket_minutes}-minute intervals; "
            f"only {n_filled} of {steps} have data (at most {MAX_INTERPOLATED_STEPS} interior gaps "
            f"can be interpolated).",
            filled_buckets=n_filled,
        )
    window = np.zeros((steps, 3))
    window[filled] = sums[filled] / counts[filled][:, None]
    if missing_interior:
        # Short interior gaps: linear interpolation between neighbouring steps.
        positions = np.arange(steps)
        for col in range(3):
            window[~filled, col] = np.interp(positions[~filled], positions[filled], window[filled, col])
    return window, cutoff


def build_runtime_features_from_readings(
    readings: Sequence["TrafficReading"],
    segment_id_int: int = 0,
    *,
    now: datetime | None = None,
    max_staleness_minutes: float = 15.0,
    local_utc_offset_minutes: int = 0,
    speed_scale: float = 1.0,
) -> np.ndarray:
    """
    Build the (1, 44) feature matrix from raw readings.

    `speed_scale` multiplies every resampled speed before the features are built.
    All speed features (lags, rolling mean/std/min/max, deltas) are linear in
    speed, so this is exactly the features of the scaled series. The forecast
    engine uses it to map a road onto the training data's speed scale.

    Readings are resampled to 12 x 5-minute buckets (AUDIT-005). Calendar
    features use the corridor's local clock time (`local_utc_offset_minutes`),
    matching training data whose timestamps were local time (AUDIT-006).
    """
    # Freshness is a serving policy enforced by the forecast service, which passes
    # `now`. Without it (backtests, offline evaluation) the newest reading is the
    # reference time and only the 5-minute cadence is checked.
    reference = now or max(_as_utc(r.recorded_at) for r in readings) if readings else now
    window_matrix, cutoff_utc = resample_readings_to_window(
        readings,
        now=reference or datetime.now(timezone.utc),
        max_staleness_minutes=max_staleness_minutes,
    )
    if speed_scale != 1.0:
        window_matrix[:, 2] *= speed_scale
    local_cutoff = (cutoff_utc + timedelta(minutes=local_utc_offset_minutes)).replace(tzinfo=None)
    feats_1d = extract_features_for_single_window(
        window_series=window_matrix,
        cutoff_timestamp=local_cutoff,
        segment_id=segment_id_int,
    )
    return feats_1d.reshape(1, -1)


# ── Congestion Classification Threshold Helper ───────────────────────────────

def classify_congestion(predicted_speed: float, speed_limit_kmh: float) -> str:
    """
    Classify a speed into a CongestionLevel relative to the road's reference speed:
    the posted limit, or the measured free-flow speed when a live provider gives one
    (TrafficSegment.reference_speed_kmh).

    Thresholds:
      FREE_FLOW  : speed > 80% of limit
      LIGHT      : 60-80% of limit
      MODERATE   : 40-60% of limit
      HEAVY      : 20-40% of limit
      STANDSTILL : < 20% of limit
    """
    if speed_limit_kmh <= 0:
        return "MODERATE"
    if predicted_speed <= 0.0:
        return "STANDSTILL"

    ratio = predicted_speed / float(speed_limit_kmh)
    if ratio > 0.80:
        return "FREE_FLOW"
    if ratio > 0.60:
        return "LIGHT"
    if ratio > 0.40:
        return "MODERATE"
    if ratio > 0.20:
        return "HEAVY"
    return "STANDSTILL"


# ── Legacy Helpers for Backward Compatibility ────────────────────────────────

_CONGESTION_ORDINAL: dict[str, int] = {
    "FREE_FLOW": 0,
    "LIGHT": 1,
    "MODERATE": 2,
    "HEAVY": 3,
    "STANDSTILL": 4,
}


def readings_to_feature_matrix(
    readings: Sequence["TrafficReading"],
) -> tuple[np.ndarray, np.ndarray]:
    """Legacy 6-feature converter for backward compatibility."""
    if not readings:
        raise ValueError("Cannot build feature matrix from empty readings sequence.")

    X_rows: list[list[float]] = []
    y_vals: list[float] = []

    for r in readings:
        dt = r.recorded_at
        X_rows.append([
            float(dt.hour),
            float(dt.weekday()),
            float(r.vehicle_count),
            float(r.average_speed_kmh),
            float(r.occupancy_percent) if r.occupancy_percent is not None else 0.0,
            float(_CONGESTION_ORDINAL.get(
                r.congestion_level.value if hasattr(r.congestion_level, "value") else str(r.congestion_level),
                0,
            )),
        ])
        y_vals.append(float(r.average_speed_kmh))

    return np.array(X_rows, dtype=np.float64), np.array(y_vals, dtype=np.float64)


def build_inference_features(
    hour_of_day: int,
    day_of_week: int,
    vehicle_count: float,
    average_speed_kmh: float,
    occupancy_percent: float | None,
    congestion_level_value: str,
) -> np.ndarray:
    """Legacy 6-feature single row builder for backward compatibility."""
    return np.array([[
        float(hour_of_day),
        float(day_of_week),
        float(vehicle_count),
        float(average_speed_kmh),
        float(occupancy_percent) if occupancy_percent is not None else 0.0,
        float(_CONGESTION_ORDINAL.get(congestion_level_value, 0)),
    ]], dtype=np.float64)
