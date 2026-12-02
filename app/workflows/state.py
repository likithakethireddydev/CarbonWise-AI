"""LangGraph WorkflowState TypedDict for CarbonWise AI."""
from typing import TypedDict, Optional, List, Dict, Any


class WorkflowState(TypedDict):
    # Input
    assessment_id: str
    assessment_type: str          # "household" | "sme"
    raw_input: Dict[str, Any]

    # Agent 1
    validated_data: Optional[Dict[str, Any]]
    validation_errors: List[str]
    missing_fields: List[str]

    # Agent 2
    calculation_report: Optional[Dict[str, Any]]

    # Agent 3
    research_findings: List[Dict[str, Any]]
    research_status: str          # "SUCCESS" | "PARTIAL" | "UNAVAILABLE"

    # Agent 4
    recommendations: List[Dict[str, Any]]

    # Agent 5
    verification_results: List[Dict[str, Any]]
    verification_passed: bool
    revision_count: int

    # Agent 6
    final_report: Optional[Dict[str, Any]]
    pdf_path: Optional[str]

    # Honest execution tracking
    agent_statuses: Dict[str, str]   # agent_name → SUCCESS|PARTIAL|MOCK|FAILED|SKIPPED
    execution_log: List[str]
    errors: List[str]
    status: str    # "running" | "SUCCESS" | "PARTIAL_SUCCESS" | "FAILED"
