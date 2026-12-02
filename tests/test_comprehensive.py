"""
Comprehensive tests covering all Part 13 requirements:
A. Emission factor repository
B. Country/geography handling
C. Unit conversions
D. Deterministic calculations
E. Missing factor behaviour
F. Zero vs missing input
G. Research source validation
H. Recommendation grounding
I. VerificationAgent accuracy
J. Household workflow
K. SME workflow
L. PDF generation
M. JSON report integrity
N. LangSmith evaluator correctness
O. Failure recovery
"""
import pytest
import uuid
import os

from app.calculations.emission_calculator import (
    calculate_household, calculate_sme,
    NOT_PROVIDED, FACTOR_UNAVAILABLE, INVALID_VALUE,
    UNVERIFIED_FACTOR_IDS
)
from app.emission_factors.repository import (
    get_factor, get_electricity_factor, factor_available, list_factors
)
from app.tools.unit_conversion import convert
from app.tools.validation_tool import HouseholdInputValidator, SMEInputValidator


def aid():
    return str(uuid.uuid4())


# ── A. Emission factor repository ─────────────────────────────────────────────

class TestFactorRepository:

    def test_all_factors_load(self):
        factors = list_factors()
        assert len(factors) >= 18

    def test_no_duplicate_factor_ids(self):
        factors = list_factors()
        ids = [f.factor_id for f in factors]
        assert len(ids) == len(set(ids)), "Duplicate factor IDs found"

    def test_elec_us_grid_v2_removed(self):
        factors = list_factors()
        ids = [f.factor_id for f in factors]
        assert "elec_us_grid_v2" not in ids, "Duplicate elec_us_grid_v2 must be removed"

    def test_india_electricity_factor_value(self):
        f = get_factor("electricity", "grid_electricity_india", "india")
        assert f is not None
        assert abs(f.value - 0.716) < 0.001

    def test_factor_not_found_returns_none(self):
        result = get_factor("electricity", "nonexistent_activity", "india")
        assert result is None

    def test_global_fallback_works(self):
        f = get_factor("fuel", "natural_gas_sme", "india")
        assert f is not None  # global fallback
        assert f.country in ("global", "india")

    def test_unknown_country_no_cross_substitution(self):
        f = get_factor("electricity", "grid_electricity_india", "unknown_country")
        assert f is None, "Should not substitute India factor for unknown_country"


# ── B. Country and geography handling ─────────────────────────────────────────

class TestGeography:

    def test_india_electricity(self):
        f = get_electricity_factor("india")
        assert f is not None and abs(f.value - 0.716) < 0.001

    def test_us_electricity(self):
        f = get_electricity_factor("us")
        assert f is not None and abs(f.value - 0.386) < 0.001

    def test_usa_alias(self):
        f = get_electricity_factor("usa")
        assert f is not None and abs(f.value - 0.386) < 0.001

    def test_uk_electricity(self):
        f = get_electricity_factor("uk")
        assert f is not None and abs(f.value - 0.233) < 0.001

    def test_unknown_returns_none(self):
        assert get_electricity_factor("unknown_country") is None

    def test_us_does_not_use_india_factor(self):
        r = calculate_household(aid(), {"electricity_kwh": 100, "household_size": 1}, country="us")
        elec = next((x for x in r.results if x.category == "electricity"), None)
        assert elec is not None
        assert abs(elec.emission_factor - 0.716) > 0.1, "Must NOT use India factor for US"

    def test_us_uses_epa_factor(self):
        r = calculate_household(aid(), {"electricity_kwh": 1000, "household_size": 1}, country="us")
        elec = next((x for x in r.results if x.category == "electricity"), None)
        assert elec is not None
        assert abs(elec.emission_factor - 0.386) < 0.001

    def test_unknown_country_produces_partial(self):
        r = calculate_household(aid(), {"electricity_kwh": 100, "household_size": 1}, country="zz")
        missing_str = " ".join(r.missing_categories)
        assert FACTOR_UNAVAILABLE in missing_str
        assert r.has_partial_results is True


# ── C. Unit conversions ────────────────────────────────────────────────────────

