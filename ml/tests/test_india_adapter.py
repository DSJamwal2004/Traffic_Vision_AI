"""
ml/tests/test_india_adapter.py

Unit tests for the Pune Heterogeneous Traffic dataset adapter.
Verifies multi-class vehicle parsing, directional mapping, and canonical conversion.
"""
from __future__ import annotations

from pathlib import Path
import pytest

from ml.data.adapters.pune_adapter import (
    PuneAdapter,
    parse_time_to_5min_iso,
    safe_int_parse,
)


class TestPuneAdapterParsing:
    def test_parse_time_to_5min_iso_standard_cases(self) -> None:
        date = "2023-01-11"
        assert parse_time_to_5min_iso("09:00:00", date) == "2023-01-11T09:00:00Z"
        assert parse_time_to_5min_iso("09:04:59", date) == "2023-01-11T09:00:00Z"
        assert parse_time_to_5min_iso("09:05:00", date) == "2023-01-11T09:05:00Z"
        assert parse_time_to_5min_iso("23:59:30", date) == "2023-01-11T23:55:00Z"

    def test_parse_time_to_5min_iso_invalid_cases(self) -> None:
        date = "2023-01-11"
        assert parse_time_to_5min_iso("", date) is None
        assert parse_time_to_5min_iso("25:00:00", date) is None
        assert parse_time_to_5min_iso("invalid_time", date) is None

    def test_safe_int_parse(self) -> None:
        assert safe_int_parse("15") == 15
        assert safe_int_parse(20) == 20
        assert safe_int_parse("") == 0
        assert safe_int_parse(None) == 0
        assert safe_int_parse("abc") == 0


class TestPuneAdapterCanonicalConversion:
    def test_adapter_metadata_structure(self) -> None:
        adapter = PuneAdapter()
        meta = adapter.get_dataset_metadata()
        assert meta["country"] == "India"
        assert meta["city"] == "Pune, Maharashtra"
        assert "Alankar Chowk" in meta["intersections"]
        assert meta["sampling_interval_minutes"] == 5
        assert "average_speed_kmh" in meta["variables_unavailable"]
        assert "occupancy_percent" in meta["variables_unavailable"]

    def test_to_canonical_with_raw_zip_if_present(self) -> None:
        raw_zip = Path("ml/data/raw/india/traffic.zip")
        if not raw_zip.exists():
            pytest.skip("traffic.zip not downloaded in test environment")

        adapter = PuneAdapter()
        records = adapter.to_canonical(
            source_path=raw_zip,
            chowk_filter=["AlankarChowk"],
            date_filter=["2023-01-11"],
            limit_records=50,
            include_per_class=True,
            include_per_direction=True,
        )

        assert len(records) > 0
        for rec in records:
            assert rec.dataset_id == "pune_heterogeneous"
            assert rec.average_speed_kmh is None, "Pune dataset should not have synthetic speed"
            assert rec.occupancy_percent is None, "Pune dataset should not have synthetic occupancy"
            assert rec.direction in ["UP", "DOWN", "LEFT", "RIGHT", "ALL"]
            assert rec.vehicle_class in ["all", "car", "motorbike", "bus", "truck"]
            assert rec.vehicle_count >= 0.0
            assert "T" in rec.timestamp and "Z" in rec.timestamp
