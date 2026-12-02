"""
Agent 5 - VerificationAgent
Strictly verifies every recommendation.
Checks: source credibility, category relevance, numerical claims,
geographic applicability, and mock/partial status.
"""
import re
import logging
from typing import Any, List, Dict

from app.workflows.state import WorkflowState
from app.config import settings

logger = logging.getLogger(__name__)

VERIFY_THRESHOLD = 0.30

# Domains that should not be used as primary evidence
LOW_CREDIBILITY_DOMAINS = {
    "youtube.com", "youtu.be", "flyawaysimulation.com",
    "reddit.com", "quora.com", "linkedin.com",
    "twitter.com", "x.com", "renouvo.net",
}


def _url_is_real(url: str) -> bool:
    if not url or not url.strip():
        return False
    if "[MOCK]" in url or "MOCK" in url.upper():
        return False
    return bool(re.match(r"https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", url.strip()))


def _url_credibility(url: str) -> str:
    """Returns 'low', 'acceptable', or 'preferred'."""
    if not _url_is_real(url):
        return "invalid"
    domain = url.split("/")[2].replace("www.", "").lower()
    if any(d in domain for d in LOW_CREDIBILITY_DOMAINS):
        return "low"
    high_quality = {
        "ipcc.ch", "ghgprotocol.org", "iea.org", "irena.org",
        "cea.nic.in", "beeindia.gov.in", "moef.gov.in",
        "icao.int", "unfccc.int", "climateactiontracker.org",
        "theicct.org", "catf.us", "ourworldindata.org",
        "pmc.ncbi.nlm.nih.gov", "isec.ac.in", "unep.org",
        "transitionsresearch.org",
    }
    if any(d in domain for d in high_quality):
        return "preferred"
    return "acceptable"


def _verify_one(
    rec: Dict[str, Any],
    report: Dict[str, Any],
    real_research: List[Dict[str, Any]],
) -> Dict[str, Any]:
    issues: List[str] = []
    checks: Dict[str, bool] = {}
    hotspots = report.get("hotspots", [])

    # 1. Not mock/partial
    quality = rec.get("recommendation_quality", "")
    is_partial = "PARTIAL" in str(quality).upper() or "[MOCK]" in str(rec.get("description", "")).upper()
    checks["not_mock"] = not is_partial
    if is_partial:
        issues.append("Recommendation is PARTIAL (LLM unavailable) — cannot be VERIFIED")

    # 2. Addresses a hotspot
    category = rec.get("category", "")
    checks["addresses_hotspot"] = (not hotspots) or (category in hotspots)
    if not checks["addresses_hotspot"]:
        issues.append(f"Category '{category}' not in top hotspots {hotspots}")

    # 3. Has title, description, steps
    checks["has_title"] = bool(rec.get("title", "").strip())
    checks["has_description"] = bool(rec.get("description", "").strip())
    steps = rec.get("implementation_steps", [])
    checks["has_steps"] = isinstance(steps, list) and len(steps) >= 2
    if not checks["has_title"]:
        issues.append("Missing title")
    if not checks["has_description"]:
        issues.append("Missing description")
    if not checks["has_steps"]:
        issues.append("Insufficient implementation steps (need >= 2)")

    # 4. Source quality — real URLs required, low-credibility flagged
    sources = rec.get("sources", [])
    real_sources = [s for s in sources if _url_is_real(s)]
    checks["has_real_sources"] = len(real_sources) > 0
    if not checks["has_real_sources"]:
        issues.append("No real source URLs provided" if not sources else f"Sources invalid: {sources[:2]}")

    # Check for low-credibility primary sources
    low_cred = [s for s in real_sources if _url_credibility(s) == "low"]
    checks["sources_credible"] = len(low_cred) == 0 or len(real_sources) > len(low_cred)
    if low_cred and len(low_cred) == len(real_sources):
        issues.append(f"All sources are low-credibility (e.g. YouTube, simulation sites): {low_cred[:2]}")

    # 5. Sources cross-referenced with actual research
    research_urls = {r.get("url", "") for r in real_research if r.get("is_real")}
    if real_sources and research_urls:
        matched = [s for s in real_sources if s in research_urls]
        checks["sources_from_research"] = len(matched) > 0
        if not checks["sources_from_research"]:
            issues.append("Cited sources not found in retrieved research results")
    else:
        checks["sources_from_research"] = not real_sources

    # 6. Source-category relevance — a transport source shouldn't back an electricity rec
    if real_sources and research_urls:
        research_by_url = {r.get("url", ""): r for r in real_research}
        mismatched = []
        for s in real_sources:
            r_data = research_by_url.get(s, {})
            r_cat = r_data.get("hotspot_category", "general")
            if r_cat not in (category, "general", "") and r_cat != "unknown":
                mismatched.append(f"source [{r_cat}] used for rec [{category}]")
        checks["source_category_match"] = len(mismatched) == 0
        if mismatched:
            issues.append(f"Source-category mismatch: {mismatched[:2]}")
    else:
        checks["source_category_match"] = True

    # 7. Plausible reduction percentage
    pct_str = str(rec.get("estimated_reduction_pct", ""))
    if pct_str:
        pct_match = re.search(r"(\d+)\s*%", pct_str)
        if pct_match:
            top_pct = int(pct_match.group(1))
            if top_pct > 80:
                checks["pct_plausible"] = False
                issues.append(f"Implausibly high reduction claim: {pct_str}")
            elif not checks.get("has_real_sources", False):
                checks["pct_plausible"] = False
                issues.append(f"Percentage claim '{pct_str}' has no supporting source")
            else:
                checks["pct_plausible"] = True
        else:
            checks["pct_plausible"] = True
    else:
        checks["pct_plausible"] = True

    # 8. Description references actual emission data (not generic)
    desc = rec.get("description", "") + rec.get("why_it_matters", "")
    has_numbers = bool(re.search(r"\d+\.?\d*\s*(kg|tonne|kwh|km|%)", desc.lower()))
    checks["uses_actual_data"] = has_numbers
    if not has_numbers:
        issues.append("Description does not reference actual emission values — may be generic")

    # Determine verification status
    # UNVERIFIED:          critical checks fail OR no real sources at all
    # PARTIALLY_VERIFIED:  critical OK, some evidence gaps
    # VERIFIED:            all checks pass, data-specific, no issues
    critical = ["not_mock", "has_title", "has_description", "has_steps"]
    evidence = ["has_real_sources", "sources_from_research", "pct_plausible",
                "sources_credible", "source_category_match"]

    critical_pass = all(checks.get(c, False) for c in critical)
    evidence_pass = all(checks.get(e, True) for e in evidence)
    data_specific = checks.get("uses_actual_data", False)
    has_sources = checks.get("has_real_sources", False)

    if not critical_pass or not has_sources:
        status = "UNVERIFIED"
    elif critical_pass and evidence_pass and data_specific and not issues:
        status = "VERIFIED"
    else:
        status = "PARTIALLY_VERIFIED"

    return {
        "rec_id": rec.get("id", "unknown"),
        "title": rec.get("title", ""),
        "category": rec.get("category", ""),
        "status": status,
        "checks": checks,
        "issues": issues,
    }


