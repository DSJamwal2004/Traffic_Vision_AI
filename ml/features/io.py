"""
ml/features/io.py

I/O utilities for saving and loading supervised traffic forecasting datasets.
Supports compressed NPZ and JSON metadata export.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from ml.features.builder import SupervisedDataset
from ml.features.schema import FEATURE_NAMES, TARGET_NAMES


def save_supervised_dataset(
    dataset: SupervisedDataset,
    output_path: Path | str,
    metadata_path: Path | str | None = None,
) -> Path:
    """Save supervised (X, y) dataset to compressed NPZ archive with metadata."""
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    np.savez_compressed(
        dst,
        X=dataset.X,
        y=dataset.y,
        feature_names=np.array(dataset.feature_names, dtype=object),
        target_names=np.array(dataset.target_names, dtype=object),
        cutoff_timestamps=np.array(dataset.cutoff_timestamps, dtype=object),
        segment_ids=np.array(dataset.segment_ids, dtype=np.int32),
        sample_indices=dataset.sample_indices,
    )

    if metadata_path:
        meta_dst = Path(metadata_path)
        meta_dst.parent.mkdir(parents=True, exist_ok=True)
        meta_data = {
            "num_samples": int(dataset.X.shape[0]),
            "num_features": int(dataset.X.shape[1]),
            "num_targets": int(dataset.y.shape[1]),
            "feature_names": dataset.feature_names,
            "target_names": dataset.target_names,
            "start_cutoff": dataset.cutoff_timestamps[0] if dataset.cutoff_timestamps else None,
            "end_cutoff": dataset.cutoff_timestamps[-1] if dataset.cutoff_timestamps else None,
            "unique_segments": len(set(dataset.segment_ids)),
        }
        with open(meta_dst, "w", encoding="utf-8") as f:
            json.dump(meta_data, f, indent=2)

    return dst


def load_supervised_dataset(input_path: Path | str) -> SupervisedDataset:
    """Load SupervisedDataset from compressed NPZ archive."""
    src = Path(input_path)
    data = np.load(src, allow_pickle=True)
    return SupervisedDataset(
        X=data["X"],
        y=data["y"],
        feature_names=list(data["feature_names"]),
        target_names=list(data["target_names"]),
        cutoff_timestamps=list(data["cutoff_timestamps"]),
        segment_ids=list(data["segment_ids"]),
        sample_indices=data["sample_indices"],
    )
