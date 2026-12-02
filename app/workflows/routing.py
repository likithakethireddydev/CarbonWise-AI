"""
Conditional edge routing for LangGraph workflow.
"""
from app.workflows.state import WorkflowState


def route_after_verification(state: WorkflowState) -> str:
    """After verification: pass or revision loop (max 2 revisions)."""
    if state.get("verification_passed", False) or state.get("revision_count", 0) >= 2:
        return "generate_report"
    return "handle_revision"


def route_after_collection(state: WorkflowState) -> str:
    """
    After data collection:
    - Hard failure (no validated_data at all) → handle_error
    - Partial (some factors unavailable) → still proceed to calculate_emissions
      so we can produce a partial report with FACTOR_UNAVAILABLE labels
    - Success → calculate_emissions
    """
    errors = state.get("errors", [])
    validated = state.get("validated_data")

    # Only route to error if data collection itself failed completely
    if validated is None and errors:
        return "handle_error"

    # Factor unavailability is handled inside the calculator — proceed normally
    return "calculate_emissions"
