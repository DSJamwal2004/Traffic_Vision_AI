"""
ml/tests/test_io_determinism.py

Unit tests for I/O operations, sample dataset integrity, and deterministic reproducibility.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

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
)
from ml.preprocessing.schema import (
    CANONICAL_COLUMNS,
    COL_OCCUPANCY,
    COL_SEGMENT_ID,
    COL_SPEED,
    COL_TIMESTAMP,
    COL_VOLUME,
    DatasetProfile,
)


class TestIOOperations:
    def test_csv_save_and_load_roundtrip(self) -> None:
        records = [
            {COL_TIMESTAMP: "2016-07-01T00:00:00Z", COL_SEGMENT_ID: 0, COL_SPEED: 100.5, COL_VOLUME: 250.0, COL_OCCUPANCY: 7.5},
            {COL_TIMESTAMP: "2016-07-01T00:05:00Z", COL_SEGMENT_ID: 0, COL_SPEED: 98.2, COL_VOLUME: 260.0, COL_OCCUPANCY: 8.1},
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "test.csv"
            save_canonical_csv(records, csv_path, compress=False)
            loaded = load_canonical_csv(csv_path)

            assert len(loaded) == 2
            assert loaded[0][COL_TIMESTAMP] == records[0][COL_TIMESTAMP]
            assert loaded[0][COL_SPEED] == pytest.approx(100.5)
            assert loaded[0][COL_VOLUME] == pytest.approx(250.0)

    def test_csv_gz_compressed_roundtrip(self) -> None:
        records = [
            {COL_TIMESTAMP: "2016-07-01T00:00:00Z", COL_SEGMENT_ID: 1, COL_SPEED: 88.0, COL_VOLUME: 150.0, COL_OCCUPANCY: 5.0},
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_gz_path = Path(tmp_dir) / "test.csv.gz"
            save_canonical_csv(records, csv_gz_path, compress=True)
            assert csv_gz_path.exists()

            loaded = load_canonical_csv(csv_gz_gz := csv_gz_path)
            assert len(loaded) == 1
            assert loaded[0][COL_SPEED] == pytest.approx(88.0)

    def test_npz_save_and_load_roundtrip(self) -> None:
        tensor = np.random.randn(10, 4, 3)
        timestamps = [f"2016-07-01T00:{i*5:02d}:00Z" for i in range(10)]
        segment_ids = [0, 1, 2, 3]

        with tempfile.TemporaryDirectory() as tmp_dir:
            npz_path = Path(tmp_dir) / "test.npz"
            save_canonical_npz(tensor, timestamps, segment_ids, npz_path)

            l_tensor, l_ts, l_segs = load_canonical_npz(npz_path)
            np.testing.assert_allclose(l_tensor, tensor)
            assert l_ts == timestamps
            assert l_segs == segment_ids


class TestSampleDatasetIntegrity:
    def test_sample_files_exist_and_are_valid(self) -> None:
        sample_csv = Path("ml/data/sample/pems08_sample.csv")
        sample_npz = Path("ml/data/sample/pems08_sample.npz")
        sample_meta = Path("ml/data/sample/pems08_sample_metadata.json")

        assert sample_csv.exists(), "Sample CSV is missing"
        assert sample_npz.exists(), "Sample NPZ is missing"
        assert sample_meta.exists(), "Sample metadata JSON is missing"

        # Check records count: 288 steps * 5 segments = 1,440 records
        records = load_canonical_csv(sample_csv)
        assert len(records) == 1440

        # Check metadata
        with open(sample_meta, "r", encoding="utf-8") as f:
            meta = json.load(f)
        assert meta["total_records"] == 1440
        assert meta["num_segments"] == 5
        assert meta["num_timestamps"] == 288


class TestDeterminism:
    def test_reproducible_sample_generation(self) -> None:
        raw_path = Path("ml/data/raw/PEMS08.npz")
        if not raw_path.exists():
            pytest.skip("Raw PEMS08.npz not present in test environment")

        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            c1, n1, m1 = create_sample_dataset(raw_path, tmp1, num_segments=3, num_steps=20)
            c2, n2, m2 = create_sample_dataset(raw_path, tmp2, num_segments=3, num_steps=20)

            rec1 = load_canonical_csv(c1)
            rec2 = load_canonical_csv(c2)
            assert rec1 == rec2

            arr1, _, _ = load_canonical_npz(n1)
            arr2, _, _ = load_canonical_npz(n2)
            np.testing.assert_allclose(arr1, arr2)
