"""
ml/training/models.py

Model wrappers for baseline and candidate ML forecasting models.
Includes Persistence, Seasonal Historical Profile, Ridge, Random Forest, and HistGradientBoosting.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from ml.features.schema import FEATURE_NAMES


class BaseForecastingModel(ABC):
    """Abstract interface for forecasting models."""

    @abstractmethod
    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> BaseForecastingModel:
        """Fit model on training data."""
        ...

    @abstractmethod
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Generate forecasts."""
        ...


class PersistenceModel(BaseForecastingModel):
    """
    Naive persistence baseline: Predicts the current t0 value for all future horizons.
    """

    def __init__(self, target_type: str = "speed") -> None:
        self.target_type = target_type
        feature_name = "speed_t0" if target_type == "speed" else "volume_t0"
        self.feature_idx = FEATURE_NAMES.index(feature_name)

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> PersistenceModel:
        # Persistence has no parameters to fit
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return X[:, self.feature_idx].copy()


class SeasonalProfileModel(BaseForecastingModel):
    """
    Historical seasonal profile baseline:
    Predicts the mean target value for the same segment, day of week, and 5-min time bucket.
    CRITICAL: Fit ONLY on training data.
    """

    def __init__(self) -> None:
        self.lookup_table: dict[tuple[int, int, int, int], float] = {}
        self.segment_time_fallback: dict[tuple[int, int, int], float] = {}
        self.segment_fallback: dict[int, float] = {}
        self.global_mean: float = 0.0

        self.seg_idx = FEATURE_NAMES.index("segment_id")
        self.hour_idx = FEATURE_NAMES.index("hour_of_day")
        self.dow_idx = FEATURE_NAMES.index("day_of_week")

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> SeasonalProfileModel:
        self.global_mean = float(np.mean(y_train))

        # Build multidimensional lookup table from training data
        seg_ids = X_train[:, self.seg_idx].astype(int)
        hours = X_train[:, self.hour_idx].astype(int)
        dows = X_train[:, self.dow_idx].astype(int)

        # Accumulators
        table_sums: dict[tuple[int, int, int], float] = {}
        table_counts: dict[tuple[int, int, int], int] = {}

        seg_sums: dict[int, float] = {}
        seg_counts: dict[int, int] = {}

        for i in range(len(y_train)):
            k = (seg_ids[i], dows[i], hours[i])
            val = float(y_train[i])

            table_sums[k] = table_sums.get(k, 0.0) + val
            table_counts[k] = table_counts.get(k, 0) + 1

            s = seg_ids[i]
            seg_sums[s] = seg_sums.get(s, 0.0) + val
            seg_counts[s] = seg_counts.get(s, 0) + 1

        self.lookup_table = {k: table_sums[k] / table_counts[k] for k in table_sums}
        self.segment_fallback = {s: seg_sums[s] / seg_counts[s] for s in seg_sums}
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        seg_ids = X[:, self.seg_idx].astype(int)
        hours = X[:, self.hour_idx].astype(int)
        dows = X[:, self.dow_idx].astype(int)

        preds = np.empty(len(X), dtype=np.float64)
        for i in range(len(X)):
            k = (seg_ids[i], dows[i], hours[i])
            if k in self.lookup_table:
                preds[i] = self.lookup_table[k]
            elif seg_ids[i] in self.segment_fallback:
                preds[i] = self.segment_fallback[seg_ids[i]]
            else:
                preds[i] = self.global_mean

        return preds


class RidgeModel(BaseForecastingModel):
    """
    Linear Ridge regression baseline with standard feature scaling.
    Scaler is fit strictly on training features.
    """

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.scaler = StandardScaler()
        self.model = Ridge(alpha=alpha, random_state=42)

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> RidgeModel:
        X_scaled = self.scaler.fit_transform(X_train)
        self.model.fit(X_scaled, y_train)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled)


class RandomForestModel(BaseForecastingModel):
    """
    Leakage-free Random Forest regressor candidate.
    """

    def __init__(
        self,
        n_estimators: int = 50,
        max_depth: int = 16,
        max_features: str = "sqrt",
        random_state: int = 42,
    ) -> None:
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.max_features = max_features
        self.random_state = random_state
        self.model = RandomForestRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            max_features=max_features,
            random_state=random_state,
            n_jobs=-1,
        )

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> RandomForestModel:
        self.model.fit(X_train, y_train)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict(X)


class HistGradientBoostingModel(BaseForecastingModel):
    """
    Fast, histogram-based Gradient Boosted Decision Tree (GBDT) candidate.
    Native scikit-learn implementation modeled on LightGBM.
    """

    def __init__(
        self,
        max_iter: int = 100,
        learning_rate: float = 0.1,
        max_leaf_nodes: int = 31,
        min_samples_leaf: int = 20,
        random_state: int = 42,
    ) -> None:
        self.max_iter = max_iter
        self.learning_rate = learning_rate
        self.max_leaf_nodes = max_leaf_nodes
        self.min_samples_leaf = min_samples_leaf
        self.random_state = random_state
        self.model = HistGradientBoostingRegressor(
            max_iter=max_iter,
            learning_rate=learning_rate,
            max_leaf_nodes=max_leaf_nodes,
            min_samples_leaf=min_samples_leaf,
            random_state=random_state,
        )

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> HistGradientBoostingModel:
        self.model.fit(X_train, y_train)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict(X)
