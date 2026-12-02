"""Tests for input validation."""
import pytest
from app.tools.validation_tool import HouseholdInputValidator, SMEInputValidator


class TestHouseholdValidation:

    def test_valid_input(self):
        v = HouseholdInputValidator()
        result = v.validate({"household_size": 4, "electricity_kwh": 300, "country": "india"})
        assert result.is_valid

    def test_invalid_electricity_range(self):
        v = HouseholdInputValidator()
        result = v.validate({"household_size": 4, "electricity_kwh": 99999})
        assert not result.is_valid or len(result.warnings) > 0

    def test_negative_electricity(self):
        v = HouseholdInputValidator()
        result = v.validate({"household_size": 4, "electricity_kwh": -100})
        assert not result.is_valid

    def test_zero_household_size(self):
        v = HouseholdInputValidator()
        result = v.validate({"household_size": 0, "electricity_kwh": 100})
        assert not result.is_valid

    def test_missing_optional_fields_still_valid(self):
        # At least one activity field is required; electricity_kwh satisfies that
        v = HouseholdInputValidator()
        result = v.validate({"household_size": 2, "country": "india", "electricity_kwh": 100})
        assert result.is_valid


class TestSMEValidation:

    def test_valid_sme_input(self):
        v = SMEInputValidator()
        result = v.validate({"num_employees": 10, "electricity_kwh": 2000})
        assert result.is_valid

    def test_zero_employees_invalid(self):
        v = SMEInputValidator()
        result = v.validate({"num_employees": 0})
        assert not result.is_valid
