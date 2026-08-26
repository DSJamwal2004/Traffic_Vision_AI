"""
ml/tests/test_artifacts.py

Unit tests for model artifacts loading, schema verification, and model card metadata validation.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pytest

from ml.features.schema import FEATURE_NAMES

EXPECTED_MODELS = [
    "speed_model_h15_v1",
    "speed_model_h30_v1",
    "speed_model_h60_v1",
    "volume_model_h15_v1",
    "volume_model_h30_v1",
    "volume_model_h60_v1",
    "congestion_model_h15_v1",
]


class TestModelArtifacts:
    @pytest.mark.parametrize("model_base_name", EXPECTED_MODELS)
    def test_artifact_files_exist(self, model_base_name: str) -> None:
        art_dir = Path("ml/artifacts")
        model_file = art_dir / f"{model_base_name}.joblib"
        card_file = art_dir / f"model_card_{model_base_name}.json"

        assert model_file.exists(), f"Missing artifact: {model_file}"
        assert card_file.exists(), f"Missing model card: {card_file}"

    @pytest.mark.parametrize("model_base_name", EXPECTED_MODELS)
    def test_artifact_loading_and_inference(self, model_base_name: str) -> None:
        art_dir = Path("ml/artifacts")
        model_file = art_dir / f"{model_base_name}.joblib"
        model = joblib.load(model_file)

        # Mock sample of 5 rows x 44 canonical features
        X_mock = np.random.uniform(10.0, 100.0, (5, len(FEATURE_NAMES))).astype(np.float32)
        preds = model.predict(X_mock)
        assert len(preds) == 5

    @pytest.mark.parametrize("model_base_name", EXPECTED_MODELS)
    def test_model_card_metadata_content(self, model_base_name: str) -> None:
        art_dir = Path("ml/artifacts")
        card_file = art_dir / f"model_card_{model_base_name}.json"

        with open(card_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        required_keys = [
            "model_name", "model_version", "target_name", "target_type",
            "horizon_minutes", "algorithm", "hyperparameters", "feature_schema_version",
            "feature_names", "dataset_name", "validation_metrics", "test_metrics",
            "training_time_sec", "inference_latency_ms_per_1k", "software_versions"
        ]
        for k in required_keys:
            assert k in data, f"Key {k} missing in {card_file}"

        assert len(data["feature_names"]) == 44
        assert data["feature_names"] == FEATURE_NAMES
