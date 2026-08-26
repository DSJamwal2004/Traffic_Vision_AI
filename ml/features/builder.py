"""
ml/features/builder.py

High-performance, leakage-free supervised feature and target construction for traffic forecasting.
Generates causal lag, rolling, trend, calendar, and multi-horizon target matrices.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from ml.features.schema import (
    DEFAULT_LOOKBACK_STEPS,
    FEATURE_NAMES,
    HORIZON_STEPS,
    TARGET_NAMES,
)
from ml.features.temporal import (
    extract_calendar_feature_matrix,
    extract_single_timestamp_calendar_features,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SupervisedDataset:
    """Container for features, targets, and metadata."""
    X: np.ndarray             # Shape: (N_samples, num_features)
    y: np.ndarray             # Shape: (N_samples, num_targets)
    feature_names: list[str]
    target_names: list[str]
    cutoff_timestamps: list[str]
    segment_ids: list[int]
    sample_indices: np.ndarray # (cutoff_idx, segment_idx)


def extract_features_for_single_window(
    window_series: np.ndarray,
    cutoff_timestamp: str,
    segment_id: int,
) -> np.ndarray:
    """
    Extract a 1D feature vector for a single cutoff window (used at inference time or unit tests).

    Args:
        window_series: Historical readings of shape (lookback_steps >= 12, 3) where:
                       Channel 0: Volume
                       Channel 1: Occupancy (%)
                       Channel 2: Speed (km/h)
                       The last row (-1) represents observation at cutoff t0.
        cutoff_timestamp: ISO 8601 UTC timestamp string at cutoff t0.
        segment_id: Integer identifier for road segment / detector.

    Returns:
        1D float32 array matching FEATURE_NAMES length and order.
    """
    if len(window_series) < DEFAULT_LOOKBACK_STEPS:
        raise ValueError(
            f"window_series must have at least {DEFAULT_LOOKBACK_STEPS} steps, got {len(window_series)}"
        )

    # Slice the last 12 steps (t0 is at index -1, t-5m at -2, etc.)
    w = window_series[-DEFAULT_LOOKBACK_STEPS:]

    vol = w[:, 0]
    occ = w[:, 1]
    spd = w[:, 2]

    # Lags (t0 = index 11, t-5m = 10, t-10m = 9, t-15m = 8, t-30m = 5, t-60m = 0)
    spd_t0 = spd[11]
    spd_t_5m = spd[10]
    spd_t_10m = spd[9]
    spd_t_15m = spd[8]
    spd_t_30m = spd[5]
    spd_t_60m = spd[0]

    vol_t0 = vol[11]
    vol_t_5m = vol[10]
    vol_t_10m = vol[9]
    vol_t_15m = vol[8]
    vol_t_30m = vol[5]
    vol_t_60m = vol[0]

    occ_t0 = occ[11]
    occ_t_5m = occ[10]
    occ_t_15m = occ[8]
    occ_t_30m = occ[5]
    occ_t_60m = occ[0]

    # Rolling statistics (Speed)
    spd_15m = spd[9:]   # 3 steps: t-10m, t-5m, t0
    spd_30m = spd[6:]   # 6 steps: t-25m .. t0
    spd_60m = spd       # 12 steps: t-55m .. t0

    spd_mean_15m = np.mean(spd_15m)
    spd_mean_30m = np.mean(spd_30m)
    spd_mean_60m = np.mean(spd_60m)
    spd_std_30m = np.std(spd_30m)
    spd_std_60m = np.std(spd_60m)
    spd_min_30m = np.min(spd_30m)
    spd_max_30m = np.max(spd_30m)

    # Rolling statistics (Volume)
    vol_15m = vol[9:]
    vol_30m = vol[6:]
    vol_60m = vol

    vol_mean_15m = np.mean(vol_15m)
    vol_mean_30m = np.mean(vol_30m)
    vol_mean_60m = np.mean(vol_60m)
    vol_std_30m = np.std(vol_30m)
    vol_std_60m = np.std(vol_60m)
    vol_min_30m = np.min(vol_30m)
    vol_max_30m = np.max(vol_30m)

    # Momentum / Trend
    spd_delta_15m = spd_t0 - spd_t_15m
    spd_delta_30m = spd_t0 - spd_t_30m
    vol_delta_15m = vol_t0 - vol_t_15m
    vol_delta_30m = vol_t0 - vol_t_30m

    # Calendar features (8 features)
    cal_feats = extract_single_timestamp_calendar_features(cutoff_timestamp)

    feature_vec = [
        float(segment_id),
        # Speed Lags
        spd_t0, spd_t_5m, spd_t_10m, spd_t_15m, spd_t_30m, spd_t_60m,
        # Volume Lags
        vol_t0, vol_t_5m, vol_t_10m, vol_t_15m, vol_t_30m, vol_t_60m,
        # Occupancy Lags
        occ_t0, occ_t_5m, occ_t_15m, occ_t_30m, occ_t_60m,
        # Speed Rolling
        spd_mean_15m, spd_mean_30m, spd_mean_60m, spd_std_30m, spd_std_60m, spd_min_30m, spd_max_30m,
        # Volume Rolling
        vol_mean_15m, vol_mean_30m, vol_mean_60m, vol_std_30m, vol_std_60m, vol_min_30m, vol_max_30m,
        # Momentum
        spd_delta_15m, spd_delta_30m, vol_delta_15m, vol_delta_30m,
        # Calendar & Cyclical
        cal_feats[0], cal_feats[1], cal_feats[2], cal_feats[3],
        cal_feats[4], cal_feats[5], cal_feats[6], cal_feats[7],
    ]

    return np.array(feature_vec, dtype=np.float32)


def build_supervised_dataset_from_tensor(
    tensor: np.ndarray,
    timestamps: list[str],
    segment_ids: list[int] | None = None,
    lookback_steps: int = DEFAULT_LOOKBACK_STEPS,
    max_horizon_steps: int = 12,
) -> SupervisedDataset:
    """
    Vectorized construction of supervised (X, y) matrix from a 3D canonical tensor.

    Args:
        tensor: Array of shape (T, N, 3) where channels are (Volume, Occupancy, Speed).
        timestamps: List of T ISO 8601 UTC timestamp strings.
        segment_ids: Optional list of N segment integer IDs. Defaults to range(N).
        lookback_steps: Number of historical steps required (default: 12 = 60 min).
        max_horizon_steps: Max future steps required for targets (default: 12 = 60 min).

    Returns:
        SupervisedDataset instance containing X, y, and metadata.
    """
    T, N, F = tensor.shape
    if F < 3:
        raise ValueError(f"Expected tensor to have 3 channels (Vol, Occ, Spd), got {F}")
    if len(timestamps) != T:
        raise ValueError(f"timestamps length ({len(timestamps)}) must match tensor T ({T})")

    if segment_ids is None:
        segment_ids = list(range(N))

    # Determine valid cutoff range
    # First valid cutoff index is t_start = lookback_steps - 1 (has 12 past steps)
    # Last valid cutoff index is t_end = T - max_horizon_steps - 1 (has 12 future steps)
    t_start = lookback_steps - 1
    t_end = T - max_horizon_steps

    if t_start >= t_end:
        raise ValueError(
            f"Tensor length T={T} is too short for lookback={lookback_steps} and horizon={max_horizon_steps}"
        )

    num_cutoffs = t_end - t_start
    total_samples = num_cutoffs * N
    num_features = len(FEATURE_NAMES)
    num_targets = len(TARGET_NAMES)

    logger.info(
        "Building supervised dataset: %d valid cutoffs, %d segments -> %d total samples",
        num_cutoffs,
        N,
        total_samples,
    )

    X = np.empty((total_samples, num_features), dtype=np.float32)
    y = np.empty((total_samples, num_targets), dtype=np.float32)
    cutoff_ts_list: list[str] = []
    sample_seg_ids: list[int] = []
    sample_indices = np.empty((total_samples, 2), dtype=np.int32)

    # Pre-extract calendar features for all valid cutoffs
    valid_timestamps = [timestamps[t] for t in range(t_start, t_end)]
    calendar_matrix = extract_calendar_feature_matrix(valid_timestamps)  # Shape: (num_cutoffs, 8)

    sample_idx = 0
    for c_idx, t in enumerate(range(t_start, t_end)):
        ts_cutoff = timestamps[t]
        cal_row = calendar_matrix[c_idx]

        # Extract historical windows across all segments for cutoff t
        # spd_window: (lookback_steps, N)
        spd_win = tensor[t - lookback_steps + 1 : t + 1, :, 2]
        vol_win = tensor[t - lookback_steps + 1 : t + 1, :, 0]
        occ_win = tensor[t - lookback_steps + 1 : t + 1, :, 1]

        # Lags for all N segments (indices relative to lookback_steps: t0=11, -5m=10, -10m=9, -15m=8, -30m=5, -60m=0)
        spd_t0 = spd_win[11, :]
        spd_t_5m = spd_win[10, :]
        spd_t_10m = spd_win[9, :]
        spd_t_15m = spd_win[8, :]
        spd_t_30m = spd_win[5, :]
        spd_t_60m = spd_win[0, :]

        vol_t0 = vol_win[11, :]
        vol_t_5m = vol_win[10, :]
        vol_t_10m = vol_win[9, :]
        vol_t_15m = vol_win[8, :]
        vol_t_30m = vol_win[5, :]
        vol_t_60m = vol_win[0, :]

        occ_t0 = occ_win[11, :]
        occ_t_5m = occ_win[10, :]
        occ_t_15m = occ_win[8, :]
        occ_t_30m = occ_win[5, :]
        occ_t_60m = occ_win[0, :]

        # Rolling statistics (Speed)
        spd_mean_15m = np.mean(spd_win[9:, :], axis=0)
        spd_mean_30m = np.mean(spd_win[6:, :], axis=0)
        spd_mean_60m = np.mean(spd_win, axis=0)
        spd_std_30m = np.std(spd_win[6:, :], axis=0)
        spd_std_60m = np.std(spd_win, axis=0)
        spd_min_30m = np.min(spd_win[6:, :], axis=0)
        spd_max_30m = np.max(spd_win[6:, :], axis=0)

        # Rolling statistics (Volume)
        vol_mean_15m = np.mean(vol_win[9:, :], axis=0)
        vol_mean_30m = np.mean(vol_win[6:, :], axis=0)
        vol_mean_60m = np.mean(vol_win, axis=0)
        vol_std_30m = np.std(vol_win[6:, :], axis=0)
        vol_std_60m = np.std(vol_win, axis=0)
        vol_min_30m = np.min(vol_win[6:, :], axis=0)
        vol_max_30m = np.max(vol_win[6:, :], axis=0)

        # Momentum / Trend
        spd_delta_15m = spd_t0 - spd_t_15m
        spd_delta_30m = spd_t0 - spd_t_30m
        vol_delta_15m = vol_t0 - vol_t_15m
        vol_delta_30m = vol_t0 - vol_t_30m

        # Target extraction across N segments:
        # H15 = t + 3, H30 = t + 6, H60 = t + 12
        tgt_spd_h15 = tensor[t + HORIZON_STEPS["h15"], :, 2]
        tgt_spd_h30 = tensor[t + HORIZON_STEPS["h30"], :, 2]
        tgt_spd_h60 = tensor[t + HORIZON_STEPS["h60"], :, 2]

        tgt_vol_h15 = tensor[t + HORIZON_STEPS["h15"], :, 0]
        tgt_vol_h30 = tensor[t + HORIZON_STEPS["h30"], :, 0]
        tgt_vol_h60 = tensor[t + HORIZON_STEPS["h60"], :, 0]

        # Stack into block of shape (N, num_features) and (N, num_targets)
        # 1. Spatial segment IDs
        seg_col = np.array(segment_ids, dtype=np.float32)

        # Broadcast calendar features across all N segments
        cal_block = np.tile(cal_row, (N, 1))

        feature_block = np.column_stack([
            seg_col,
            # Speed Lags (6)
            spd_t0, spd_t_5m, spd_t_10m, spd_t_15m, spd_t_30m, spd_t_60m,
            # Volume Lags (6)
            vol_t0, vol_t_5m, vol_t_10m, vol_t_15m, vol_t_30m, vol_t_60m,
            # Occupancy Lags (5)
            occ_t0, occ_t_5m, occ_t_15m, occ_t_30m, occ_t_60m,
            # Speed Rolling (7)
            spd_mean_15m, spd_mean_30m, spd_mean_60m, spd_std_30m, spd_std_60m, spd_min_30m, spd_max_30m,
            # Volume Rolling (7)
            vol_mean_15m, vol_mean_30m, vol_mean_60m, vol_std_30m, vol_std_60m, vol_min_30m, vol_max_30m,
            # Momentum (4)
            spd_delta_15m, spd_delta_30m, vol_delta_15m, vol_delta_30m,
            # Calendar & Cyclical (8)
            cal_block,
        ])

        target_block = np.column_stack([
            tgt_spd_h15,
            tgt_spd_h30,
            tgt_spd_h60,
            tgt_vol_h15,
            tgt_vol_h30,
            tgt_vol_h60,
        ])

        X[sample_idx : sample_idx + N, :] = feature_block
        y[sample_idx : sample_idx + N, :] = target_block

        for n_i, s_id in enumerate(segment_ids):
            cutoff_ts_list.append(ts_cutoff)
            sample_seg_ids.append(s_id)
            sample_indices[sample_idx + n_i] = (t, n_i)

        sample_idx += N

    return SupervisedDataset(
        X=X,
        y=y,
        feature_names=FEATURE_NAMES,
        target_names=TARGET_NAMES,
        cutoff_timestamps=cutoff_ts_list,
        segment_ids=sample_seg_ids,
        sample_indices=sample_indices,
    )