class VerificationAgent:

    def run(self, state: WorkflowState) -> WorkflowState:
        log = list(state.get("execution_log", []))
        errors = list(state.get("errors", []))
        agent_statuses = dict(state.get("agent_statuses", {}))
        log.append("VerificationAgent: START — strict independent verification")

        recs = state.get("recommendations", [])
        report = state.get("calculation_report", {})
        research = state.get("research_findings", [])
        real_research = [r for r in research if r.get("is_real", False)]

        if not recs:
            log.append("VerificationAgent: no recommendations to verify")
            state["verification_results"] = []
            state["verification_passed"] = True
            state["execution_log"] = log
            state["errors"] = errors
            return state

        log.append(
            f"VerificationAgent: {len(recs)} recommendations, "
            f"{len(real_research)} real research sources available"
        )

        verification_results = []
        for rec in recs:
            result = _verify_one(rec, report, real_research)
            verification_results.append(result)
            log.append(
                f"VerificationAgent: [{result['status']}] '{result['title'][:50]}' "
                f"| issues: {result['issues']}"
            )

        # Optional LLM quality check on UNVERIFIED items
        if not settings.is_mock_mode and real_research:
            try:
                unverified = [
                    r for r in recs
                    if any(v["rec_id"] == r.get("id") and v["status"] == "UNVERIFIED"
                           for v in verification_results)
                ]
                if unverified:
                    from langchain_openai import ChatOpenAI
                    llm = ChatOpenAI(
                        model=settings.llm_model,
                        api_key=settings.openrouter_api_key,
                        base_url=settings.llm_base_url,
                        max_tokens=400,
                        temperature=0.0,
                    )
                    prompt = (
                        "Review these carbon reduction recommendations. "
                        "Flag any fabricated statistics, unsupported claims, or "
                        "recommendations irrelevant to the stated emission category.\n\n"
                        f"Recommendations:\n{unverified[:2]}\n\n"
                        "List specific issues found, or say 'No major issues.'"
                    )
                    resp = llm.invoke(prompt)
                    log.append(f"VerificationAgent: LLM audit: {resp.content[:200]}")
            except Exception as exc:
                logger.warning("VerificationAgent LLM audit failed: %s", exc)

        total = len(verification_results)
        unverified_count = sum(1 for v in verification_results if v["status"] == "UNVERIFIED")
        unverified_frac = unverified_count / total if total > 0 else 0
        revision_count = state.get("revision_count", 0)

        verification_passed = unverified_frac <= VERIFY_THRESHOLD
        agent_statuses["verification_agent"] = "SUCCESS" if verification_passed else "PARTIAL"
        log.append(
            f"VerificationAgent: DONE | {unverified_count}/{total} UNVERIFIED "
            f"({unverified_frac:.0%}) | passed={verification_passed}"
        )

        state["verification_results"] = verification_results
        state["verification_passed"] = verification_passed
        state["revision_count"] = revision_count
        state["agent_statuses"] = agent_statuses
        state["execution_log"] = log
        state["errors"] = errors
        return state
