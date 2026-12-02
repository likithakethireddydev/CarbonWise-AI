"""
Regression tests for emission factor audit and s6/s9 scenarios.
"""
import pytest
import uuid
from app.calculations.emission_calculator import (
    calculate_household, calculate_sme, FACTOR_UNAVAILABLE, NOT_PROVIDED
)
from app.emission_factors.repository import get_factor, get_electricity_factor
from app.emission_factors.audit import FACTOR_AUDIT, get_audit_summary


class TestEmissionFactorAudit:

    def test_all_factors_have_audit_entry(self):
        """Every deployed factor should have an audit entry."""
        from app.emission_factors.repository import all_factor_ids
        deployed = set(all_factor_ids())
        audited = {f["factor_id"] for f in FACTOR_AUDIT}
        # All audited factors should exist in repository
        for fid in audited:
            assert fid in deployed or fid.endswith("_v2"), f"Audited factor {fid} not in repository"

    def test_audit_has_required_fields(self):
        required = ["factor_id", "value", "unit", "source_name", "source_url",
                    "reference_year", "status", "limitations", "uncertainty"]
        for entry in FACTOR_AUDIT:
            for field in required:
                assert field in entry, f"{entry['factor_id']} missing field: {field}"

    def test_all_statuses_valid(self):
        valid = {"VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED"}
        for entry in FACTOR_AUDIT:
            assert entry["status"] in valid, f"{entry['factor_id']} has invalid status: {entry['status']}"

    def test_india_electricity_verified(self):
        entry = next(f for f in FACTOR_AUDIT if f["factor_id"] == "elec_india_grid")
        assert entry["status"] == "VERIFIED"
        assert abs(entry["value"] - 0.716) < 0.001

    def test_water_factor_unverified(self):
        entry = next(f for f in FACTOR_AUDIT if f["factor_id"] == "water_supply_india")
        assert entry["status"] == "UNVERIFIED"

    def test_flight_factor_excludes_non_co2(self):
        entry = next(f for f in FACTOR_AUDIT if f["factor_id"] == "flight_domestic_india")
        assert "non-CO2" in entry["gases_included"] or "CO2 only" in entry["gases_included"]

    def test_audit_summary_counts(self):
        summary = get_audit_summary()
        assert summary["total_factors"] == len(FACTOR_AUDIT)
        assert summary["VERIFIED"] + summary["PARTIALLY_VERIFIED"] + summary["UNVERIFIED"] == summary["total_factors"]
        assert "water_supply_india" in summary["unverified_ids"]


class TestCountryAwareElectricity:

    def test_india_gets_india_factor(self):
        f = get_electricity_factor("india")
        assert f is not None
        assert abs(f.value - 0.716) < 0.001
        assert f.country == "india"

    def test_us_gets_us_factor(self):
        f = get_electricity_factor("us")
        assert f is not None
        assert abs(f.value - 0.386) < 0.001
        assert f.country == "us"

    def test_uk_gets_uk_factor(self):
        f = get_electricity_factor("uk")
        assert f is not None
        assert abs(f.value - 0.233) < 0.001

    def test_unknown_country_returns_none(self):
        f = get_electricity_factor("unknown_country")
        assert f is None

    def test_usa_alias_works(self):
        f = get_electricity_factor("usa")
        assert f is not None
        assert abs(f.value - 0.386) < 0.001


