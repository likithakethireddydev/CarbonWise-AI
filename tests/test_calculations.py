"""Tests for deterministic emission calculator."""
import pytest
import uuid
from app.calculations.emission_calculator import (
    calculate_household, calculate_sme, _calc
)


def aid():
    return str(uuid.uuid4())


class TestHouseholdCalculations:

    def test_electricity_calculation(self):
        # 300 kWh × 0.716 kg CO2e/kWh = 214.8 kg CO2e
        report = calculate_household(aid(), {"electricity_kwh": 300, "household_size": 4})
        elec = next((r for r in report.results if r.activity_type == "grid_electricity_india"), None)
        assert elec is not None
        assert abs(elec.emissions_kg_co2e - 214.8) < 1.0

    def test_total_is_sum_of_parts(self):
        data = {"electricity_kwh": 200, "lpg_kg": 5, "petrol_car_km": 100, "household_size": 2}
        report = calculate_household(aid(), data)
        computed_total = round(sum(r.emissions_kg_co2e for r in report.results), 4)
        assert abs(report.total_kg_co2e - computed_total) < 0.01

    def test_missing_field_in_missing_categories(self):
        # waste_kg not provided — must appear in missing_categories
        report = calculate_household(aid(), {"electricity_kwh": 100, "household_size": 1})
        missing_keys = " ".join(report.missing_categories)
        assert "waste" in missing_keys

    def test_missing_data_not_treated_as_zero(self):
        report = calculate_household(aid(), {"electricity_kwh": 100, "household_size": 1})
        # total must reflect only the provided fields, not 0 for missing ones
        assert report.total_kg_co2e > 0
        assert len(report.missing_categories) > 0

    def test_per_person_calculation(self):
        report = calculate_household(aid(), {"electricity_kwh": 300, "household_size": 3})
        assert report.per_person_kg_co2e is not None
        assert abs(report.per_person_kg_co2e - report.total_kg_co2e / 3) < 0.01

    def test_hotspots_populated(self):
        report = calculate_household(
            aid(),
            {"electricity_kwh": 500, "petrol_car_km": 100, "lpg_kg": 5, "household_size": 2}
        )
        assert len(report.hotspots) >= 1

    def test_tonnes_co2e_conversion(self):
        report = calculate_household(aid(), {"electricity_kwh": 1000, "household_size": 2})
        assert abs(report.total_tonnes_co2e - report.total_kg_co2e / 1000) < 0.000001

    def test_negative_value_in_missing(self):
        report = calculate_household(aid(), {"electricity_kwh": -10, "household_size": 1})
        missing_str = " ".join(report.missing_categories)
        assert "electricity" in missing_str or "negative" in missing_str


class TestSMECalculations:

    def test_sme_electricity(self):
        report = calculate_sme(aid(), {"electricity_kwh": 1000})
        elec = next((r for r in report.results if r.category == "electricity"), None)
        assert elec is not None
        assert elec.emissions_kg_co2e > 0

    def test_sme_diesel(self):
        # 100 litres diesel × 2.68 kg CO2e/litre = 268 kg CO2e
        report = calculate_sme(aid(), {"diesel_litres": 100})
        diesel = next((r for r in report.results if r.activity_type == "diesel_generator_india"), None)
        assert diesel is not None
        assert abs(diesel.emissions_kg_co2e - 268.0) < 1.0

    def test_sme_missing_fields_recorded(self):
        report = calculate_sme(aid(), {"electricity_kwh": 500})
        assert len(report.missing_categories) > 0


class TestUnitConversions:

    def test_kwh_to_mwh(self):
        from app.tools.unit_conversion import kwh_to_mwh
        assert kwh_to_mwh(1000) == 1.0

    def test_kg_to_tonnes(self):
        from app.tools.unit_conversion import kg_to_tonnes
        assert kg_to_tonnes(1000) == 1.0

    def test_monthly_to_annual(self):
        from app.tools.unit_conversion import monthly_to_annual
        assert monthly_to_annual(100) == 1200

    def test_convert_generic(self):
        from app.tools.unit_conversion import convert
        assert convert(500, "kwh", "mwh") == 0.5
        assert convert(2000, "kg", "tonnes") == 2.0
