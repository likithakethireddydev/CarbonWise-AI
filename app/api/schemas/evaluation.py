"""Evaluation schemas."""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel


class DatasetCreateRequest(BaseModel):
    dataset_name: str = "carbonwise_eval"
    description: str = "CarbonWise AI evaluation dataset"


class EvaluationRunRequest(BaseModel):
    dataset_name: str = "carbonwise_eval"
    experiment_name: str = "baseline"


class EvaluationResultResponse(BaseModel):
    experiment_name: str
    dataset_name: str
    scores: Dict[str, float]
    details: List[Dict[str, Any]]
    source: str  # "langsmith" or "local"
