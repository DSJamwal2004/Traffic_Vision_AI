"""
ml/tests/test_pems_adapter.py

Unit tests for the Caltrans PeMS dataset adapter.
"""
from __future__ import annotations

from pathlib import Path
import pytest

from ml.data.adapters.pems_adapter import PemsAdapter


class TestPemsAdapter:
    def test_pems_adapter_metadata(self) -> None:
        adapter = PemsAdapter()
        meta = adapter.get_dataset_metadata()
        assert meta["dataset_name"] == "Caltrans PeMS08"
        assert meta["country"] == "United States"
        assert "speed_kmh" in meta["variables_available"]
        assert "occupancy_percent" in meta["variables_available"]

    def test_pems_adapter_to_canonical_with_sample(self) -> None:
        sample_npz = Path("ml/data/sample/pems08_sample.npz")
        if not sample_npz.exists():
            pytest.skip("pems08_sample.npz not found")

        adapter = PemsAdapter()
        # Test converting first 10 steps of sample
        records = adapter.to_canonical(
            source_path=sample_npz,
            num_steps=10,
            num_segments=3,
        )

        assert len(records) == 30  # 10 steps * 3 segments
        for rec in records:
            assert rec.dataset_id == "pems08"
            assert rec.average_speed_kmh is not None
            assert rec.average_speed_kmh > 0.0
            assert rec.occupancy_percent is not None
            assert rec.occupancy_percent >= 0.0
            assert rec.vehicle_count >= 0.0
            assert rec.vehicle_class == "all"
            assert rec.direction == "ALL"
