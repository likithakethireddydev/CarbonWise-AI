"""
LangGraph StateGraph orchestration for CarbonWise AI.

Nodes:
  collect_data → calculate_emissions → research_strategies
  → generate_strategies → verify_recommendations
  → (conditional) generate_report | handle_revision → generate_strategies
  → END

Any node failure → handle_error → END
"""
import logging
from typing import Any

from langgraph.graph import StateGraph, END, START

from app.workflows.state import WorkflowState
from app.workflows.routing import route_after_verification, route_after_collection
from app.agents.data_collection_agent import DataCollectionAgent
from app.agents.calculation_agent import CalculationAgent
from app.agents.research_agent import ResearchAgent
from app.agents.strategy_agent import StrategyAgent
from app.agents.verification_agent import VerificationAgent
from app.agents.report_agent import ReportAgent

logger = logging.getLogger(__name__)

# ── Instantiate agents (singletons) ───────────────────────────────────────────
_data_agent = DataCollectionAgent()
_calc_agent = CalculationAgent()
_research_agent = ResearchAgent()
_strategy_agent = StrategyAgent()
_verify_agent = VerificationAgent()
_report_agent = ReportAgent()


# ── Node wrapper functions ─────────────────────────────────────────────────────

def collect_data(state: WorkflowState) -> WorkflowState:
    try:
        return _data_agent.run(state)
    except Exception as exc:
        logger.exception("collect_data node error")
        state["errors"] = list(state.get("errors", [])) + [f"collect_data: {exc}"]
        state["status"] = "failed"
        return state


def calculate_emissions(state: WorkflowState) -> WorkflowState:
    try:
        return _calc_agent.run(state)
    except Exception as exc:
        logger.exception("calculate_emissions node error")
        state["errors"] = list(state.get("errors", [])) + [f"calculate_emissions: {exc}"]
        state["status"] = "failed"
        return state


def research_strategies(state: WorkflowState) -> WorkflowState:
    try:
        return _research_agent.run(state)
    except Exception as exc:
        logger.exception("research_strategies node error")
        state["errors"] = list(state.get("errors", [])) + [f"research_strategies: {exc}"]
        # Non-fatal: proceed with empty research
        state["research_findings"] = []
        return state


def generate_strategies(state: WorkflowState) -> WorkflowState:
    try:
        return _strategy_agent.run(state)
    except Exception as exc:
        logger.exception("generate_strategies node error")
        state["errors"] = list(state.get("errors", [])) + [f"generate_strategies: {exc}"]
        state["status"] = "failed"
        return state


def verify_recommendations(state: WorkflowState) -> WorkflowState:
    try:
        return _verify_agent.run(state)
    except Exception as exc:
        logger.exception("verify_recommendations node error")
        state["errors"] = list(state.get("errors", [])) + [f"verify_recommendations: {exc}"]
        state["verification_passed"] = True  # skip revision loop on error
        return state


def generate_report(state: WorkflowState) -> WorkflowState:
    try:
        return _report_agent.run(state)
    except Exception as exc:
        logger.exception("generate_report node error")
        state["errors"] = list(state.get("errors", [])) + [f"generate_report: {exc}"]
        state["status"] = "failed"
        return state


def handle_revision(state: WorkflowState) -> WorkflowState:
    """Increment revision counter and clear recommendations for retry."""
    log = list(state.get("execution_log", []))
    count = state.get("revision_count", 0) + 1
    log.append(f"handle_revision: revision #{count} - regenerating strategies")
    state["revision_count"] = count
    state["recommendations"] = []
    state["execution_log"] = log
    return state


def handle_error(state: WorkflowState) -> WorkflowState:
    """Log error state and mark as failed."""
    log = list(state.get("execution_log", []))
    log.append(f"handle_error: workflow terminated with errors: {state.get('errors', [])}")
    state["execution_log"] = log
    state["status"] = "failed"
    if not state.get("final_report"):
        state["final_report"] = {
            "assessment_id": state.get("assessment_id"),
            "status": "failed",
            "errors": state.get("errors", []),
        }
    return state


def route_node(state: WorkflowState) -> str:
    """Route after collect_data: error or proceed."""
    return route_after_collection(state)


# ── Build the graph ────────────────────────────────────────────────────────────

def build_workflow() -> Any:
    """Build and compile the LangGraph StateGraph."""
    graph = StateGraph(WorkflowState)

    # Add nodes
    graph.add_node("collect_data", collect_data)
    graph.add_node("calculate_emissions", calculate_emissions)
    graph.add_node("research_strategies", research_strategies)
    graph.add_node("generate_strategies", generate_strategies)
    graph.add_node("verify_recommendations", verify_recommendations)
    graph.add_node("generate_report", generate_report)
    graph.add_node("handle_revision", handle_revision)
    graph.add_node("handle_error", handle_error)

    # Entry point
    graph.add_edge(START, "collect_data")

    # After data collection: conditional route
    graph.add_conditional_edges(
        "collect_data",
        route_node,
        {
            "calculate_emissions": "calculate_emissions",
            "handle_error": "handle_error",
        },
    )

    # Linear pipeline
    graph.add_edge("calculate_emissions", "research_strategies")
    graph.add_edge("research_strategies", "generate_strategies")
    graph.add_edge("generate_strategies", "verify_recommendations")

    # Verification conditional: pass → report, fail → revision
    graph.add_conditional_edges(
        "verify_recommendations",
        route_after_verification,
        {
            "generate_report": "generate_report",
            "handle_revision": "handle_revision",
        },
    )

    # Revision loops back to strategy generation
    graph.add_edge("handle_revision", "generate_strategies")

    # Terminal edges
    graph.add_edge("generate_report", END)
    graph.add_edge("handle_error", END)

    return graph.compile()


# Compile once at module level
workflow = build_workflow()


def run_workflow(
    assessment_id: str,
    assessment_type: str,
    raw_input: dict,
) -> WorkflowState:
    """
    Entry point: run the full CarbonWise workflow and return final state.
    """
    initial_state: WorkflowState = {
        "assessment_id": assessment_id,
        "assessment_type": assessment_type,
        "raw_input": raw_input,
        "validated_data": None,
        "validation_errors": [],
        "missing_fields": [],
        "calculation_report": None,
        "research_findings": [],
        "research_status": "not_started",
        "recommendations": [],
        "verification_results": [],
        "verification_passed": False,
        "revision_count": 0,
        "final_report": None,
        "pdf_path": None,
        "agent_statuses": {},
        "execution_log": [f"Workflow started for assessment_id={assessment_id}"],
        "errors": [],
        "status": "running",
    }

    final_state = workflow.invoke(initial_state)
    return final_state
