"""
ml/tests/test_acquisition.py

Unit tests for dataset acquisition, checksum computation, and registry verification.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from ml.data.download_pems import (
    DATASET_REGISTRY,
    acquire_pems_dataset,
    compute_sha256,
)


class TestAcquisitionRegistry:
    def test_registry_contains_supported_datasets(self) -> None:
        assert "pems08" in DATASET_REGISTRY
        assert "pems04" in DATASET_REGISTRY

    def test_pems08_registry_metadata(self) -> None:
        pems08 = DATASET_REGISTRY["pems08"]
        assert "npz" in pems08
        assert "csv" in pems08
        assert len(pems08["npz"]["sha256"]) == 64
        assert len(pems08["csv"]["sha256"]) == 64
        assert pems08["npz"]["size_bytes"] > 0

    def test_invalid_dataset_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="Unknown dataset"):
            acquire_pems_dataset(dataset_name="non_existent_dataset")


class TestComputeSha256:
    def test_sha256_computation_correctness(self) -> None:
        with tempfile.NamedTemporaryFile("w", delete=False) as tmp:
            tmp.write("TrafficVision AI Test Content")
            tmp_path = Path(tmp.name)

        try:
            # Expected sha256 for 'TrafficVision AI Test Content'
            # echo -n "TrafficVision AI Test Content" | sha256sum -> 20ce99...
            import hashlib
            expected = hashlib.sha256(b"TrafficVision AI Test Content").hexdigest()
            actual = compute_sha256(tmp_path)
            assert actual == expected
        finally:
            tmp_path.unlink(missing_ok=True)
