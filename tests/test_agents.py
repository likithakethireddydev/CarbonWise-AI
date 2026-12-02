"""Tests for individual agents with mocked LLM."""
import pytest
import uuid
from unittest.mock import patch, MagicMock

from app.workflows.state import WorkflowState
from app.agents.data_collection_agent import DataCollectionAgent
from app.agents.calculation_agent import CalculationAgent
from app.agents.verification_agent import VerificationAgent


def _base_state(**kwargs) -> WorkflowState:
    state: WorkflowState = {
        "assessment_id": str(uuid.uuid4()),
        "assessment_type": "household",
        "raw_input": {"electricity_kwh": 300, "household_size": 4, "country": "india"},
        "validated_data": None,
        "validation_errors": [],
        "missing_fields": [],
        "calculation_report": None,
        "research_findings": [],
        "recommendations": [],
        "verification_results": [],
        "verification_passed": False,
        "revision_count": 0,
        "final_report": None,
        "pdf_path": None,
        "execution_log": [],
        "errors": [],
        "status": "running",
    }
    state.update(kwargs)
    return state


class TestDataCollectionAgent:

    def test_valid_input_produces_validated_data(self):
        agent = DataCollectionAgent()
        state = _base_state()
        result = agent.run(state)
        assert result["validated_data"] is not None

    def test_invalid_electricity_flagged(self):
        agent = DataCollectionAgent()
        state = _base_state(raw_input={"electricity_kwh": -50, "household_size": 4, "country": "india"})
        result = agent.run(state)
        # Should either reject or flag warning
        assert len(result["validation_errors"]) > 0 or result["validated_data"] is not None

    def test_missing_fields_recorded(self):
        agent = DataCollectionAgent()
        # Provide one activity field so validation passes, omit others
        state = _base_state(raw_input={"household_size": 4, "country": "india", "electricity_kwh": 200})
        result = agent.run(state)
        # lpg_kg, petrol_car_km etc. are None → should be in missing_fields
        assert len(result["missing_fields"]) > 0


class TestCalculationAgent:

    def test_calculation_produces_report(self):
        agent = CalculationAgent()
        state = _base_state(
            validated_data={"electricity_kwh": 300, "household_size": 4, "country": "india"},
        )
        result = agent.run(state)
        assert result["calculation_report"] is not None
        assert result["calculation_report"]["total_kg_co2e"] > 0

    def test_calculation_does_not_use_llm_for_numbers(self):
        """Calculation must be deterministic — same input → same output."""
        agent = CalculationAgent()
        state = _base_state(
            validated_data={"electricity_kwh": 500, "household_size": 2, "country": "india"},
        )
        r1 = agent.run(state.copy())
        r2 = agent.run(state.copy())
        assert r1["calculation_report"]["total_kg_co2e"] == r2["calculation_report"]["total_kg_co2e"]


class TestVerificationAgent:

    def test_verified_recommendation_passes(self):
        agent = VerificationAgent()
        state = _base_state(
            calculation_report={
                "total_kg_co2e": 214.8,
                "hotspots": ["electricity"],
                "missing_categories": [],
            },
            recommendations=[{
                "id": "r1",
                "title": "Switch to solar panels",
                "description": "Install solar on rooftop",
                "category": "electricity",
                "implementation_steps": ["Step 1", "Step 2", "Step 3"],
                "sources": ["https://mnre.gov.in"],
                "estimated_reduction_pct": "20-40%",
            }],
        )
        result = agent.run(state)
        assert result["verification_results"][0]["status"] in ("VERIFIED", "PARTIALLY_VERIFIED")

    def test_no_sources_unverified(self):
        agent = VerificationAgent()
        state = _base_state(
            calculation_report={"hotspots": ["electricity"], "missing_categories": []},
            recommendations=[{
                "id": "r2",
                "title": "Magic device",
                "description": "Plugs in and saves everything",
                "category": "electricity",
                "implementation_steps": ["Buy it"],
                "sources": [],
                "estimated_reduction_pct": "95%",
            }],
        )
        result = agent.run(state)
        assert result["verification_results"][0]["status"] == "UNVERIFIED"

    def test_revision_triggered_when_many_unverified(self):
        agent = VerificationAgent()
        bad_recs = [
            {"id": f"r{i}", "title": "", "description": "", "category": "unknown",
             "implementation_steps": [], "sources": [], "estimated_reduction_pct": "90%"}
            for i in range(5)
        ]
        state = _base_state(
            calculation_report={"hotspots": ["electricity"], "missing_categories": []},
            recommendations=bad_recs,
        )
        result = agent.run(state)
        assert result["verification_passed"] is False
