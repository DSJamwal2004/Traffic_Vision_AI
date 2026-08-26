"""
ml/features/temporal.py

Calendar, cyclical, and rush-hour temporal feature extraction.
Computes vectorized calendar transformations from ISO 8601 UTC timestamps.
"""
from __future__ import annotations

from datetime import datetime
from typing import Sequence

import numpy as np


def parse_iso_timestamps(timestamps: Sequence[str]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Parse a sequence of ISO 8601 UTC timestamp strings ('YYYY-MM-DDTHH:MM:SSZ')
    into integer arrays of (hours, minutes, days_of_week, day_fraction).

    Returns:
        hours: 1D array of int32 (0-23)
        minutes: 1D array of int32 (0-59)
        day_of_weeks: 1D array of int32 (0=Monday ... 6=Sunday)
        day_fractions: 1D array of float64 (0.0 to 1.0)
    """
    N = len(timestamps)
    hours = np.empty(N, dtype=np.int32)
    minutes = np.empty(N, dtype=np.int32)
    day_of_weeks = np.empty(N, dtype=np.int32)
    day_fractions = np.empty(N, dtype=np.float64)

    for i, ts in enumerate(timestamps):
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        h = dt.hour
        m = dt.minute
        dow = dt.weekday()

        hours[i] = h
        minutes[i] = m
        day_of_weeks[i] = dow
        day_fractions[i] = (h * 60 + m) / 1440.0

    return hours, minutes, day_of_weeks, day_fractions


def extract_calendar_feature_matrix(timestamps: Sequence[str]) -> np.ndarray:
    """
    Generate an (N, 8) matrix of calendar and cyclical features for a sequence of timestamps.

    Columns in order:
      0: hour_of_day   (0-23)
      1: day_of_week   (0-6)
      2: is_weekend    (0 or 1)
      3: is_rush_hour  (0 or 1)
      4: sin_hour      (-1.0 to 1.0)
      5: cos_hour      (-1.0 to 1.0)
      6: sin_dow       (-1.0 to 1.0)
      7: cos_dow       (-1.0 to 1.0)
    """
    hours, minutes, dows, _ = parse_iso_timestamps(timestamps)
    N = len(timestamps)

    is_weekend = np.isin(dows, [5, 6]).astype(np.int32)

    # Rush hour: Weekdays between 07:00-09:59 (morning peak) or 16:00-18:59 (evening peak)
    morning_peak = (hours >= 7) & (hours <= 9)
    evening_peak = (hours >= 16) & (hours <= 18)
    is_rush_hour = ((morning_peak | evening_peak) & (is_weekend == 0)).astype(np.int32)

    # Continuous time-of-day in hours
    hour_float = hours.astype(np.float64) + minutes.astype(np.float64) / 60.0
    sin_hour = np.sin(2.0 * np.pi * hour_float / 24.0).astype(np.float32)
    cos_hour = np.cos(2.0 * np.pi * hour_float / 24.0).astype(np.float32)

    sin_dow = np.sin(2.0 * np.pi * dows.astype(np.float64) / 7.0).astype(np.float32)
    cos_dow = np.cos(2.0 * np.pi * dows.astype(np.float64) / 7.0).astype(np.float32)

    out = np.column_stack([
        hours.astype(np.float32),
        dows.astype(np.float32),
        is_weekend.astype(np.float32),
        is_rush_hour.astype(np.float32),
        sin_hour,
        cos_hour,
        sin_dow,
        cos_dow,
    ])
    return out


def extract_single_timestamp_calendar_features(timestamp: str) -> np.ndarray:
    """Extract 8 calendar features for a single timestamp string (1D array of length 8)."""
    return extract_calendar_feature_matrix([timestamp])[0]
