"""
ml/tests/test_india_acquisition.py

Unit tests for India dataset registry, checksum verification, and acquisition utilities.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from ml.data.download_india import (
    PUNE_DATASET_REGISTRY,
    compute_sha256,
)


class TestIndiaAcquisitionRegistry:
    def test_pune_registry_contains_required_keys(self) -> None:
        assert "data_dictionary" in PUNE_DATASET_REGISTRY
        assert "traffic_archive" in PUNE_DATASET_REGISTRY
        assert "readme" in PUNE_DATASET_REGISTRY

    def test_pune_registry_checksum_lengths(self) -> None:
        for key, meta in PUNE_DATASET_REGISTRY.items():
            assert "url" in meta
            assert "filename" in meta
            assert "sha256" in meta
            assert len(meta["sha256"]) == 64, f"Invalid SHA-256 for {key}"

    def test_compute_sha256_matches_known_string(self) -> None:
        with tempfile.NamedTemporaryFile("w", delete=False) as tmp:
            tmp.write("IndiaTrafficVision2023")
            tmp_path = Path(tmp.name)

        try:
            import hashlib
            expected = hashlib.sha256(b"IndiaTrafficVision2023").hexdigest()
            actual = compute_sha256(tmp_path)
            assert actual == expected
        finally:
            tmp_path.unlink(missing_ok=True)
