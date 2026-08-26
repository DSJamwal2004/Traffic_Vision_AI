"""
ml/preprocessing/pipeline.py

End-to-end preprocessing pipeline for Caltrans PeMS traffic datasets.
Coordinates ingestion, unit conversion, cleaning, validation, temporal alignment, and artifact export.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np

from ml.preprocessing.cleaner import (
    clean_and_validate_tensor,
    convert_units_to_canonical,
)
from ml.preprocessing.io import (
    save_canonical_csv,
    save_canonical_npz,
    save_metadata_json,
)
from ml.preprocessing.schema import (
    CANONICAL_COLUMNS,
    DatasetProfile,
)
from ml.preprocessing.temporal import (
    generate_5min_timestamps,
    unroll_tensor_to_records,
    verify_temporal_continuity,
)

logger = logging.getLogger(__name__)


def build_dataset_profile(
    dataset_name: str,
    tensor: np.ndarray,
    timestamps: list[str],
    segment_ids: list[int | str],
    nan_count: int = 0,
    duplicate_count: int = 0,
) -> DatasetProfile:
    """Compute summary metrics and profile from a cleaned canonical 3D tensor."""
    T, N, F = tensor.shape
    total_records = T * N

    # Channel 0: Volume, Channel 1: Occupancy %, Channel 2: Speed km/h
    vol = tensor[..., 0]
    occ = tensor[..., 1]
    spd = tensor[..., 2]

    return DatasetProfile(
        dataset_name=dataset_name,
        num_timestamps=T,
        num_segments=N,
        total_records=total_records,
        start_time=timestamps[0],
        end_time=timestamps[-1],
        sampling_interval_minutes=5,
        columns=CANONICAL_COLUMNS,
        missing_values_count=nan_count,
        duplicate_records_count=duplicate_count,
        speed_min_kmh=round(float(np.min(spd)), 2),
        speed_max_kmh=round(float(np.max(spd)), 2),
        speed_mean_kmh=round(float(np.mean(spd)), 2),
        volume_min=round(float(np.min(vol)), 1),
        volume_max=round(float(np.max(vol)), 1),
        volume_mean=round(float(np.mean(vol)), 1),
        occupancy_min_percent=round(float(np.min(occ)), 3),
        occupancy_max_percent=round(float(np.max(occ)), 3),
        occupancy_mean_percent=round(float(np.mean(occ)), 3),
    )


def process_raw_pems_file(
    raw_npz_path: Path | str,
    output_dir: Path | str = "ml/data/processed",
    metadata_path: Path | str = "ml/data/dataset_metadata.json",
    start_time: str = "2016-07-01T00:00:00Z",
    export_csv_gz: bool = True,
) -> tuple[np.ndarray, DatasetProfile]:
    """
    Execute full preprocessing on raw PeMS NPZ file.

    Steps:
      1. Load raw (T, N, 3) tensor from NPZ.
      2. Convert raw units (mph -> km/h, occupancy ratio -> percentage).
      3. Clean & validate values (clip bounds, interpolate missing).
      4. Generate 5-minute continuous timestamps and verify monotonicity.
      5. Export canonical NPZ and compressed CSV.
      6. Generate and save DatasetProfile metadata JSON.

    Returns:
        (canonical_tensor, dataset_profile)
    """
    raw_path = Path(raw_npz_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Loading raw dataset from %s", raw_path)
    raw_data = np.load(raw_path)
    raw_tensor = raw_data["data"]
    T, N, F = raw_tensor.shape
    logger.info("Raw tensor dimensions: TimeSteps=%d, Segments=%d, Features=%d", T, N, F)

    # Unit conversion
    canonical_tensor = convert_units_to_canonical(raw_tensor, speed_in_mph=True, occupancy_as_ratio=True)

    # Cleaning & Validation
    cleaned_tensor, clean_report = clean_and_validate_tensor(canonical_tensor, interpolate_nans=True)
    logger.info("Cleaning report: %s", clean_report)

    # Generate timestamps & segment IDs
    timestamps = generate_5min_timestamps(start_time=start_time, num_steps=T, step_minutes=5)
    is_continuous, errors = verify_temporal_continuity(timestamps, expected_interval_minutes=5)
    if not is_continuous:
        raise ValueError(f"Timestamp continuity errors: {errors}")

    segment_ids = list(range(N))

    # Save canonical NPZ
    npz_out = out_dir / f"{raw_path.stem.lower()}_canonical.npz"
    save_canonical_npz(cleaned_tensor, timestamps, segment_ids, npz_out)
    logger.info("Saved canonical NPZ: %s", npz_out)

    # Optionally save compressed CSV
    if export_csv_gz:
        records = unroll_tensor_to_records(cleaned_tensor, timestamps, segment_ids)
        csv_out = out_dir / f"{raw_path.stem.lower()}_canonical.csv.gz"
        save_canonical_csv(records, csv_out, compress=True)
        logger.info("Saved canonical CSV.GZ: %s", csv_out)

    # Profile & metadata
    profile = build_dataset_profile(
        dataset_name=raw_path.stem.upper(),
        tensor=cleaned_tensor,
        timestamps=timestamps,
        segment_ids=segment_ids,
        nan_count=clean_report.nan_count,
        duplicate_count=0,
    )

    save_metadata_json(profile, metadata_path)
    logger.info("Saved dataset metadata: %s", metadata_path)

    return cleaned_tensor, profile


def create_sample_dataset(
    raw_npz_path: Path | str,
    output_dir: Path | str = "ml/data/sample",
    num_segments: int = 5,
    num_steps: int = 288,  # 288 steps * 5 min = 24 hours (1 full day)
    start_time: str = "2016-07-01T00:00:00Z",
) -> tuple[Path, Path, Path]:
    """
    Generate a small, deterministic, sanitized sample dataset for CI testing.

    Args:
        raw_npz_path: Source raw NPZ file.
        output_dir: Output sample directory.
        num_segments: Number of detector segments to sample (default: 5).
        num_steps: Number of time steps to sample (default: 288 = 1 full day).
        start_time: Start timestamp.

    Returns:
        (sample_csv_path, sample_npz_path, sample_metadata_path)
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_data = np.load(raw_npz_path)
    raw_tensor = raw_data["data"][:num_steps, :num_segments, :]

    # Convert & clean
    canonical_sample = convert_units_to_canonical(raw_tensor, speed_in_mph=True, occupancy_as_ratio=True)
    cleaned_sample, _ = clean_and_validate_tensor(canonical_sample, interpolate_nans=True)

    timestamps = generate_5min_timestamps(start_time=start_time, num_steps=num_steps, step_minutes=5)
    segment_ids = list(range(num_segments))

    # Save sample NPZ
    sample_npz = out_dir / "pems08_sample.npz"
    save_canonical_npz(cleaned_sample, timestamps, segment_ids, sample_npz)

    # Save sample CSV (uncompressed for easy readability in CI)
    records = unroll_tensor_to_records(cleaned_sample, timestamps, segment_ids)
    sample_csv = out_dir / "pems08_sample.csv"
    save_canonical_csv(records, sample_csv, compress=False)

    # Save sample metadata
    profile = build_dataset_profile(
        dataset_name="PEMS08_SAMPLE",
        tensor=cleaned_sample,
        timestamps=timestamps,
        segment_ids=segment_ids,
        nan_count=0,
        duplicate_count=0,
    )
    sample_meta = out_dir / "pems08_sample_metadata.json"
    save_metadata_json(profile, sample_meta)

    logger.info("Sample dataset created at %s (%d records)", out_dir, len(records))
    return sample_csv, sample_npz, sample_meta
