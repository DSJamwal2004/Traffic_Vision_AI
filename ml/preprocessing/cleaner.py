"""
ml/preprocessing/cleaner.py

Data cleaning, validation, and missing value management for traffic time-series arrays.
Operates on raw numpy tensors and structured records with strict numerical checks.
"""
from __future__ import annotations

import logging
from typing import NamedTuple

import numpy as np

from ml.preprocessing.schema import (
    MAX_OCCUPANCY_PERCENT,
    MAX_SPEED_KMH,
    MAX_VOLUME_COUNT,
    MIN_OCCUPANCY_PERCENT,
    MIN_SPEED_KMH,
    MIN_VOLUME_COUNT,
    MPH_TO_KMH,
)

logger = logging.getLogger(__name__)


class CleaningReport(NamedTuple):
    """Statistics on data cleaning operations."""
    total_elements: int
    nan_count: int
    inf_count: int
    clamped_speed_count: int
    clamped_volume_count: int
    clamped_occupancy_count: int
    imputed_elements_count: int


def check_missing_and_infinite(arr: np.ndarray) -> tuple[int, int]:
    """Return count of NaN and Infinite values in the array."""
    nan_count = int(np.isnan(arr).sum())
    inf_count = int(np.isinf(arr).sum())
    return nan_count, inf_count


def convert_units_to_canonical(
    raw_tensor: np.ndarray,
    speed_in_mph: bool = True,
    occupancy_as_ratio: bool = True,
) -> np.ndarray:
    """
    Convert raw PeMS channel values to canonical TrafficVision AI units.

    Expected input channels:
      Channel 0: Volume / Flow (vehicle count per 5 min)
      Channel 1: Occupancy (0.0 to 1.0 ratio)
      Channel 2: Speed (mph)

    Output channels:
      Channel 0: Volume (vehicles per 5 min)
      Channel 1: Occupancy (%: 0.0 to 100.0)
      Channel 2: Speed (km/h)

    Args:
        raw_tensor: np.ndarray of shape (T, N, 3) or (N_samples, 3).
        speed_in_mph: If True, multiply speed by 1.609344 to get km/h.
        occupancy_as_ratio: If True, multiply occupancy by 100.0 to get percentage.

    Returns:
        Converted np.ndarray with float64 precision.
    """
    converted = raw_tensor.copy().astype(np.float64)

    # Volume (channel 0): keep as vehicle count
    # Occupancy (channel 1): convert ratio to percentage
    if occupancy_as_ratio:
        converted[..., 1] = converted[..., 1] * 100.0

    # Speed (channel 2): convert mph to km/h
    if speed_in_mph:
        converted[..., 2] = converted[..., 2] * MPH_TO_KMH

    return converted


def clean_and_validate_tensor(
    tensor: np.ndarray,
    interpolate_nans: bool = True,
) -> tuple[np.ndarray, CleaningReport]:
    """
    Clean tensor, enforce physical bounds, and interpolate missing values.

    Args:
        tensor: np.ndarray of shape (T, N, 3) with canonical units (Volume, Occupancy %, Speed km/h).
        interpolate_nans: If True, apply linear interpolation along time axis for NaNs.

    Returns:
        (cleaned_tensor, CleaningReport)
    """
    cleaned = tensor.copy().astype(np.float64)
    total_elements = cleaned.size

    nan_count, inf_count = check_missing_and_infinite(cleaned)

    # Replace Infs with NaN for consistent interpolation
    if inf_count > 0:
        cleaned[np.isinf(cleaned)] = np.nan

    imputed_count = 0
    if interpolate_nans and (nan_count > 0 or inf_count > 0):
        # Interpolate along time axis (axis 0) for each node (axis 1) and feature (axis 2)
        if cleaned.ndim == 3:
            T, N, F = cleaned.shape
            for n in range(N):
                for f in range(F):
                    series = cleaned[:, n, f]
                    nans = np.isnan(series)
                    if np.any(nans):
                        imputed_count += int(nans.sum())
                        if np.all(nans):
                            # Default to 0.0 if entire series is NaN
                            cleaned[:, n, f] = 0.0
                        else:
                            valid_indices = np.where(~nans)[0]
                            nan_indices = np.where(nans)[0]
                            series[nans] = np.interp(nan_indices, valid_indices, series[~nans])
                            cleaned[:, n, f] = series

    # Enforce physical bounds
    # Channel 0: Volume >= 0
    vol = cleaned[..., 0]
    clamped_vol_count = int(np.sum(vol < MIN_VOLUME_COUNT) + np.sum(vol > MAX_VOLUME_COUNT))
    cleaned[..., 0] = np.clip(vol, MIN_VOLUME_COUNT, MAX_VOLUME_COUNT)

    # Channel 1: Occupancy in [0.0, 100.0]
    occ = cleaned[..., 1]
    clamped_occ_count = int(np.sum(occ < MIN_OCCUPANCY_PERCENT) + np.sum(occ > MAX_OCCUPANCY_PERCENT))
    cleaned[..., 1] = np.clip(occ, MIN_OCCUPANCY_PERCENT, MAX_OCCUPANCY_PERCENT)

    # Channel 2: Speed in [0.0, 200.0]
    spd = cleaned[..., 2]
    clamped_spd_count = int(np.sum(spd < MIN_SPEED_KMH) + np.sum(spd > MAX_SPEED_KMH))
    cleaned[..., 2] = np.clip(spd, MIN_SPEED_KMH, MAX_SPEED_KMH)

    report = CleaningReport(
        total_elements=total_elements,
        nan_count=nan_count,
        inf_count=inf_count,
        clamped_speed_count=clamped_spd_count,
        clamped_volume_count=clamped_vol_count,
        clamped_occupancy_count=clamped_occ_count,
        imputed_elements_count=imputed_count,
    )

    return cleaned, report
