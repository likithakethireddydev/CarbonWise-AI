"""
Assessment service — manages in-memory run state and delegates to
the LangGraph workflow. Database persistence is handled here.
"""
import uuid
import logging
from typing import Dict, Any, Optional

from app.workflows.carbon_workflow import run_workflow
from app.workflows.state import WorkflowState

logger = logging.getLogger(__name__)

# In-memory store: run_id → WorkflowState (for quick status polling)
_runs: Dict[str, WorkflowState] = {}


def start_assessment(
    assessment_type: str,
    raw_input: Dict[str, Any],
) -> str:
    """
    Kick off a workflow run synchronously and cache the result.
    Returns the assessment_id (== run_id).
    """
    assessment_id = str(uuid.uuid4())
    logger.info("Starting %s assessment id=%s", assessment_type, assessment_id)

    state = run_workflow(assessment_id, assessment_type, raw_input)
    _runs[assessment_id] = state
    logger.info("Assessment %s finished with status=%s", assessment_id, state.get("status"))
    return assessment_id


def get_run_status(run_id: str) -> Optional[WorkflowState]:
    return _runs.get(run_id)


def get_all_assessments() -> list:
    return [
        {
            "assessment_id": rid,
            "type": s.get("assessment_type"),
            "status": s.get("status"),
            "total_kg_co2e": s.get("calculation_report", {}).get("total_kg_co2e") if s.get("calculation_report") else None,
        }
        for rid, s in _runs.items()
    ]