class TestUnitConversions:

    def test_kwh_to_mwh(self):
        assert abs(convert(1000, "kwh", "mwh") - 1.0) < 0.001

    def test_mwh_to_kwh(self):
        assert abs(convert(1, "mwh", "kwh") - 1000.0) < 0.001

    def test_kg_to_tonnes(self):
        assert abs(convert(1000, "kg", "tonnes") - 1.0) < 0.001

    def test_tonnes_to_kg(self):
        assert abs(convert(1, "tonnes", "kg") - 1000.0) < 0.001

    def test_km_to_miles(self):
        assert abs(convert(1, "km", "miles") - 0.621371) < 0.001

    def test_miles_to_km(self):
        assert abs(convert(1, "miles", "km") - 1.60934) < 0.001

    def test_monthly_to_annual(self):
        assert abs(convert(100, "monthly", "annual") - 1200.0) < 0.001

    def test_litres_to_m3(self):
        assert abs(convert(1000, "litres", "m3") - 1.0) < 0.001

    def test_same_unit_returns_value(self):
        assert convert(42.5, "kwh", "kwh") == 42.5

    def test_unsupported_pair_raises(self):
        with pytest.raises(ValueError):
            convert(1, "kwh", "kg")


# ── D. Deterministic calculations ─────────────────────────────────────────────

class TestDeterministicCalculations:

    def test_electricity_calculation_exact(self):
        # 300 kWh × 0.716 = 214.8 kg CO2e
        r = calculate_household(aid(), {"electricity_kwh": 300, "household_size": 4})
        elec = next(x for x in r.results if x.activity_type == "grid_electricity_india")
        assert abs(elec.emissions_kg_co2e - 214.8) < 0.01

    def test_lpg_calculation_exact(self):
        # 10 kg × 2.983 = 29.83 kg CO2e
        r = calculate_household(aid(), {"lpg_kg": 10, "household_size": 1})
        lpg = next(x for x in r.results if x.activity_type == "lpg_cooking_india")
        assert abs(lpg.emissions_kg_co2e - 29.83) < 0.01

    def test_petrol_car_calculation_exact(self):
        # 500 km × 0.192 = 96.0 kg CO2e
        r = calculate_household(aid(), {"petrol_car_km": 500, "household_size": 1})
        car = next(x for x in r.results if x.activity_type == "petrol_car_india")
        assert abs(car.emissions_kg_co2e - 96.0) < 0.01

    def test_total_equals_sum_of_parts(self):
        data = {"electricity_kwh": 200, "lpg_kg": 5, "petrol_car_km": 100, "household_size": 2}
        r = calculate_household(aid(), data)
        computed = round(sum(x.emissions_kg_co2e for x in r.results), 4)
        assert abs(r.total_kg_co2e - computed) < 0.0001

    def test_same_inputs_same_output(self):
        data = {"electricity_kwh": 300, "lpg_kg": 10, "household_size": 4}
        r1 = calculate_household(aid(), data)
        r2 = calculate_household(aid(), data)
        assert r1.total_kg_co2e == r2.total_kg_co2e

    def test_tonnes_conversion(self):
        r = calculate_household(aid(), {"electricity_kwh": 1000, "household_size": 1})
        assert abs(r.total_tonnes_co2e - r.total_kg_co2e / 1000) < 0.000001

    def test_per_person_calculation(self):
        r = calculate_household(aid(), {"electricity_kwh": 300, "household_size": 3})
        assert r.per_person_kg_co2e is not None
        assert abs(r.per_person_kg_co2e - r.total_kg_co2e / 3) < 0.001

    def test_verified_total_excludes_water(self):
        r = calculate_household(aid(), {"electricity_kwh": 300, "water_litres": 1000, "household_size": 1})
        assert r.verified_total_kg_co2e < r.total_kg_co2e
        assert abs(r.indicative_kg_co2e - r.total_kg_co2e + r.verified_total_kg_co2e) < 0.0001

    def test_water_result_marked_indicative(self):
        r = calculate_household(aid(), {"water_litres": 1000, "household_size": 1})
        water = next((x for x in r.results if x.category == "water"), None)
        assert water is not None
        assert water.is_indicative is True

    def test_electricity_not_indicative(self):
        r = calculate_household(aid(), {"electricity_kwh": 300, "household_size": 1})
        elec = next(x for x in r.results if x.category == "electricity")
        assert elec.is_indicative is False

    def test_unverified_factor_ids_set(self):
        assert "water_supply_india" in UNVERIFIED_FACTOR_IDS


