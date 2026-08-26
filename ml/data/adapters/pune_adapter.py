"""
ml/data/adapters/pune_adapter.py

Dataset adapter for the Pune Heterogeneous Traffic Count Dataset (Jan 2023).
Processes directional, vehicle-class-wise counts from fixed CCTV cameras across Pune intersections.
Converts multi-class detections into canonical 5-minute aggregated records.
"""
from __future__ import annotations

import csv
import io
import logging
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Sequence

from ml.data.adapters.base_adapter import BaseTrafficAdapter, CanonicalTrafficRecord

logger = logging.getLogger(__name__)

PUNE_CHOWK_LOCATIONS = {
    "AlankarChowk": "Alankar Chowk Intersection, Pune",
    "JehangirChowk": "Jehangir Chowk Intersection, Pune",
    "RTOChowk": "RTO Chowk Intersection, Pune",
}


def parse_time_to_5min_iso(time_str: str, date_str: str) -> str | None:
    """
    Convert HH:MM:SS time string and YYYY-MM-DD date into floored 5-minute ISO 8601 UTC string.
    Example: ('09:03:45', '2023-01-11') -> '2023-01-11T09:00:00Z'.
    """
    try:
        parts = time_str.strip().split(":")
        if len(parts) != 3:
            return None
        h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
        if not (0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60):
            return None
        m_floor = (m // 5) * 5
        return f"{date_str}T{h:02d}:{m_floor:02d}:00Z"
    except Exception:
        return None


def safe_int_parse(val: Any) -> int:
    """Parse string integer safely, defaulting empty/invalid values to 0."""
    if not val:
        return 0
    s = str(val).strip()
    return int(s) if s.isdigit() else 0


class PuneAdapter(BaseTrafficAdapter):
    """Adapter for the Pune Heterogeneous Traffic Count dataset."""

    def __init__(self, dataset_name: str = "pune_heterogeneous") -> None:
        self.dataset_name = dataset_name

    def load_raw(self, source_path: str | Path) -> zipfile.ZipFile:
        """Open raw traffic.zip archive."""
        return zipfile.ZipFile(source_path)

    def to_canonical(
        self,
        source_path: str | Path,
        limit_records: int | None = None,
        chowk_filter: Sequence[str] | None = None,
        date_filter: Sequence[str] | None = None,
        include_per_class: bool = True,
        include_per_direction: bool = True,
    ) -> list[CanonicalTrafficRecord]:
        """
        Ingest Pune CCTV CSV files and aggregate into 5-minute canonical records.

        Args:
            source_path: Path to traffic.zip.
            limit_records: Max records to return (for fast CI testing).
            chowk_filter: Filter by specific chowk names (e.g. ['AlankarChowk']).
            date_filter: Filter by specific dates (e.g. ['2023-01-11']).
            include_per_class: Generate class-specific flow records (car, motorbike, bus, truck).
            include_per_direction: Generate direction-specific flow records.

        Returns:
            List of CanonicalTrafficRecord instances.
        """
        records: list[CanonicalTrafficRecord] = []
        z = self.load_raw(source_path)

        csv_files = [f for f in z.namelist() if f.endswith(".csv") and not f.endswith("_one.csv")]

        # Group data: (timestamp, segment_id, direction) -> {car, motorbike, bus, truck}
        aggregated_counts: dict[tuple[str, str, str, str], dict[str, int]] = defaultdict(
            lambda: {"car": 0, "motorbike": 0, "bus": 0, "truck": 0}
        )

        for fpath in sorted(csv_files):
            parts = fpath.split("/")
            if len(parts) < 4:
                continue

            chowk = parts[1]
            approach = parts[2]
            fname = parts[3]

            if chowk_filter and chowk not in chowk_filter:
                continue

            day_part = fname.split("_")[1].replace(".csv", "")
            if not day_part.isdigit():
                continue
            day_num = int(day_part)
            date_str = f"2023-01-{day_num:02d}"

            if date_filter and date_str not in date_filter:
                continue

            segment_id = f"{chowk}_{approach}"
            location_name = f"{PUNE_CHOWK_LOCATIONS.get(chowk, chowk)} ({approach.upper()})"

            # Read CSV content from zip
            with z.open(fpath) as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"))
                for row in reader:
                    t_str = row.get("Time", "")
                    direction = row.get("Direction", "").strip().upper()
                    if not direction or direction not in ["UP", "DOWN", "LEFT", "RIGHT"]:
                        continue

                    ts_iso = parse_time_to_5min_iso(t_str, date_str)
                    if ts_iso is None:
                        continue

                    car_c = safe_int_parse(row.get("car", 0))
                    mb_c = safe_int_parse(row.get("motorbike", 0))
                    bus_c = safe_int_parse(row.get("bus", 0))
                    truck_c = safe_int_parse(row.get("truck", 0))

                    key = (ts_iso, segment_id, direction, location_name)
                    aggregated_counts[key]["car"] += car_c
                    aggregated_counts[key]["motorbike"] += mb_c
                    aggregated_counts[key]["bus"] += bus_c
                    aggregated_counts[key]["truck"] += truck_c

        # Unroll aggregated counts into canonical records
        for (ts_iso, segment_id, direction, location_name), counts in sorted(aggregated_counts.items()):
            car_cnt = counts["car"]
            mb_cnt = counts["motorbike"]
            bus_cnt = counts["bus"]
            truck_cnt = counts["truck"]
            total_cnt = car_cnt + mb_cnt + bus_cnt + truck_cnt

            # 1. Total Volume Record for this segment & direction
            records.append(
                CanonicalTrafficRecord(
                    timestamp=ts_iso,
                    segment_id=segment_id,
                    dataset_id=self.dataset_name,
                    vehicle_count=float(total_cnt),
                    average_speed_kmh=None,  # Not available in CCTV detection dataset
                    occupancy_percent=None,  # Not available in CCTV detection dataset
                    vehicle_class="all",
                    direction=direction if include_per_direction else "ALL",
                    location_name=location_name,
                )
            )

            # 2. Class-specific records for heterogeneous modeling
            if include_per_class:
                for v_class, v_count in [
                    ("car", car_cnt),
                    ("motorbike", mb_cnt),
                    ("bus", bus_cnt),
                    ("truck", truck_cnt),
                ]:
                    records.append(
                        CanonicalTrafficRecord(
                            timestamp=ts_iso,
                            segment_id=segment_id,
                            dataset_id=self.dataset_name,
                            vehicle_count=float(v_count),
                            average_speed_kmh=None,
                            occupancy_percent=None,
                            vehicle_class=v_class,
                            direction=direction if include_per_direction else "ALL",
                            location_name=location_name,
                        )
                    )

            if limit_records is not None and len(records) >= limit_records:
                return records[:limit_records]

        return records

    def get_dataset_metadata(self) -> dict[str, Any]:
        return {
            "dataset_name": "Pune Heterogeneous Traffic Count Dataset (Jan 2023)",
            "doi": "10.17632/xnf2k6n288.1",
            "country": "India",
            "city": "Pune, Maharashtra",
            "intersections": ["Alankar Chowk", "Jehangir Chowk", "RTO Chowk"],
            "approaches_count": 8,
            "date_range": "2023-01-11 to 2023-01-18 (8 days)",
            "sampling_interval_minutes": 5,
            "variables_available": ["vehicle_count", "vehicle_class", "direction"],
            "variables_unavailable": ["average_speed_kmh", "occupancy_percent"],
            "vehicle_classes": ["motorbike (two-wheeler)", "car", "bus", "truck"],
            "directions": ["UP", "DOWN", "LEFT", "RIGHT", "ALL"],
            "license": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
            "data_source_provider": "Traffic Police Commissioner, Pune & COEP Technological University",
        }
