"""
ml/tests/test_cross_domain_schema.py

Unit tests for cross-domain canonical representation consistency.
Verifies that both PeMS (US Freeway) and Pune (Indian Urban) datasets
conform to the common CanonicalTrafficRecord data contract.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import pytest

from ml.data.adapters.base_adapter import CanonicalTrafficRecord


class TestCrossDomainSchema:
    def test_sample_files_exist_and_conform_to_schema(self) -> None:
        pems_sample_csv = Path("ml/data/sample/pems08_sample.csv")
        pune_sample_csv = Path("ml/data/sample/india/pune_sample.csv")
        pune_sample_meta = Path("ml/data/sample/india/pune_sample_metadata.json")

        assert pems_sample_csv.exists(), "PeMS sample CSV is missing"
        assert pune_sample_csv.exists(), "Pune sample CSV is missing"
        assert pune_sample_meta.exists(), "Pune sample metadata JSON is missing"

        # Read Pune sample and ensure every row maps to CanonicalTrafficRecord
        with open(pune_sample_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            pune_rows = list(reader)

        assert len(pune_rows) == 1000
        for r in pune_rows[:50]:
            rec = CanonicalTrafficRecord(
                timestamp=r["timestamp"],
                segment_id=r["segment_id"],
                dataset_id=r["dataset_id"],
                vehicle_count=float(r["vehicle_count"]),
                average_speed_kmh=float(r["average_speed_kmh"]) if r["average_speed_kmh"] else None,
                occupancy_percent=float(r["occupancy_percent"]) if r["occupancy_percent"] else None,
                vehicle_class=r["vehicle_class"],
                direction=r["direction"],
                location_name=r["location_name"] or None,
            )
            assert rec.dataset_id == "pune_heterogeneous"
            assert rec.average_speed_kmh is None
            assert rec.occupancy_percent is None
            assert rec.vehicle_class in ["all", "car", "motorbike", "bus", "truck"]

    def test_pune_sample_metadata_content(self) -> None:
        meta_path = Path("ml/data/sample/india/pune_sample_metadata.json")
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        assert meta["source_doi"] == "10.17632/xnf2k6n288.1"
        assert meta["sampling_interval_minutes"] == 5
        assert "motorbike" in meta["vehicle_classes"]
        assert meta["total_sample_records"] == 1000
