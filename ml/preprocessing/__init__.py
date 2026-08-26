"""
ml/preprocessing package.

Provides preprocessing, data cleaning, unit conversion, temporal alignment,
and I/O utilities for Traffic Vision AI machine learning pipelines.
"""
from ml.preprocessing.cleaner import (
    CleaningReport,
    check_missing_and_infinite,
    clean_and_validate_tensor,
    convert_units_to_canonical,
)
from ml.preprocessing.io import (
    load_canonical_csv,
    load_canonical_npz,
    save_canonical_csv,
    save_canonical_npz,
    save_metadata_json,
)
from ml.preprocessing.pipeline import (
    build_dataset_profile,
    create_sample_dataset,
    process_raw_pems_file,
)
from ml.preprocessing.schema import (
    CANONICAL_COLUMNS,
    COL_OCCUPANCY,
    COL_SEGMENT_ID,
    COL_SPEED,
    COL_TIMESTAMP,
    COL_VOLUME,
    DatasetProfile,
    MPH_TO_KMH,
    SAMPLING_INTERVAL_MINUTES,
)
from ml.preprocessing.temporal import (
    generate_5min_timestamps,
    group_by_segment,
    unroll_tensor_to_records,
    verify_temporal_continuity,
)

__all__ = [
    "CANONICAL_COLUMNS",
    "COL_OCCUPANCY",
    "COL_SEGMENT_ID",
    "COL_SPEED",
    "COL_TIMESTAMP",
    "COL_VOLUME",
    "CleaningReport",
    "DatasetProfile",
    "MPH_TO_KMH",
    "SAMPLING_INTERVAL_MINUTES",
    "build_dataset_profile",
    "check_missing_and_infinite",
    "clean_and_validate_tensor",
    "convert_units_to_canonical",
    "create_sample_dataset",
    "generate_5min_timestamps",
    "group_by_segment",
    "load_canonical_csv",
    "load_canonical_npz",
    "process_raw_pems_file",
    "save_canonical_csv",
    "save_canonical_npz",
    "save_metadata_json",
    "unroll_tensor_to_records",
    "verify_temporal_continuity",
]