# ── E. Missing factor behaviour ────────────────────────────────────────────────

class TestMissingFactorBehaviour:

    def test_unknown_country_flagged_not_failed(self):
        r = calculate_household(aid(), {"electricity_kwh": 200, "household_size": 1}, country="zz")
        missing_str = " ".join(r.missing_categories)
        assert FACTOR_UNAVAILABLE in missing_str
        assert r.has_partial_results is True

    def test_partial_total_only_includes_available(self):
        # Only electricity will be calculable for US (transport uses india-specific types)
        r = calculate_household(
            aid(),
            {"electricity_kwh": 500, "petrol_car_km": 100, "household_size": 1},
            country="us"
        )
        # petrol_car_india won't match US → FACTOR_UNAVAILABLE
        missing_str = " ".join(r.missing_categories)
        assert FACTOR_UNAVAILABLE in missing_str

    def test_empty_results_with_all_unavailable(self):
        r = calculate_household(aid(), {"electricity_kwh": 200, "household_size": 1}, country="zz")
        # Total is 0 when no factors available
        assert r.total_kg_co2e == 0.0
        assert r.has_partial_results is True


# ── F. Zero versus missing input ───────────────────────────────────────────────

class TestZeroVsMissing:

    def test_zero_electricity_in_results(self):
        r = calculate_household(aid(), {"electricity_kwh": 0.0, "household_size": 1})
        elec = next((x for x in r.results if x.category == "electricity"), None)
        assert elec is not None
        assert elec.emissions_kg_co2e == 0.0

    def test_zero_not_in_missing(self):
        r = calculate_household(aid(), {"electricity_kwh": 0.0, "household_size": 1})
        assert not any("electricity" in m and NOT_PROVIDED in m for m in r.missing_categories)

    def test_none_electricity_in_missing(self):
        r = calculate_household(aid(), {"household_size": 1})
        assert any("electricity" in m and NOT_PROVIDED in m for m in r.missing_categories)

    def test_negative_value_in_missing(self):
        r = calculate_household(aid(), {"electricity_kwh": -10, "household_size": 1})
        assert any("electricity" in m and INVALID_VALUE in m for m in r.missing_categories)

    def test_zero_diesel_produces_zero_emissions(self):
        r = calculate_household(aid(), {"diesel_car_km": 0, "household_size": 1})
        diesel = next((x for x in r.results if x.activity_type == "diesel_car_india"), None)
        assert diesel is not None
        assert diesel.emissions_kg_co2e == 0.0


# ── G. Research source validation ─────────────────────────────────────────────

class TestResearchSourceValidation:

    def test_source_tier_preferred(self):
        from app.agents.strategy_agent import _source_tier
        assert _source_tier("https://cea.nic.in/something") == "preferred"
        assert _source_tier("https://ipcc.ch/something") == "preferred"
        assert _source_tier("https://iea.org/something") == "preferred"

    def test_source_tier_low(self):
        from app.agents.strategy_agent import _source_tier
        assert _source_tier("https://youtube.com/watch?v=abc") == "low"
        assert _source_tier("https://reddit.com/something") == "low"
        assert _source_tier("https://flyawaysimulation.com/x") == "low"

    def test_source_tier_acceptable(self):
        from app.agents.strategy_agent import _source_tier
        assert _source_tier("https://someresearch.org/paper") == "acceptable"

    def test_empty_url_unknown(self):
        from app.agents.strategy_agent import _source_tier
        assert _source_tier("") == "unknown"
        assert _source_tier(None) == "unknown"


# ── H. Recommendation grounding ───────────────────────────────────────────────

