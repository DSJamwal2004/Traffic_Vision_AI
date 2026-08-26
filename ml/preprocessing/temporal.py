"""
ml/preprocessing/temporal.py

Temporal alignment, timestamp generation, and time-series restructuring functions.
Ensures uniform 5-minute temporal grid and clean segment grouping.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Sequence

import numpy as np

from ml.preprocessing.schema import (
    COL_OCCUPANCY,
    COL_SEGMENT_ID,
    COL_SPEED,
    COL_TIMESTAMP,
    COL_VOLUME,
    SAMPLING_INTERVAL_MINUTES,
)


def generate_5min_timestamps(
    start_time: datetime | str,
    num_steps: int,
    step_minutes: int = SAMPLING_INTERVAL_MINUTES,
) -> list[str]:
    """
    Generate a continuous sequence of ISO 8601 UTC timestamps at step_minutes intervals.

    Args:
        start_time: Starting datetime or ISO string (e.g., "2016-07-01T00:00:00Z").
        num_steps: Total number of time intervals to generate.
        step_minutes: Interval duration in minutes (default: 5).

    Returns:
        List of ISO 8601 timestamp strings.
    """
    if isinstance(start_time, str):
        # Normalize ISO string with Z / UTC
        clean_str = start_time.replace("Z", "+00:00")
        current = datetime.fromisoformat(clean_str)
    else:
        current = start_time

    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    else:
        current = current.astimezone(timezone.utc)

    delta = timedelta(minutes=step_minutes)
    timestamps: list[str] = []

    for _ in range(num_steps):
        # Format as standard ISO 8601 UTC string (YYYY-MM-DDTHH:MM:SSZ)
        timestamps.append(current.strftime("%Y-%m-%dT%H:%M:%SZ"))
        current += delta

    return timestamps


def verify_temporal_continuity(
    timestamps: Sequence[str],
    expected_interval_minutes: int = SAMPLING_INTERVAL_MINUTES,
) -> tuple[bool, list[str]]:
    """
    Verify that timestamps form a strictly increasing series with fixed intervals.

    Args:
        timestamps: Sequence of ISO 8601 timestamp strings.
        expected_interval_minutes: Expected delta in minutes.

    Returns:
        (is_continuous, list_of_error_descriptions)
    """
    errors: list[str] = []
    if len(timestamps) < 2:
        return True, errors

    expected_delta = timedelta(minutes=expected_interval_minutes)

    for i in range(1, len(timestamps)):
        t_prev = datetime.fromisoformat(timestamps[i - 1].replace("Z", "+00:00"))
        t_curr = datetime.fromisoformat(timestamps[i].replace("Z", "+00:00"))

        if t_curr <= t_prev:
            errors.append(f"Non-monotonic timestamp at index {i}: {timestamps[i-1]} -> {timestamps[i]}")
        elif (t_curr - t_prev) != expected_delta:
            errors.append(
                f"Interval mismatch at index {i}: expected {expected_delta}, got {t_curr - t_prev} ({timestamps[i-1]} -> {timestamps[i]})"
            )

    return len(errors) == 0, errors


def unroll_tensor_to_records(
    tensor: np.ndarray,
    timestamps: Sequence[str],
    segment_ids: Sequence[int | str],
) -> list[dict[str, float | str | int]]:
    """
    Convert a 3D tensor of shape (T, N, 3) into a list of canonical flat records.

    Tensor channel mapping:
      Channel 0: Volume (vehicle count)
      Channel 1: Occupancy (%)
      Channel 2: Speed (km/h)

    Returns:
        List of dicts with keys: timestamp, segment_id, average_speed_kmh, vehicle_count, occupancy_percent.
    """
    T, N, F = tensor.shape
    if len(timestamps) != T:
        raise ValueError(f"Timestamp count ({len(timestamps)}) does not match tensor time steps ({T})")
    if len(segment_ids) != N:
        raise ValueError(f"Segment ID count ({len(segment_ids)}) does not match tensor node count ({N})")

    records: list[dict[str, float | str | int]] = []

    for t_idx, ts in enumerate(timestamps):
        for n_idx, seg_id in enumerate(segment_ids):
            records.append({
                COL_TIMESTAMP: ts,
                COL_SEGMENT_ID: seg_id,
                COL_SPEED: round(float(tensor[t_idx, n_idx, 2]), 2),
                COL_VOLUME: round(float(tensor[t_idx, n_idx, 0]), 1),
                COL_OCCUPANCY: round(float(tensor[t_idx, n_idx, 1]), 3),
            })

    return records


def group_by_segment(
    records: Sequence[dict[str, float | str | int]],
) -> dict[int | str, list[dict[str, float | str | int]]]:
    """
    Group flat records by segment_id, preserving chronological ordering.

    Args:
        records: List of canonical traffic records.

    Returns:
        Dict mapping segment_id -> list of chronologically ordered records.
    """
    grouped: dict[int | str, list[dict[str, float | str | int]]] = {}

    for r in records:
        seg_id = r[COL_SEGMENT_ID]
        if seg_id not in grouped:
            grouped[seg_id] = []
        grouped[seg_id].append(r)

    # Sort each group by timestamp just in case
    for seg_id in grouped:
        grouped[seg_id].sort(key=lambda x: str(x[COL_TIMESTAMP]))

    return grouped
