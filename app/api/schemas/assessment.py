"""Common assessment response schemas."""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class AssessmentResponse(BaseModel):
    assessment_id: str
    status: str
    message: str


class RunStatusResponse(BaseModel):
    run_id: str
    status: str
    execution_log: List[str] = []
    errors: List[str] = []
    result: Optional[Dict[str, Any]] = None


class ReportResponse(BaseModel):
    assessment_id: str
    total_kg_co2e: float
    total_tonnes_co2e: float
    hotspots: List[str]
    missing_categories: List[str]
    recommendations_count: int
    pdf_path: Optional[str]
    full_report: Dict[str, Any]
