"""Assessment endpoints."""
import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Any, Dict

from app.api.schemas.household import HouseholdInput
from app.api.schemas.sme import SMEInput
from app.api.schemas.assessment import AssessmentResponse, ReportResponse, RunStatusResponse
from app.services.assessment_service import start_assessment, get_run_status, get_all_assessments
from app.services.report_service import get_report
from app.calculations.emission_calculator import calculate_household, calculate_sme

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


@router.post("/assessment/household", response_model=AssessmentResponse)
def run_household_assessment(data: HouseholdInput):
    """Submit a household carbon footprint assessment and run all 6 agents."""
    try:
        assessment_id = start_assessment("household", data.model_dump())
        state = get_run_status(assessment_id)
        status = state.get("status", "completed") if state else "completed"
        return AssessmentResponse(
            assessment_id=assessment_id,
            status=status,
            message="Household assessment completed. Use /assessment/{id}/report for results.",
        )
    except Exception as exc:
        logger.exception("household assessment error")
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/assessment/sme", response_model=AssessmentResponse)
def run_sme_assessment(data: SMEInput):
    """Submit an SME carbon footprint assessment."""
    try:
        assessment_id = start_assessment("sme", data.model_dump())
        state = get_run_status(assessment_id)
        status = state.get("status", "completed") if state else "completed"
        return AssessmentResponse(
            assessment_id=assessment_id,
            status=status,
            message="SME assessment completed. Use /assessment/{id}/report for results.",
        )
    except Exception as exc:
        logger.exception("sme assessment error")
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/carbon/calculate")
def quick_calculate(data: Dict[str, Any]):
    """Quick deterministic emission calculation without running agents."""
    atype = data.pop("type", "household")
    country = data.get("country", "india")
    import uuid
    aid = str(uuid.uuid4())
    if atype == "sme":
        report = calculate_sme(aid, data, country=country)
    else:
        report = calculate_household(aid, data, country=country)
    return report.model_dump()


@router.get("/assessment/{assessment_id}/report")
def get_assessment_report(assessment_id: str):
    """Retrieve the full report for a completed assessment."""
    report = get_report(assessment_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Assessment {assessment_id} not found.")
    return report


@router.get("/assessment/history")
def assessment_history():
    """List all assessments with summary info."""
    return get_all_assessments()


@router.get("/recommendations/{assessment_id}")
def get_recommendations(assessment_id: str):
    """Retrieve recommendations for a completed assessment."""
    state = get_run_status(assessment_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Assessment {assessment_id} not found.")
    return {
        "assessment_id": assessment_id,
        "recommendations": state.get("recommendations", []),
        "verification_results": state.get("verification_results", []),
    }
