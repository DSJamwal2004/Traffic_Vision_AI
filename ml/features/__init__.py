"""
ml/features package.

Provides feature schema, temporal calendar extractions, causal lag & rolling builder,
and supervised dataset export for traffic forecasting.
"""
from ml.features.builder import (
    SupervisedDataset,
    build_supervised_dataset_from_tensor,
    extract_features_for_single_window,
)
from ml.features.io import (
    load_supervised_dataset,
    save_supervised_dataset,
)
from ml.features.schema import (
    DEFAULT_LOOKBACK_STEPS,
    FEATURE_DEFINITIONS,
    FEATURE_NAMES,
    HORIZON_STEPS,
    TARGET_NAMES,
    FeatureSpec,
    export_feature_schema_json,
)
from ml.features.temporal import (
    extract_calendar_feature_matrix,
    extract_single_timestamp_calendar_features,
)

__all__ = [
    "DEFAULT_LOOKBACK_STEPS",
    "FEATURE_DEFINITIONS",
    "FEATURE_NAMES",
    "FeatureSpec",
    "HORIZON_STEPS",
    "SupervisedDataset",
    "TARGET_NAMES",
    "build_supervised_dataset_from_tensor",
    "export_feature_schema_json",
    "extract_calendar_feature_matrix",
    "extract_features_for_single_window",
    "extract_single_timestamp_calendar_features",
    "load_supervised_dataset",
    "save_supervised_dataset",
]
