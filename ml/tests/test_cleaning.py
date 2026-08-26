"""
ml/tests/test_cleaning.py

Unit tests for data cleaning, unit conversion, and missing value interpolation.
"""
from __future__ import annotations

import numpy as np
import pytest

from ml.preprocessing.cleaner import (
    check_missing_and_infinite,
    clean_and_validate_tensor,
    convert_units_to_canonical,
)
from ml.preprocessing.schema import MPH_TO_KMH


class TestUnitConversion:
    def test_unit_conversion_math(self) -> None:
        # Raw tensor: Shape (1, 1, 3): Volume=100.0, Occupancy=0.085, Speed=65.0 (mph)
        raw = np.array([[[100.0, 0.085, 65.0]]], dtype=np.float64)
        converted = convert_units_to_canonical(raw, speed_in_mph=True, occupancy_as_ratio=True)

        # Volume should remain 100.0
        assert converted[0, 0, 0] == pytest.approx(100.0)
        # Occupancy should become 8.5%
        assert converted[0, 0, 1] == pytest.approx(8.5)
        # Speed should become 65.0 * 1.609344 km/h
        assert converted[0, 0, 2] == pytest.approx(65.0 * MPH_TO_KMH)


class TestMissingAndInfiniteChecks:
    def test_clean_tensor_has_zero_missing(self) -> None:
        arr = np.ones((10, 5, 3))
        nan_count, inf_count = check_missing_and_infinite(arr)
        assert nan_count == 0
        assert inf_count == 0

    def test_detects_nans_and_infs(self) -> None:
        arr = np.ones((5, 2, 3))
        arr[0, 0, 0] = np.nan
        arr[1, 1, 2] = np.nan
        arr[2, 0, 1] = np.inf
        nan_count, inf_count = check_missing_and_infinite(arr)
        assert nan_count == 2
        assert inf_count == 1


class TestCleanAndValidateTensor:
    def test_interpolates_interior_nans(self) -> None:
        # Time series of length 5: [10.0, 20.0, NaN, 40.0, 50.0]
        tensor = np.zeros((5, 1, 3))
        tensor[:, 0, 2] = [10.0, 20.0, np.nan, 40.0, 50.0]  # Speed channel

        cleaned, report = clean_and_validate_tensor(tensor, interpolate_nans=True)
        assert report.nan_count == 1
        assert report.imputed_elements_count == 1
        # Interpolated value should be 30.0
        assert cleaned[2, 0, 2] == pytest.approx(30.0)
        assert np.isnan(cleaned).sum() == 0

    def test_clamps_out_of_bounds_values(self) -> None:
        tensor = np.zeros((1, 1, 3))
        tensor[0, 0, 0] = -50.0   # Negative volume
        tensor[0, 0, 1] = 150.0   # Occupancy > 100%
        tensor[0, 0, 2] = 250.0   # Speed > 200 km/h

        cleaned, report = clean_and_validate_tensor(tensor, interpolate_nans=True)
        assert report.clamped_volume_count == 1
        assert report.clamped_occupancy_count == 1
        assert report.clamped_speed_count == 1

        assert cleaned[0, 0, 0] == pytest.approx(0.0)
        assert cleaned[0, 0, 1] == pytest.approx(100.0)
        assert cleaned[0, 0, 2] == pytest.approx(200.0)