class TestRecommendationGrounding:

    def test_fallback_recs_reference_emissions(self):
        from app.agents.strategy_agent import _build_fallback_recs
        recs = _build_fallback_recs(
            ["transport", "electricity"],
            [{"category": "transport", "activity_type": "petrol_car_india",
              "emissions_kg_co2e": 384.0, "activity_value": 2000, "activity_unit": "km"}],
            {"transport": 484.7, "electricity": 218.38},
            "monthly",
            [{"url": "https://iea.org/test", "is_real": True, "source_tier": "preferred"}]
        )
        assert len(recs) >= 1
        assert recs[0]["category"] == "transport"
        assert "484" in recs[0]["description"] or "transport" in recs[0]["description"].lower()

    def test_fallback_recs_marked_partial(self):
        from app.agents.strategy_agent import _build_fallback_recs
        recs = _build_fallback_recs(["electricity"], [], {"electricity": 200}, "monthly", [])
        assert all("PARTIAL" in r.get("recommendation_quality", "") for r in recs)


# ── I. VerificationAgent accuracy ────────────────────────────────────────────

class TestVerificationAccuracy:

    def _make_state(self, recs, hotspots=None, research=None):
        return {
            "recommendations": recs,
            "calculation_report": {"hotspots": hotspots or ["electricity"], "missing_categories": []},
            "research_findings": research or [],
            "verification_results": [],
            "verification_passed": False,
            "revision_count": 0,
        }

    def test_mock_rec_unverified(self):
        from app.agents.verification_agent import VerificationAgent
        from app.workflows.state import WorkflowState
        import uuid as _uuid

        state = self._make_state([{
            "id": "r1", "title": "Some rec", "category": "electricity",
            "description": "desc", "implementation_steps": ["s1", "s2"],
            "sources": [], "recommendation_quality": "PARTIAL — LLM unavailable",
        }])
        state.update({
            "assessment_id": str(_uuid.uuid4()), "assessment_type": "household",
            "raw_input": {}, "validated_data": {}, "validation_errors": [],
            "missing_fields": [], "research_status": "ok", "agent_statuses": {},
            "execution_log": [], "errors": [], "status": "running",
            "final_report": None, "pdf_path": None,
        })
        result = VerificationAgent().run(state)
        assert result["verification_results"][0]["status"] == "UNVERIFIED"

    def test_youtube_source_flagged(self):
        from app.agents.verification_agent import _verify_one
        rec = {
            "id": "r1", "title": "EV recommendation",
            "category": "transport", "description": "Switch to EV to reduce 384 kg CO2e/month.",
            "implementation_steps": ["Step 1", "Step 2", "Step 3"],
            "sources": ["https://youtube.com/watch?v=xyz"],
        }
        result = _verify_one(rec, {"hotspots": ["transport"], "missing_categories": []}, [])
        assert result["status"] in ("PARTIALLY_VERIFIED", "UNVERIFIED")
        assert any("low-credibility" in i.lower() or "low" in i.lower() for i in result["issues"])

    def test_no_source_unverified(self):
        from app.agents.verification_agent import _verify_one
        rec = {
            "id": "r1", "title": "Some rec", "category": "electricity",
            "description": "Reduce 218 kg CO2e/month.", "implementation_steps": ["s1", "s2"],
            "sources": [],
        }
        result = _verify_one(rec, {"hotspots": ["electricity"], "missing_categories": []}, [])
        assert result["status"] == "UNVERIFIED"

    def test_good_rec_verified(self):
        from app.agents.verification_agent import _verify_one
        research = [{"url": "https://iea.org/report", "is_real": True, "hotspot_category": "transport"}]
        rec = {
            "id": "r1", "title": "Carpool to reduce petrol car emissions",
            "category": "transport",
            "description": "Your petrol car produces 384 kg CO2e/month. Carpooling reduces trips.",
            "why_it_matters": "Transport is 484 kg CO2e/month.",
            "implementation_steps": ["Step 1", "Step 2", "Step 3"],
            "sources": ["https://iea.org/report"],
        }
        result = _verify_one(rec, {"hotspots": ["transport"], "missing_categories": []}, research)
        assert result["status"] in ("VERIFIED", "PARTIALLY_VERIFIED")


# ── J. Household workflow (mock mode) ─────────────────────────────────────────

