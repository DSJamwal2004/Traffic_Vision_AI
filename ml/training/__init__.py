"""
ml/training package.

Provides model wrappers, time-aware splitting, and experiment runner.
"""
from ml.training.models import (
    BaseForecastingModel,
    HistGradientBoostingModel,
    PersistenceModel,
    RandomForestModel,
    RidgeModel,
    SeasonalProfileModel,
)
from ml.training.runner import (
    ExperimentResult,
    run_full_benchmark_suite,
    run_single_experiment,
)
from ml.training.split import (
    ChronologicalSplit,
    time_aware_train_val_test_split,
)

__all__ = [
    "BaseForecastingModel",
    "ChronologicalSplit",
    "ExperimentResult",
    "HistGradientBoostingModel",
    "PersistenceModel",
    "RandomForestModel",
    "RidgeModel",
    "SeasonalProfileModel",
    "run_full_benchmark_suite",
    "run_single_experiment",
    "time_aware_train_val_test_split",
]