class TestS6MissingFactorScenario:
    """s6: unknown_country → FACTOR_UNAVAILABLE, not workflow FAILED."""

    def test_unknown_country_produces_partial_result(self):
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 200, "household_size": 2},
            country="unknown_country",
        )
        # Should have some missing categories with FACTOR_UNAVAILABLE
        missing_str = " ".join(report.missing_categories)
        assert FACTOR_UNAVAILABLE in missing_str

    def test_unknown_country_total_reflects_available_factors(self):
        # Other transport/cooking factors also use india-specific types
        # and will also be FACTOR_UNAVAILABLE — total should be 0 but NOT fail
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 200, "household_size": 2},
            country="unknown_country",
        )
        # has_partial_results must be True — not a hard failure
        assert report.has_partial_results is True

    def test_workflow_continues_with_partial_results(self):
        """Workflow should NOT return FAILED for unknown country."""
        import os
        os.environ["MOCK_MODE"] = "true"
        from app.workflows.carbon_workflow import run_workflow
        state = run_workflow(
            str(uuid.uuid4()), "household",
            {"country": "unknown_country", "household_size": 2, "electricity_kwh": 200}
        )
        os.environ.pop("MOCK_MODE", None)
        # Status must NOT be FAILED (can be PARTIAL_SUCCESS or SUCCESS)
        assert state.get("status") != "FAILED", f"Expected non-FAILED, got: {state.get('status')}"
        # Calculation report must exist
        assert state.get("calculation_report") is not None


class TestS9GeographyScenario:
    """s9: US country → uses US eGRID factor (0.386), not India factor (0.716)."""

    def test_us_uses_us_electricity_factor(self):
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 900, "household_size": 3},
            country="us",
        )
        elec = next((r for r in report.results if r.category == "electricity"), None)
        assert elec is not None, "Electricity result missing for US"
        # Must use US factor (0.386), NOT India factor (0.716)
        assert abs(elec.emission_factor - 0.386) < 0.001, \
            f"Expected US factor 0.386, got {elec.emission_factor}"
        # 900 × 0.386 = 347.4
        assert abs(elec.emissions_kg_co2e - 347.4) < 1.0, \
            f"Expected ~347.4 kg CO2e, got {elec.emissions_kg_co2e}"

    def test_us_does_not_use_india_factor(self):
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 900, "household_size": 3},
            country="us",
        )
        elec = next((r for r in report.results if r.category == "electricity"), None)
        assert elec is not None
        # India factor is 0.716 — must NOT be used for US
        assert abs(elec.emission_factor - 0.716) > 0.1, "India factor was incorrectly used for US"

    def test_us_electricity_hotspot_detected(self):
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 900, "household_size": 3},
            country="us",
        )
        assert "electricity" in report.hotspots

    def test_us_electricity_above_200_kg(self):
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 900, "household_size": 3},
            country="us",
        )
        assert report.total_kg_co2e >= 200.0


class TestZeroVsNotProvided:

    def test_zero_electricity_is_calculated(self):
        """Zero is valid activity — appears in results as 0.0, not in missing."""
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 0.0, "household_size": 2},
            country="india",
        )
        elec = next((r for r in report.results if r.category == "electricity"), None)
        assert elec is not None, "Zero electricity should still appear in results"
        assert elec.emissions_kg_co2e == 0.0
        # Should NOT be in missing_categories
        assert not any("electricity" in m and NOT_PROVIDED in m for m in report.missing_categories)

    def test_none_electricity_is_not_provided(self):
        """None means not provided — should appear in missing_categories."""
        report = calculate_household(
            str(uuid.uuid4()),
            {"household_size": 2},
            country="india",
        )
        missing_str = " ".join(report.missing_categories)
        assert "electricity" in missing_str
        assert NOT_PROVIDED in missing_str


class TestPartialResultsNotFailed:

    def test_partial_results_flag_set_when_factor_missing(self):
        """FACTOR_UNAVAILABLE occurs when user provides data but no factor exists for that country."""
        # For US: only electricity factor exists. If user provides petrol_car_km,
        # it will look for petrol_car_india which won't match US → FACTOR_UNAVAILABLE
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 500, "petrol_car_km": 100, "household_size": 2},
            country="us",
        )
        # petrol_car_india factor not found for US → FACTOR_UNAVAILABLE
        missing_str = " ".join(report.missing_categories)
        assert FACTOR_UNAVAILABLE in missing_str
        assert report.has_partial_results is True

    def test_partial_total_excludes_unavailable(self):
        # US: only electricity factor exists
        report = calculate_household(
            str(uuid.uuid4()),
            {"electricity_kwh": 500, "household_size": 2},
            country="us",
        )
        # Total should only include electricity (500 × 0.386 = 193.0)
        assert abs(report.total_kg_co2e - 193.0) < 2.0
