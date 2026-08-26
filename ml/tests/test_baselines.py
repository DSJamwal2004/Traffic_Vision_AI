"""
ml/tests/test_baselines.py

Unit tests for Persistence, Seasonal Historical Profile, and Ridge baseline models.
"""
from __future__ import annotations

import numpy as np
import pytest

from ml.features.schema import FEATURE_NAMES
from ml.training.models import (
    HistGradientBoostingModel,
    PersistenceModel,
    RandomForestModel,
    RidgeModel,
    SeasonalProfileModel,
)


@pytest.fixture
def mock_tabular_data() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Generate synthetic feature and target arrays matching 44 canonical features.
    """
    np.random.seed(42)
    N_train = 200
    N_test = 50
    F = len(FEATURE_NAMES)

    X_train = np.random.uniform(10.0, 100.0, (N_train, F)).astype(np.float32)
    # Set segment_id (col 0)
    X_train[:, 0] = np.random.choice([0, 1, 2], N_train)
    # Set hour_of_day (col 36), day_of_week (col 37)
    X_train[:, 36] = np.random.choice(range(24), N_train)
    X_train[:, 37] = np.random.choice(range(7), N_train)

    y_train = X_train[:, FEATURE_NAMES.index("speed_t0")] * 0.9 + np.random.normal(0, 2, N_train)

    X_test = np.random.uniform(10.0, 100.0, (N_test, F)).astype(np.float32)
    X_test[:, 0] = np.random.choice([0, 1, 2], N_test)
    X_test[:, 36] = np.random.choice(range(24), N_test)
    X_test[:, 37] = np.random.choice(range(7), N_test)
    y_test = X_test[:, FEATURE_NAMES.index("speed_t0")] * 0.9 + np.random.normal(0, 2, N_test)

    return X_train, y_train, X_test, y_test


class TestBaselinesAndModels:
    def test_persistence_model_predicts_exact_t0(
        self, mock_tabular_data: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
    ) -> None:
        X_train, y_train, X_test, y_test = mock_tabular_data
        model = PersistenceModel(target_type="speed")
        model.fit(X_train, y_train)

        preds = model.predict(X_test)
        expected = X_test[:, FEATURE_NAMES.index("speed_t0")]
        np.testing.assert_allclose(preds, expected)

    def test_seasonal_profile_uses_train_only(
        self, mock_tabular_data: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
    ) -> None:
        X_train, y_train, X_test, y_test = mock_tabular_data
        model = SeasonalProfileModel()
        model.fit(X_train, y_train)

        preds = model.predict(X_test)
        assert len(preds) == len(X_test)
        assert not np.isnan(preds).any()
        # All predictions must be within the bounds of train y
        assert np.all(preds >= np.min(y_train) - 1e-5)
        assert np.all(preds <= np.max(y_train) + 1e-5)

    def test_ridge_model_fit_and_predict(
        self, mock_tabular_data: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
    ) -> None:
        X_train, y_train, X_test, y_test = mock_tabular_data
        model = RidgeModel(alpha=1.0)
        model.fit(X_train, y_train)

        preds = model.predict(X_test)
        assert len(preds) == len(X_test)
        assert not np.isnan(preds).any()

    def test_tree_models_fit_and_predict(
        self, mock_tabular_data: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
    ) -> None:
        X_train, y_train, X_test, y_test = mock_tabular_data

        rf = RandomForestModel(n_estimators=5, max_depth=4)
        rf.fit(X_train, y_train)
        rf_preds = rf.predict(X_test)
        assert len(rf_preds) == len(X_test)

        hgb = HistGradientBoostingModel(max_iter=10, max_leaf_nodes=15)
        hgb.fit(X_train, y_train)
        hgb_preds = hgb.predict(X_test)
        assert len(hgb_preds) == len(X_test)
