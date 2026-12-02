"""Tests for LangGraph workflow orchestration."""
import pytest
import uuid
from unittest.mock import patch, MagicMock

from app.workflows.routing import route_after_verification, route_after_collection
from app.workflows.state import WorkflowState


def _state(**kw) -> WorkflowState:
    base: WorkflowState = {
        "assessment_id": str(uuid.uuid4()),
        "assessment_type": "household",
        "raw_input": {},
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
    base.update(kw)
    return base


class TestRouting:

    def test_verification_passed_routes_to_report(self):
        state = _state(verification_passed=True, revision_count=0)
        assert route_after_verification(state) == "generate_report"

    def test_max_revisions_routes_to_report(self):
        state = _state(verification_passed=False, revision_count=2)
        assert route_after_verification(state) == "generate_report"

    def test_failed_verification_routes_to_revision(self):
        state = _state(verification_passed=False, revision_count=0)
        assert route_after_verification(state) == "handle_revision"

    def test_collection_error_routes_to_error_handler(self):
        state = _state(status="failed", errors=["Something went wrong"])
        assert route_after_collection(state) == "handle_error"

    def test_collection_success_routes_to_calculation(self):
        state = _state(status="running", validated_data={"electricity_kwh": 100})
        assert route_after_collection(state) == "calculate_emissions"


class TestWorkflowEndToEnd:

    def test_household_workflow_mock_mode(self):
        """Run full workflow with mock_mode=True — no real API calls."""
        import app.config as cfg
        orig = cfg.settings.mock_mode
        cfg.settings.mock_mode = True
        try:
            from app.workflows.carbon_workflow import run_workflow
            state = run_workflow(
                str(uuid.uuid4()),
                "household",
                {"electricity_kwh": 300, "household_size": 4, "country": "india"},
            )
        finally:
            cfg.settings.mock_mode = orig
        assert state["status"] in ("SUCCESS", "PARTIAL_SUCCESS", "FAILED")
        assert state["assessment_id"] is not None
        assert len(state["execution_log"]) > 0

    def test_calculation_report_always_generated(self):
        """Even in mock mode, the deterministic calculator must produce a report."""
        import app.config as cfg
        orig = cfg.settings.mock_mode
        cfg.settings.mock_mode = True
        try:
            from app.workflows.carbon_workflow import run_workflow
            state = run_workflow(
                str(uuid.uuid4()),
                "household",
                {"electricity_kwh": 500, "lpg_kg": 10, "household_size": 3, "country": "india"},
            )
        finally:
            cfg.settings.mock_mode = orig
        assert state.get("calculation_report") is not None
        report = state["calculation_report"]
        assert report["total_kg_co2e"] > 0
