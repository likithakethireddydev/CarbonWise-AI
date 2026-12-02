"""
Agent 6 - ReportAgent
Consolidates all state into a final structured report (JSON + PDF).
Derives honest execution status from actual agent outcomes.
"""
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict

from app.workflows.state import WorkflowState

logger = logging.getLogger(__name__)
REPORTS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "reports")


def _derive_status(state: WorkflowState) -> str:
    """
    Determine honest overall status.
    PARTIAL_SUCCESS is valid when factors are unavailable — not FAILED.
    """
    errors = state.get("errors", [])
    report = state.get("calculation_report", {})
    recs = state.get("recommendations", [])
    verification = state.get("verification_results", [])
    research = state.get("research_findings", [])

    # Hard failure: no report at all
    if not report:
        return "FAILED"

    # Partial results (factor unavailable) → PARTIAL_SUCCESS, not FAILED
    has_partial = report.get("has_partial_results", False)
    total = report.get("total_kg_co2e", 0)

    # Only FAILED if no calculation was possible AND it's not a partial scenario
    if total == 0 and not has_partial:
        # Check if it was truly a partial (factor unavailable) or a real failure
        missing = " ".join(report.get("missing_categories", []))
        if "FACTOR_UNAVAILABLE" in missing:
            return "PARTIAL_SUCCESS"
        return "FAILED"

    real_research = [r for r in research if r.get("is_real", False)]
    verified_count = sum(1 for v in verification if v.get("status") == "VERIFIED")
    partial_count = sum(1 for v in verification if v.get("status") == "PARTIALLY_VERIFIED")
    partial_recs = any("PARTIAL" in str(r.get("recommendation_quality", "")) for r in recs)

    has_errors = len(errors) > 0
    no_real_research = len(real_research) == 0
    low_verification = (verified_count + partial_count) < len(verification) * 0.5

    if has_errors or no_real_research or partial_recs or low_verification or has_partial:
        return "PARTIAL_SUCCESS"

    return "SUCCESS"


class ReportAgent:

    def run(self, state: WorkflowState) -> WorkflowState:
        log = list(state.get("execution_log", []))
        errors = list(state.get("errors", []))
        log.append("ReportAgent: generating final report")

        assessment_id = state.get("assessment_id", "unknown")
        atype = state.get("assessment_type", "household")
        report = state.get("calculation_report", {})
        recs = state.get("recommendations", [])
        verification = state.get("verification_results", [])
        research = state.get("research_findings", [])

        # Annotate recommendations with verification status
        ver_map = {v.get("rec_id", ""): v.get("status", "UNVERIFIED") for v in verification}
        annotated_recs = []
        for r in recs:
            r_copy = dict(r)
            r_copy["verification_status"] = ver_map.get(r.get("id", ""), "UNVERIFIED")
            annotated_recs.append(r_copy)

        # Real sources only
        real_research = [r for r in research if r.get("is_real", False)]
        unavailable_research = [r for r in research if r.get("status") == "UNAVAILABLE"]
        seen_urls: set = set()
        all_sources = []
        for f in real_research:
            url = f.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                all_sources.append({"title": f.get("title", ""), "url": url})

        # Agent statuses
        agent_statuses = dict(state.get("agent_statuses", {}))
        partial_recs = any("PARTIAL" in str(r.get("recommendation_quality", "")) for r in recs)
        agent_statuses["strategy_agent"] = "PARTIAL" if partial_recs else "SUCCESS"
        agent_statuses["research_agent"] = (
            "SUCCESS" if real_research else
            "PARTIAL" if len(unavailable_research) < len(research) else
            "UNAVAILABLE"
        )

        overall_status = _derive_status(state)
        log.append(f"ReportAgent: overall workflow status = {overall_status}")

        final_report: Dict[str, Any] = {
            "assessment_id": assessment_id,
            "assessment_type": atype,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "reporting_period": report.get("reporting_period", "monthly"),
            "overall_status": overall_status,
            "agent_statuses": agent_statuses,
            "calculation_summary": {
                "total_kg_co2e": report.get("total_kg_co2e", 0),
                "total_tonnes_co2e": report.get("total_tonnes_co2e", 0),
                "per_person_kg_co2e": report.get("per_person_kg_co2e"),
                "hotspots": report.get("hotspots", []),
                "missing_categories": report.get("missing_categories", []),
                "methodology_note": report.get("methodology_note", ""),
            },
            "emission_breakdown": report.get("results", []),
            "recommendations": annotated_recs,
            "verification_summary": {
                "total": len(verification),
                "verified": sum(1 for v in verification if v.get("status") == "VERIFIED"),
                "partially_verified": sum(1 for v in verification if v.get("status") == "PARTIALLY_VERIFIED"),
                "unverified": sum(1 for v in verification if v.get("status") == "UNVERIFIED"),
                "revision_count": state.get("revision_count", 0),
            },
            "research_summary": {
                "total_results": len(research),
                "real_results": len(real_research),
                "unavailable_count": len(unavailable_research),
                "sources_used": len(all_sources),
            },
            "sources": all_sources,
            "errors": errors,
            "limitations": [
                "Missing activity categories were excluded from totals — not set to zero.",
                "Emission factors are from published sources; actual values may differ.",
                "Flight factors do not include non-CO2 radiative forcing effects.",
                "Waste factor assumes landfill disposal — composting has lower emissions.",
            ] + (["Research unavailable — recommendations based on documented best practices only."]
                 if not real_research else []),
            "disclaimer": (
                "CarbonWise AI — informational use only. "
                "Consult a qualified carbon accounting professional for compliance reporting."
            ),
        }

        pdf_path = None
        try:
            os.makedirs(REPORTS_DIR, exist_ok=True)
            from app.reports.pdf_generator import generate_pdf
            pdf_path = generate_pdf(final_report, REPORTS_DIR)
            log.append(f"ReportAgent: PDF saved at {pdf_path}")
            agent_statuses["report_agent"] = "SUCCESS"
        except Exception as exc:
            logger.warning("PDF generation failed: %s", exc)
            errors.append(f"PDF generation warning: {exc}")
            agent_statuses["report_agent"] = "PARTIAL"

        state["final_report"] = final_report
        state["pdf_path"] = pdf_path
        state["status"] = overall_status
        state["agent_statuses"] = agent_statuses
        state["execution_log"] = log
        state["errors"] = errors
        return state