class TestHouseholdWorkflow:

    def test_full_workflow_completes(self):
        os.environ["MOCK_MODE"] = "true"
        from app.workflows.carbon_workflow import run_workflow
        state = run_workflow(aid(), "household", {
            "country": "india", "household_size": 4,
            "electricity_kwh": 300, "lpg_kg": 10,
            "petrol_car_km": 500, "reporting_period": "monthly"
        })
        os.environ.pop("MOCK_MODE", None)
        assert state["status"] in ("SUCCESS", "PARTIAL_SUCCESS")
        assert state["calculation_report"] is not None

    def test_partial_country_not_failed(self):
        os.environ["MOCK_MODE"] = "true"
        from app.workflows.carbon_workflow import run_workflow
        state = run_workflow(aid(), "household", {
            "country": "unknown_country", "household_size": 2, "electricity_kwh": 200
        })
        os.environ.pop("MOCK_MODE", None)
        assert state["status"] != "FAILED"

    def test_zero_values_included(self):
        os.environ["MOCK_MODE"] = "true"
        from app.workflows.carbon_workflow import run_workflow
        state = run_workflow(aid(), "household", {
            "country": "india", "household_size": 2,
            "electricity_kwh": 300, "diesel_car_km": 0,
            "reporting_period": "monthly"
        })
        os.environ.pop("MOCK_MODE", None)
        report = state.get("calculation_report", {})
        results = report.get("results", [])
        diesel = next((r for r in results if r["activity_type"] == "diesel_car_india"), None)
        assert diesel is not None
        assert diesel["emissions_kg_co2e"] == 0.0


# ── K. SME workflow ───────────────────────────────────────────────────────────

class TestSMEWorkflow:

    def test_sme_workflow_completes(self):
        os.environ["MOCK_MODE"] = "true"
        from app.workflows.carbon_workflow import run_workflow
        state = run_workflow(aid(), "sme", {
            "country": "india", "num_employees": 20,
            "electricity_kwh": 2000, "diesel_litres": 100,
            "reporting_period": "monthly"
        })
        os.environ.pop("MOCK_MODE", None)
        assert state["status"] in ("SUCCESS", "PARTIAL_SUCCESS")
        report = state.get("calculation_report", {})
        assert report.get("total_kg_co2e", 0) > 0

    def test_sme_electricity_diesel_calculation(self):
        # 2000 kWh × 0.716 + 100 L × 2.68 = 1432 + 268 = 1700
        r = calculate_sme(aid(), {"electricity_kwh": 2000, "diesel_litres": 100})
        assert abs(r.total_kg_co2e - 1700.0) < 1.0

    def test_sme_missing_fields_not_zero(self):
        r = calculate_sme(aid(), {"electricity_kwh": 1000})
        assert len(r.missing_categories) > 0
        assert all(NOT_PROVIDED in m for m in r.missing_categories)


# ── L. PDF generation ─────────────────────────────────────────────────────────

class TestPDFGeneration:

    def test_pdf_generator_imports(self):
        from app.reports.pdf_generator import generate_pdf
        assert callable(generate_pdf)

    def test_pdf_generation_succeeds(self, tmp_path):
        from app.reports.pdf_generator import generate_pdf
        import os
        report = {
            "assessment_id": "test-pdf-001",
            "assessment_type": "household",
            "generated_at": "2024-01-01T00:00:00Z",
            "reporting_period": "monthly",
            "overall_status": "SUCCESS",
            "agent_statuses": {},
            "calculation_summary": {
                "total_kg_co2e": 362.43,
                "total_tonnes_co2e": 0.36243,
                "per_person_kg_co2e": 90.6,
                "hotspots": ["electricity", "transport"],
                "missing_categories": [],
                "methodology_note": "GHG Protocol Scope 1 & 2.",
            },
            "emission_breakdown": [],
            "recommendations": [],
            "verification_summary": {"total": 0, "verified": 0, "partially_verified": 0, "unverified": 0, "revision_count": 0},
            "research_summary": {"total_results": 0, "real_results": 0, "unavailable_count": 0, "sources_used": 0},
            "sources": [],
            "errors": [],
            "limitations": ["Test limitation"],
            "disclaimer": "Test disclaimer.",
        }
        path = generate_pdf(report, str(tmp_path))
        assert os.path.exists(path)
        assert os.path.getsize(path) > 1000


# ── M. JSON report integrity ──────────────────────────────────────────────────

