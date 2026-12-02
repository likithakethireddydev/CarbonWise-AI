"""Agent run / status / trace endpoints."""
from fastapi import APIRouter, HTTPException
from app.services.assessment_service import get_run_status, start_assessment
from typing import Dict, Any

router = APIRouter(prefix="/api/v1/agents")


@router.post("/run")
def run_agents(payload: Dict[str, Any]):
    """
    Manually trigger the agent workflow.
    Body: {"type": "household"|"sme", ...activity fields...}
    """
    atype = payload.pop("type", "household")
    assessment_id = start_assessment(atype, payload)
    return {"run_id": assessment_id, "status": "completed"}


@router.get("/status/{run_id}")
def agent_status(run_id: str):
    state = get_run_status(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")
    return {
        "run_id": run_id,
        "status": state.get("status"),
        "execution_log": state.get("execution_log", []),
        "errors": state.get("errors", []),
    }


@router.get("/traces/{run_id}")
def agent_traces(run_id: str):
    state = get_run_status(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")
    return {
        "run_id": run_id,
        "execution_log": state.get("execution_log", []),
        "agent_outputs": {
            "data_collection": state.get("validated_data"),
            "calculation": state.get("calculation_report"),
            "research_findings_count": len(state.get("research_findings", [])),
            "recommendations_count": len(state.get("recommendations", [])),
            "verification_results": state.get("verification_results", []),
            "revision_count": state.get("revision_count", 0),
        },
    }
