"""
ml/features/pune_builder.py

Dataset builder for Indian Heterogeneous Traffic Flow Forecasting (Pune dataset).
Constructs leakage-free causal features and future multi-horizon targets respecting morning peak session boundaries.
Strictly forbids bridging across overnight gaps.
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from ml.data.adapters.pune_adapter import PuneAdapter
from ml.features.pune_schema import (
    LOOKBACK_STEPS,
    PUNE_APPROACHES,
    PUNE_DIRECTIONS,
    PUNE_FEATURE_NAMES,
    PUNE_TARGET_NAMES,
)

logger = logging.getLogger(__name__)


def extract_features_for_pune_window(
    flow_window: np.ndarray,  # shape (6, 5) -> cols: [total, motorbike, car, truck, bus]
    cutoff_timestamp: str,
    approach_name: str,
    direction_name: str,
) -> np.ndarray:
    """
    Extract 30 Pune-specific features from a 6-step (30-minute) lookback window.

    Window rows: 0 (t - 25m), 1 (t - 20m), 2 (t - 15m), 3 (t - 10m), 4 (t - 5m), 5 (t0).
    """
    if flow_window.shape != (LOOKBACK_STEPS, 5):
        raise ValueError(f"Expected flow_window shape ({LOOKBACK_STEPS}, 5), got {flow_window.shape}")

    total_series = flow_window[:, 0]
    mb_series = flow_window[:, 1]
    car_series = flow_window[:, 2]
    truck_series = flow_window[:, 3]
    bus_series = flow_window[:, 4]

    approach_idx = float(PUNE_APPROACHES.index(approach_name)) if approach_name in PUNE_APPROACHES else 0.0
    direction_idx = float(PUNE_DIRECTIONS.index(direction_name)) if direction_name in PUNE_DIRECTIONS else 0.0

    t0_total = float(total_series[5])
    t0_mb = float(mb_series[5])
    t0_car = float(car_series[5])
    t0_truck = float(truck_series[5])
    t0_bus = float(bus_series[5])

    denom = max(t0_total, 1.0)
    mb_ratio = t0_mb / denom
    car_ratio = t0_car / denom
    heavy_ratio = (t0_truck + t0_bus) / denom

    dt = datetime.fromisoformat(cutoff_timestamp.replace("Z", "+00:00"))
    hour = float(dt.hour)
    minute = float(dt.minute)
    session_minute = (hour - 9.0) * 60.0 + minute  # minutes since session start at 09:00
    dow = float(dt.weekday())

    feats = [
        approach_idx,
        direction_idx,
        # Total flow lags (5)
        t0_total,
        float(total_series[4]),  # t - 5m
        float(total_series[3]),  # t - 10m
        float(total_series[2]),  # t - 15m
        float(total_series[0]),  # t - 25/30m
        # Class-specific lags (10)
        t0_mb,
        float(mb_series[4]),     # mb t - 5m
        float(mb_series[2]),     # mb t - 15m
        t0_car,
        float(car_series[4]),    # car t - 5m
        float(car_series[2]),    # car t - 15m
        t0_truck,
        float(truck_series[4]),  # truck t - 5m
        t0_bus,
        float(bus_series[4]),    # bus t - 5m
        # Modal composition ratios (3)
        mb_ratio,
        car_ratio,
        heavy_ratio,
        # Rolling stats within session (5)
        float(np.mean(total_series[-3:])),  # mean 15m (3 steps)
        float(np.mean(total_series)),       # mean 30m (6 steps)
        float(np.std(total_series)),        # std 30m
        float(np.min(total_series)),        # min 30m
        float(np.max(total_series)),        # max 30m
        # Momentum deltas (2)
        float(total_series[5] - total_series[2]),  # delta 15m
        float(total_series[5] - total_series[0]),  # delta 30m
        # Session temporal / calendar (3)
        session_minute,
        hour,
        dow,
    ]

    assert len(feats) == len(PUNE_FEATURE_NAMES), f"Feature length mismatch: {len(feats)} != {len(PUNE_FEATURE_NAMES)}"
    return np.array(feats, dtype=np.float64)


class PuneDatasetBuilder:
    """Builds supervised datasets from Pune raw data respecting session boundaries."""

    def __init__(self, raw_zip_path: Path | str = "ml/data/raw/india/traffic.zip") -> None:
        self.raw_zip_path = Path(raw_zip_path)
        self.adapter = PuneAdapter()

    def build_supervised_dataset(
        self,
        output_npz_path: Path | str | None = "ml/data/processed/pune_supervised.npz",
    ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
        """
        Build supervised feature and target matrices for all Pune morning sessions.

        Returns:
            X: 2D array of shape (N, 30)
            Y: 2D array of shape (N, 6)
            metadata: dict with split indices, session dates, feature/target schemas.
        """
        logger.info("Ingesting raw Pune dataset from %s...", self.raw_zip_path)
        records = self.adapter.to_canonical(
            self.raw_zip_path,
            include_per_class=True,
            include_per_direction=True,
        )

        # 1. Group records into dense grid: (session_date, segment_id, direction) -> {ts_iso: counts}
        # Class counts: [total, motorbike, car, truck, bus]
        grid: dict[tuple[str, str, str], dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))

        for r in records:
            date_str = r.timestamp.split("T")[0]
            session_key = (date_str, r.segment_id, r.direction)
            grid[session_key][r.timestamp][r.vehicle_class] = r.vehicle_count

        all_dates = sorted(list(set(k[0] for k in grid.keys())))
        logger.info("Found %d distinct session dates across Pune dataset: %s", len(all_dates), all_dates)

        X_rows: list[np.ndarray] = []
        Y_rows: list[list[float]] = []
        sample_meta: list[dict[str, Any]] = []

        # Standard morning 5-min intervals: 09:00 to 12:00 (37 intervals)
        expected_times: list[tuple[int, int]] = []
        for h in range(9, 13):
            for m in range(0, 60, 5):
                if h == 12 and m > 0:
                    break
                expected_times.append((h, m))

        for date_str in all_dates:
            session_timestamps = [f"{date_str}T{h:02d}:{m:02d}:00Z" for h, m in expected_times]
            T = len(session_timestamps)  # 37 steps

            for segment_id in PUNE_APPROACHES:
                for direction in PUNE_DIRECTIONS:
                    session_key = (date_str, segment_id, direction)
                    ts_dict = grid.get(session_key, {})

                    # Build dense matrix of shape (37, 5) for this session
                    session_matrix = np.zeros((T, 5), dtype=np.float64)
                    for t_idx, ts_iso in enumerate(session_timestamps):
                        counts = ts_dict.get(ts_iso, {})
                        tot = counts.get("all", 0.0)
                        mb = counts.get("motorbike", 0.0)
                        car = counts.get("car", 0.0)
                        truck = counts.get("truck", 0.0)
                        bus = counts.get("bus", 0.0)
                        session_matrix[t_idx] = [tot, mb, car, truck, bus]

                    # Extract sliding windows strictly within the 37-step session
                    # Lookback: 6 steps (indices t0-5 to t0)
                    # Horizons: h15 (+3 steps), h30 (+6 steps)
                    # Valid t0 range: 5 to 30 (inclusive)
                    for t0 in range(LOOKBACK_STEPS - 1, T - 6):
                        flow_window = session_matrix[t0 - (LOOKBACK_STEPS - 1) : t0 + 1]  # shape (6, 5)
                        cutoff_ts = session_timestamps[t0]

                        # Features
                        feats = extract_features_for_pune_window(
                            flow_window=flow_window,
                            cutoff_timestamp=cutoff_ts,
                            approach_name=segment_id,
                            direction_name=direction,
                        )

                        # Future Targets at t0 + 3 (15m) and t0 + 6 (30m)
                        tot_h15 = session_matrix[t0 + 3, 0]
                        tot_h30 = session_matrix[t0 + 6, 0]
                        mb_h15 = session_matrix[t0 + 3, 1]
                        car_h15 = session_matrix[t0 + 3, 2]
                        bus_h15 = session_matrix[t0 + 3, 4]
                        truck_h15 = session_matrix[t0 + 3, 3]

                        targets = [tot_h15, tot_h30, mb_h15, car_h15, bus_h15, truck_h15]

                        X_rows.append(feats)
                        Y_rows.append(targets)
                        sample_meta.append({
                            "session_date": date_str,
                            "segment_id": segment_id,
                            "direction": direction,
                            "cutoff_timestamp": cutoff_ts,
                            "target_h15_timestamp": session_timestamps[t0 + 3],
                            "target_h30_timestamp": session_timestamps[t0 + 6],
                        })

        X = np.array(X_rows, dtype=np.float64)
        Y = np.array(Y_rows, dtype=np.float64)

        logger.info("Extracted %d supervised Pune samples (X shape: %s, Y shape: %s).", len(X), X.shape, Y.shape)

        # Compute chronological split indices across session dates:
        # Days 1-5 (2023-01-11 to 2023-01-15) -> Train
        # Days 6-7 (2023-01-16 to 2023-01-17) -> Validation
        # Day 8    (2023-01-18)              -> Test
        train_dates = set(all_dates[:5])
        val_dates = set(all_dates[5:7])
        test_dates = set(all_dates[7:])

        train_indices = [i for i, m in enumerate(sample_meta) if m["session_date"] in train_dates]
        val_indices = [i for i, m in enumerate(sample_meta) if m["session_date"] in val_dates]
        test_indices = [i for i, m in enumerate(sample_meta) if m["session_date"] in test_dates]

        meta = {
            "total_samples": len(X),
            "feature_names": PUNE_FEATURE_NAMES,
            "target_names": PUNE_TARGET_NAMES,
            "session_dates": all_dates,
            "train_dates": sorted(list(train_dates)),
            "val_dates": sorted(list(val_dates)),
            "test_dates": sorted(list(test_dates)),
            "train_count": len(train_indices),
            "val_count": len(val_indices),
            "test_count": len(test_indices),
            "sample_meta": sample_meta,
        }

        if output_npz_path:
            out_p = Path(output_npz_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(
                out_p,
                X=X,
                Y=Y,
                train_indices=np.array(train_indices, dtype=np.int64),
                val_indices=np.array(val_indices, dtype=np.int64),
                test_indices=np.array(test_indices, dtype=np.int64),
            )
            meta_path = out_p.with_name(f"{out_p.stem}_metadata.json")
            # Save lightweight metadata summary
            summary_meta = {k: v for k, v in meta.items() if k != "sample_meta"}
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(summary_meta, f, indent=2)
            logger.info("Saved Pune supervised dataset to %s and metadata to %s.", out_p, meta_path)

        return X, Y, meta
