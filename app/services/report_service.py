"""Report service — retrieves and formats final reports."""
import logging
from typing import Optional, Dict, Any

from app.services.assessment_service import get_run_status

logger = logging.getLogger(__name__)


def get_report(assessment_id: str) -> Optional[Dict[str, Any]]:
    state = get_run_status(assessment_id)
    if state is None:
        return None
    return {
        "assessment_id": assessment_id,
        "status": state.get("status"),
        "calculation_report": state.get("calculation_report"),
        "recommendations": state.get("recommendations", []),
        "verification_results": state.get("verification_results", []),
        "final_report": state.get("final_report"),
        "pdf_path": state.get("pdf_path"),
        "execution_log": state.get("execution_log", []),
        "errors": state.get("errors", []),
    }