class TestJSONReportIntegrity:

    def test_calculation_report_serializable(self):
        import json
        r = calculate_household(aid(), {"electricity_kwh": 300, "household_size": 4})
        data = r.model_dump()
        json_str = json.dumps(data)
        back = json.loads(json_str)
        assert abs(back["total_kg_co2e"] - r.total_kg_co2e) < 0.0001

    def test_verified_total_in_report(self):
        r = calculate_household(aid(), {"electricity_kwh": 300, "water_litres": 1000, "household_size": 1})
        data = r.model_dump()
        assert "verified_total_kg_co2e" in data
        assert "indicative_kg_co2e" in data
        assert data["verified_total_kg_co2e"] <= data["total_kg_co2e"]


# ── N. LangSmith evaluator correctness ────────────────────────────────────────

class TestEvaluatorCorrectness:

    def test_evaluator_detects_wrong_total(self):
        from app.evaluation.evaluators import calculation_correctness
        state = {"calculation_report": {"total_kg_co2e": 100, "hotspots": ["electricity"]}}
        scores = calculation_correctness(state, {"min_kg_co2e": 500, "hotspot": "electricity"})
        assert scores["calculation_correctness"] < 1.0

    def test_evaluator_detects_wrong_hotspot(self):
        from app.evaluation.evaluators import calculation_correctness
        state = {"calculation_report": {"total_kg_co2e": 600, "hotspots": ["transport"]}}
        scores = calculation_correctness(state, {"hotspot": "electricity", "min_kg_co2e": 0})
        assert scores["hotspot_alignment"] == 0.0

    def test_factual_grounding_zero_when_no_sources(self):
        from app.evaluation.evaluators import factual_grounding
        state = {"recommendations": [{"id": "r1", "category": "electricity", "sources": []}]}
        scores = factual_grounding(state, {})
        assert scores["factual_grounding"] == 0.0

    def test_source_quality_zero_for_youtube(self):
        from app.evaluation.evaluators import source_quality
        state = {"recommendations": [{"sources": ["https://youtube.com/watch?v=abc"]}]}
        scores = source_quality(state, {})
        assert scores["source_quality"] == 0.0

    def test_source_quality_one_for_preferred(self):
        from app.evaluation.evaluators import source_quality
        state = {"recommendations": [{"sources": ["https://iea.org/report"]}]}
        scores = source_quality(state, {})
        assert scores["source_quality"] == 1.0

    def test_actionability_zero_when_no_steps(self):
        from app.evaluation.evaluators import actionability
        state = {"recommendations": [{"id": "r1", "implementation_steps": ["one step"]}]}
        scores = actionability(state, {})
        assert scores["actionability"] == 0.0

    def test_workflow_not_failed_check(self):
        from app.evaluation.evaluators import calculation_correctness
        state = {"calculation_report": {"total_kg_co2e": 0, "hotspots": [], "missing_categories": ["electricity/kwh:FACTOR_UNAVAILABLE"]}, "status": "PARTIAL_SUCCESS"}
        scores = calculation_correctness(state, {"workflow_not_failed": True, "factor_unavailable": True})
        assert scores["workflow_not_failed"] == 1.0
        assert scores["factor_unavailable_reported"] == 1.0


# ── O. Failure recovery ───────────────────────────────────────────────────────

class TestFailureRecovery:

    def test_very_large_value_handled(self):
        r = calculate_household(aid(), {"electricity_kwh": 99999, "household_size": 1})
        # Should calculate, not crash
        assert r.total_kg_co2e > 0

    def test_very_small_value_handled(self):
        r = calculate_household(aid(), {"electricity_kwh": 0.001, "household_size": 1})
        assert r.total_kg_co2e >= 0

    def test_all_zero_values_handled(self):
        r = calculate_household(aid(), {
            "electricity_kwh": 0, "lpg_kg": 0, "petrol_car_km": 0,
            "household_size": 1
        })
        assert r.total_kg_co2e == 0.0

    def test_string_number_in_validation(self):
        v = HouseholdInputValidator()
        result = v.validate({"household_size": 4, "electricity_kwh": "not_a_number"})
        assert not result.is_valid

    def test_sme_zero_employees_invalid(self):
        v = SMEInputValidator()
        result = v.validate({"num_employees": 0})
        assert not result.is_valid
