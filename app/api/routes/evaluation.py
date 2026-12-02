"""Evaluation endpoints — LangSmith datasets and experiments."""
from fastapi import APIRouter
from app.api.schemas.evaluation import DatasetCreateRequest, EvaluationRunRequest
from app.evaluation.datasets import create_evaluation_dataset
from app.evaluation.experiments import run_experiment, get_latest_results

router = APIRouter(prefix="/api/v1/evaluation")


@router.post("/datasets")
def create_dataset(req: DatasetCreateRequest):
    result = create_evaluation_dataset(req.dataset_name, req.description)
    return result


@router.post("/run")
def run_evaluation(req: EvaluationRunRequest):
    result = run_experiment(req.dataset_name, req.experiment_name)
    return result


@router.get("/results")
def evaluation_results():
    return get_latest_results()
