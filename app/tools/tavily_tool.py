"""
Tavily search tool — CarbonWise AI.

Uses TavilySearch (correct API for langchain-tavily >= 0.2).
When TAVILY_API_KEY is absent or search fails, results are marked
UNAVAILABLE — never replaced with fake [MOCK] data.
"""
from __future__ import annotations
import logging
import os
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

# Module-level singleton — initialized once
_tavily_instance = None
_tavily_status: str = "not_initialized"   # not_initialized | ready | unavailable


def _init_tavily() -> bool:
    """Initialize TavilySearch singleton. Returns True if ready."""
    global _tavily_instance, _tavily_status
    if _tavily_status in ("ready", "unavailable"):
        return _tavily_status == "ready"

    from app.config import settings
    if not settings.tavily_available:
        _tavily_status = "unavailable"
        logger.warning("TAVILY_API_KEY not configured — research will be UNAVAILABLE.")
        return False

    try:
        from langchain_tavily import TavilySearch
        os.environ["TAVILY_API_KEY"] = settings.tavily_api_key
        _tavily_instance = TavilySearch(max_results=5)
        _tavily_status = "ready"
        logger.info("TavilySearch initialized successfully.")
        return True
    except Exception as exc:
        _tavily_status = "unavailable"
        logger.error("TavilySearch initialization failed: %s", exc)
        return False


def _unavailable_result(query: str, reason: str) -> Dict[str, Any]:
    """Return an honest UNAVAILABLE marker — never fake data."""
    return {
        "title": f"RESEARCH_UNAVAILABLE: {query[:60]}",
        "url": "",
        "content": "",
        "score": 0.0,
        "status": "UNAVAILABLE",
        "reason": reason,
        "is_mock": False,
        "is_real": False,
    }


def _run_search(query: str, max_results: int = 3) -> List[Dict[str, Any]]:
    """
    Execute a Tavily search.
    Returns real results or a single UNAVAILABLE marker — never mock data.
    """
    if not _init_tavily():
        return [_unavailable_result(query, "TAVILY_API_KEY not configured")]

    try:
        raw = _tavily_instance.invoke({"query": query})

        # TavilySearch returns a dict: {"results": [...], "query": ..., ...}
        if isinstance(raw, dict):
            items = raw.get("results", [])
        elif isinstance(raw, list):
            items = raw
        else:
            return [_unavailable_result(query, f"Unexpected response type: {type(raw)}")]

        if not items:
            return [_unavailable_result(query, "Empty results from Tavily")]

        results = []
        for item in items[:max_results]:
            if isinstance(item, dict):
                results.append({
                    "title": item.get("title", "No title"),
                    "url": item.get("url", ""),
                    "content": item.get("content", "")[:500],
                    "score": float(item.get("score", 0.0)),
                    "published_date": item.get("published_date", ""),
                    "status": "RETRIEVED",
                    "is_real": True,
                    "is_mock": False,
                })
        return results if results else [_unavailable_result(query, "No usable results")]

    except Exception as exc:
        logger.error("Tavily search failed for '%s': %s", query, exc)
        return [_unavailable_result(query, f"Search error: {exc}")]


def get_tavily_status() -> str:
    """Return current Tavily integration status."""
    _init_tavily()
    return _tavily_status


def search_sustainability_strategies(query: str, max_results: int = 3) -> List[Dict[str, Any]]:
    return _run_search(f"carbon footprint reduction strategies {query}", max_results)


def search_emission_reduction(
    category: str, country: str = "india", max_results: int = 3
) -> List[Dict[str, Any]]:
    q = f"how to reduce {category} carbon emissions {country} practical steps evidence"
    return _run_search(q, max_results)


def search_government_guidelines(
    topic: str, country: str = "india", max_results: int = 2
) -> List[Dict[str, Any]]:
    q = f"{country} government policy guidelines {topic} carbon emissions climate action"
    return _run_search(q, max_results)
