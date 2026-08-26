"""
ml/preprocessing/io.py

I/O operations for canonical traffic datasets.
Supports CSV, Gzip-compressed CSV, and structured NPZ formats.
"""
from __future__ import annotations

import csv
import gzip
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from ml.preprocessing.schema import (
    CANONICAL_COLUMNS,
    COL_OCCUPANCY,
    COL_SEGMENT_ID,
    COL_SPEED,
    COL_TIMESTAMP,
    COL_VOLUME,
    DatasetProfile,
)


def save_canonical_csv(
    records: Sequence[dict[str, Any]],
    output_path: Path | str,
    compress: bool = False,
) -> Path:
    """
    Save flat traffic records to CSV (or .csv.gz).

    Args:
        records: List of record dicts.
        output_path: Destination path.
        compress: If True and path does not end in .gz, append .gz and compress.

    Returns:
        Path of written file.
    """
    dest = Path(output_path)
    if compress and not str(dest).endswith(".gz"):
        dest = dest.with_suffix(dest.suffix + ".gz")

    dest.parent.mkdir(parents=True, exist_ok=True)

    if str(dest).endswith(".gz"):
        with gzip.open(dest, "wt", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CANONICAL_COLUMNS)
            writer.writeheader()
            writer.writerows(records)
    else:
        with open(dest, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CANONICAL_COLUMNS)
            writer.writeheader()
            writer.writerows(records)

    return dest


def load_canonical_csv(
    input_path: Path | str,
) -> list[dict[str, Any]]:
    """
    Load traffic records from CSV or .csv.gz file.

    Args:
        input_path: Source path.

    Returns:
        List of parsed records with typed numeric fields.
    """
    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Input file not found: {src}")

    records: list[dict[str, Any]] = []

    open_fn = gzip.open if str(src).endswith(".gz") else open
    with open_fn(src, "rt", encoding="utf-8") as f:  # type: ignore[operator]
        reader = csv.DictReader(f)
        for row in reader:
            records.append({
                COL_TIMESTAMP: row[COL_TIMESTAMP],
                COL_SEGMENT_ID: int(row[COL_SEGMENT_ID]) if row[COL_SEGMENT_ID].isdigit() else row[COL_SEGMENT_ID],
                COL_SPEED: float(row[COL_SPEED]),
                COL_VOLUME: float(row[COL_VOLUME]),
                COL_OCCUPANCY: float(row[COL_OCCUPANCY]),
            })

    return records


def save_canonical_npz(
    tensor: np.ndarray,
    timestamps: Sequence[str],
    segment_ids: Sequence[int | str],
    output_path: Path | str,
) -> Path:
    """
    Save 3D cleaned tensor (T, N, 3) along with timestamps and segment_ids to NPZ.
    """
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    np.savez_compressed(
        dest,
        data=tensor,
        timestamps=np.array(timestamps, dtype=object),
        segment_ids=np.array(segment_ids, dtype=object),
        channels=np.array(["volume", "occupancy_percent", "average_speed_kmh"]),
    )
    return dest


def load_canonical_npz(
    input_path: Path | str,
) -> tuple[np.ndarray, list[str], list[int | str]]:
    """
    Load canonical 3D tensor, timestamps, and segment IDs from NPZ.
    """
    src = Path(input_path)
    data = np.load(src, allow_pickle=True)
    tensor = data["data"]
    timestamps = list(data["timestamps"])
    segment_ids = list(data["segment_ids"])
    return tensor, timestamps, segment_ids


def save_metadata_json(
    profile: DatasetProfile,
    output_path: Path | str,
) -> Path:
    """Serialize DatasetProfile dataclass to formatted JSON."""
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "dataset_name": profile.dataset_name,
        "num_timestamps": profile.num_timestamps,
        "num_segments": profile.num_segments,
        "total_records": profile.total_records,
        "start_time": profile.start_time,
        "end_time": profile.end_time,
        "sampling_interval_minutes": profile.sampling_interval_minutes,
        "columns": profile.columns,
        "missing_values_count": profile.missing_values_count,
        "duplicate_records_count": profile.duplicate_records_count,
        "statistics": {
            "speed_kmh": {
                "min": profile.speed_min_kmh,
                "max": profile.speed_max_kmh,
                "mean": round(profile.speed_mean_kmh, 2),
                "unit": "km/h",
            },
            "volume_count": {
                "min": profile.volume_min,
                "max": profile.volume_max,
                "mean": round(profile.volume_mean, 2),
                "unit": "vehicles_per_5min",
            },
            "occupancy_percent": {
                "min": profile.occupancy_min_percent,
                "max": profile.occupancy_max_percent,
                "mean": round(profile.occupancy_mean_percent, 2),
                "unit": "percent",
            },
        },
    }

    with open(dest, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    return dest
