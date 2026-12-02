"""
Agent 3 - ResearchAgent
Targeted Tavily searches per hotspot category.
Strict URL deduplication. Category-relevance tagging.
Never silently substitutes mock data.
"""
import logging
from typing import Any, List, Dict

from app.workflows.state import WorkflowState
from app.tools.tavily_tool import _run_search, get_tavily_status

logger = logging.getLogger(__name__)

# Targeted queries per category — specific enough to get relevant results
CATEGORY_QUERIES: Dict[str, List[str]] = {
    "electricity": [
        "India household electricity carbon reduction LED solar BEE energy efficiency",
        "Bureau of Energy Efficiency India residential energy saving measures",
    ],
    "transport": [
        "petrol car two-wheeler carbon emission reduction India EV public transport",
        "India road transport emission reduction carpooling fuel efficiency strategies",
    ],
    "cooking_fuel": [
        "LPG cooking emission reduction India induction electric cooking switch",
        "clean cooking fuel India Pradhan Mantri Ujjwala carbon footprint",
    ],
    "flight": [
        "domestic aviation carbon emission India train alternative short haul flights",
        "flight emission reduction India sustainable aviation alternatives",
    ],
    "waste": [
        "India municipal solid waste carbon emission reduction composting segregation",
        "household waste management India methane landfill reduction",
    ],
    "fuel": [
        "diesel generator emission reduction India solar alternative SME",
        "India industrial fuel carbon reduction energy audit SME",
    ],
    "water": [
        "India water supply carbon footprint reduction rainwater harvesting",
    ],
}

GENERAL_QUERIES = [
    "India household carbon footprint reduction 2023 practical steps evidence",
]


def _is_relevant(result: Dict, category: str) -> bool:
    """
    Heuristic relevance check — reject results that are
    clearly about a different category than what was searched.
    """
    if not result.get("is_real"):
        return False
    text = (result.get("title", "") + " " + result.get("content", "")).lower()

    # Category-specific keywords that should appear
    relevance_keywords = {
        "electricity": ["energy", "electric", "solar", "power", "kwh", "led", "efficiency"],
        "transport": ["transport", "vehicle", "car", "bike", "road", "fuel", "emission", "ev"],
        "cooking_fuel": ["cooking", "lpg", "gas", "fuel", "kitchen", "stove"],
        "flight": ["flight", "aviation", "air travel", "aircraft", "airline", "train"],
        "waste": ["waste", "landfill", "compost", "recycle", "municipal", "solid"],
        "fuel": ["diesel", "generator", "fuel", "combustion", "industrial"],
        "water": ["water", "supply", "treatment", "consumption", "litre"],
    }
    keywords = relevance_keywords.get(category, [])
    if not keywords:
        return True
    return any(kw in text for kw in keywords)


class ResearchAgent:

    def run(self, state: WorkflowState) -> WorkflowState:
        log = list(state.get("execution_log", []))
        errors = list(state.get("errors", []))
        agent_statuses = dict(state.get("agent_statuses", {}))
        log.append("ResearchAgent: START")

        tavily_status = get_tavily_status()
        log.append(f"ResearchAgent: Tavily status = {tavily_status}")

        report = state.get("calculation_report")
        if not report:
            errors.append("ResearchAgent: no calculation_report — skipping")
            agent_statuses["research_agent"] = "SKIPPED"
            state.update({"research_findings": [], "research_status": "SKIPPED",
                          "errors": errors, "execution_log": log,
                          "agent_statuses": agent_statuses})
            return state

        hotspots: List[str] = report.get("hotspots", [])
        atype = state.get("assessment_type", "household")
        country = (state.get("validated_data") or {}).get("country", "india")

        findings: List[Dict[str, Any]] = []
        seen_urls: set = set()
        per_category_counts: Dict[str, int] = {}

        def _add_results(results, category, query_type):
            added = 0
            for r in results:
                url = r.get("url", "")
                if r.get("status") == "UNAVAILABLE":
                    findings.append({**r, "hotspot_category": category,
                                     "search_query_type": query_type})
                    return added
                if url in seen_urls:
                    continue  # strict dedup
                if not _is_relevant(r, category):
                    log.append(f"ResearchAgent: rejected irrelevant result for [{category}]: {r.get('title','')[:50]}")
                    continue
                seen_urls.add(url)
                findings.append({**r, "hotspot_category": category,
                                  "search_query_type": query_type})
                added += 1
            return added

        # Targeted per-hotspot searches
        for category in hotspots[:4]:
            queries = CATEGORY_QUERIES.get(category, [
                f"{category.replace('_',' ')} carbon emission reduction {country} practical"
            ])
            cat_count = 0
            for q in queries[:2]:
                log.append(f"ResearchAgent: [{category}] searching — '{q[:70]}'")
                results = _run_search(q, max_results=3)
                cat_count += _add_results(results, category, "targeted")
            per_category_counts[category] = cat_count
            log.append(f"ResearchAgent: [{category}] — {cat_count} relevant sources added")

        # General sustainability search
        for q in GENERAL_QUERIES:
            log.append(f"ResearchAgent: [general] — '{q[:70]}'")
            results = _run_search(q, max_results=2)
            _add_results(results, "general", "general_strategy")

        real_count = sum(1 for f in findings if f.get("is_real", False))
        unavail_count = sum(1 for f in findings if f.get("status") == "UNAVAILABLE")
        research_status = (
            "SUCCESS" if real_count >= 4
            else "PARTIAL" if real_count > 0
            else "UNAVAILABLE"
        )
        agent_statuses["research_agent"] = research_status

        log.append(
            f"ResearchAgent: DONE | {real_count} real | {unavail_count} unavailable | "
            f"{len(seen_urls)} unique URLs | per-category: {per_category_counts}"
        )

        state["research_findings"] = findings
        state["research_status"] = research_status
        state["agent_statuses"] = agent_statuses
        state["execution_log"] = log
        state["errors"] = errors
        return state
