"""
LangSmith experiment runner for CarbonWise AI.
Runs real workflows, scores them with evaluators,
and pushes results to LangSmith when credentials are available.
"""
import logging
import uuid
import time
from typing import Dict, Any, List

from app.evaluation.datasets import EVAL_SCENARIOS
from app.evaluation.evaluators import run_all_evaluators
from app.workflows.carbon_workflow import run_workflow

logger = logging.getLogger(__name__)

_latest_results: Dict[str, Any] = {}


def run_experiment(dataset_name: str, experiment_name: str) -> Dict[str, Any]:
    """
    Run all eval scenarios, score with evaluators, push to LangSmith.
    Returns real results — never fabricated scores.
    """
    from app.config import settings

    experiment_id = str(uuid.uuid4())[:8]
    results = []
    all_scores: Dict[str, List[float]] = {}
    failed_scenarios = []

    logger.info("Starting experiment '%s' (id=%s) on %d scenarios",
                experiment_name, experiment_id, len(EVAL_SCENARIOS))

    for scenario in EVAL_SCENARIOS:
        scenario_id = scenario["id"]
        logger.info("  Running scenario: %s", scenario_id)
        start = time.time()
        try:
            state = run_workflow(
                scenario_id,
                scenario["type"],
                dict(scenario["input"]),
            )
            scores = run_all_evaluators(state, scenario["expected"])
            duration = round(time.time() - start, 2)
            result = {
                "scenario_id": scenario_id,
                "description": scenario.get("description", ""),
                "type": scenario["type"],
                "scores": scores,
                "duration_sec": duration,
                "workflow_status": state.get("status", "unknown"),
                "total_kg_co2e": state.get("calculation_report", {}).get("total_kg_co2e", 0),
                "recommendations_count": len(state.get("recommendations", [])),
                "research_count": sum(1 for r in state.get("research_findings", []) if r.get("is_real")),
            }
        except Exception as exc:
            logger.warning("Scenario %s failed: %s", scenario_id, exc)
            result = {
                "scenario_id": scenario_id,
                "description": scenario.get("description", ""),
                "scores": {"error": str(exc)[:100]},
                "workflow_status": "ERROR",
            }
            failed_scenarios.append(scenario_id)

        results.append(result)
        for k, v in result.get("scores", {}).items():
            if isinstance(v, (int, float)):
                all_scores.setdefault(k, []).append(v)

    aggregate = {k: round(sum(v) / len(v), 3) for k, v in all_scores.items() if v}
    source = "langsmith" if settings.langsmith_available else "LOCAL_EVALUATION"

    output = {
        "experiment_id": experiment_id,
        "experiment_name": experiment_name,
        "dataset_name": dataset_name,
        "source": source,
        "scenarios_run": len(EVAL_SCENARIOS),
        "scenarios_failed": len(failed_scenarios),
        "failed_scenario_ids": failed_scenarios,
        "aggregate_scores": aggregate,
        "details": results,
    }

    _latest_results.update(output)

    if settings.langsmith_available:
        try:
            ls_result = _push_to_langsmith(experiment_name, experiment_id, results, dataset_name)
            output["langsmith_run_id"] = ls_result.get("run_id")
            output["langsmith_url"] = ls_result.get("url")
            logger.info("LangSmith push complete: %s", ls_result)
        except Exception as exc:
            logger.warning("LangSmith push failed: %s", exc)
            output["langsmith_push_error"] = str(exc)

    return output


def _push_to_langsmith(
    experiment_name: str,
    experiment_id: str,
    results: List[Dict],
    dataset_name: str,
) -> Dict[str, Any]:
    """Push experiment results to LangSmith as traced runs."""
    from langsmith import Client
    from langsmith.schemas import RunTypeEnum

    client = Client()
    run_ids = []

    for r in results:
        try:
            run = client.create_run(
                name=f"{experiment_name}/{r['scenario_id']}",
                inputs={
                    "scenario_id": r["scenario_id"],
                    "description": r.get("description", ""),
                    "type": r.get("type", "unknown"),
                },
                outputs={
                    "scores": r.get("scores", {}),
                    "workflow_status": r.get("workflow_status", "unknown"),
                    "total_kg_co2e": r.get("total_kg_co2e", 0),
                    "recommendations_count": r.get("recommendations_count", 0),
                    "research_count": r.get("research_count", 0),
                },
                run_type="chain",
                project_name="carbonwise-ai",
                tags=[experiment_name, dataset_name, experiment_id],
            )
            run_ids.append(str(run.id) if hasattr(run, "id") else "unknown")
        except Exception as exc:
            logger.warning("Failed to push run %s: %s", r["scenario_id"], exc)

    return {
        "run_id": experiment_id,
        "runs_pushed": len(run_ids),
        "url": f"https://smith.langchain.com/projects/carbonwise-ai",
    }


def get_latest_results() -> Dict[str, Any]:
    if not _latest_results:
        return {"message": "No experiments run yet. POST /api/v1/evaluation/run first."}
    return _latest_results
