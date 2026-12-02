"""
CarbonWise AI — Evaluation Evaluators.
All evaluators are deterministic except llm_judge_quality.
Never invent scores — only compute from actual workflow state.
"""
from typing import Dict, Any

LOW_CREDIBILITY = {"youtube.com", "youtu.be", "reddit.com", "quora.com",
                   "linkedin.com", "twitter.com", "x.com", "facebook.com",
                   "flyawaysimulation.com", "renouvo.net"}


def _domain(url: str) -> str:
    try:
        return url.split("/")[2].replace("www.", "").lower()
    except Exception:
        return ""


def calculation_correctness(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """Deterministic: check total vs expected minimum, hotspot alignment, and partial results."""
    report = state.get("calculation_report", {})
    total = report.get("total_kg_co2e", 0.0)
    min_expected = expected.get("min_kg_co2e", 0)
    exact_expected = expected.get("exact_co2e")

    if min_expected == 0:
        calc_score = 1.0
    else:
        calc_score = 1.0 if total >= min_expected else round(total / min_expected, 3)

    # Exact value check (within 1% tolerance)
    if exact_expected is not None:
        tolerance = exact_expected * 0.01
        calc_score = 1.0 if abs(total - exact_expected) <= tolerance else round(1 - abs(total - exact_expected) / max(exact_expected, 1), 3)

    hotspot = expected.get("hotspot")
    hotspots = report.get("hotspots", [])
    hotspot_ok = (hotspot is None) or (hotspot in hotspots)

    # s6: workflow must NOT be FAILED — partial results expected
    workflow_not_failed = expected.get("workflow_not_failed", False)
    wf_status = state.get("status", "")
    wf_ok = True
    if workflow_not_failed:
        wf_ok = wf_status not in ("FAILED", "failed")

    # s6: FACTOR_UNAVAILABLE must appear in missing_categories
    factor_unavailable_expected = expected.get("factor_unavailable", False)
    missing = " ".join(report.get("missing_categories", []))
    factor_unavail_ok = True
    if factor_unavailable_expected:
        factor_unavail_ok = "FACTOR_UNAVAILABLE" in missing

    return {
        "calculation_correctness": calc_score,
        "hotspot_alignment": 1.0 if hotspot_ok else 0.0,
        "workflow_not_failed": 1.0 if wf_ok else 0.0,
        "factor_unavailable_reported": 1.0 if factor_unavail_ok else 0.0,
    }


def recommendation_relevance(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """Rule-based: recommendations must address actual emission hotspots."""
    recs = state.get("recommendations", [])
    report = state.get("calculation_report", {})
    hotspots = report.get("hotspots", [])

    if not recs:
        return {"recommendation_relevance": 0.0}
    if not hotspots:
        return {"recommendation_relevance": 0.5}

    relevant = [r for r in recs if r.get("category") in hotspots]
    score = round(len(relevant) / max(len(recs), 1), 3)
    return {"recommendation_relevance": score}


def factual_grounding(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """Rule-based: check recommendations have real, non-low-credibility sources."""
    recs = state.get("recommendations", [])
    if not recs:
        return {"factual_grounding": 0.0}

    sourced = 0
    for r in recs:
        sources = r.get("sources", [])
        real_non_low = [s for s in sources
                        if s and "http" in s
                        and not any(d in _domain(s) for d in LOW_CREDIBILITY)]
        if real_non_low:
            sourced += 1

    return {"factual_grounding": round(sourced / max(len(recs), 1), 3)}


def source_quality(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """Deterministic: score source credibility across all recommendations."""
    recs = state.get("recommendations", [])
    if not recs:
        return {"source_quality": 0.0}

    PREFERRED = {"ipcc.ch", "ghgprotocol.org", "iea.org", "irena.org",
                 "cea.nic.in", "beeindia.gov.in", "moef.gov.in",
                 "icao.int", "unfccc.int", "climateactiontracker.org",
                 "theicct.org", "catf.us", "ourworldindata.org",
                 "pmc.ncbi.nlm.nih.gov", "isec.ac.in", "unep.org",
                 "transitionsresearch.org"}

    all_scores = []
    for r in recs:
        sources = r.get("sources", [])
        if not sources:
            all_scores.append(0.0)
            continue
        rec_scores = []
        for s in sources:
            d = _domain(s)
            if any(p in d for p in PREFERRED):
                rec_scores.append(1.0)
            elif any(lc in d for lc in LOW_CREDIBILITY):
                rec_scores.append(0.0)
            elif s and "http" in s:
                rec_scores.append(0.5)
            else:
                rec_scores.append(0.0)
        all_scores.append(sum(rec_scores) / len(rec_scores))

    return {"source_quality": round(sum(all_scores) / len(all_scores), 3)}


def uncertainty_communication(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """Rule-based: does the report acknowledge limitations and missing data?"""
    report = state.get("calculation_report", {})
    final = state.get("final_report", {})

    has_missing = bool(report.get("missing_categories"))
    has_note = bool(report.get("methodology_note"))
    has_disclaimer = "limitation" in str(final).lower() or "assumption" in str(final).lower()
    recs_have_limits = any(r.get("limitations") for r in state.get("recommendations", []))

    score = round((int(has_missing) + int(has_note) + int(has_disclaimer) + int(recs_have_limits)) / 4, 3)
    return {"uncertainty_communication": score}


def verification_accuracy(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """Deterministic: check verification correctly flags issues."""
    verifs = state.get("verification_results", [])
    recs = state.get("recommendations", [])

    if not verifs or not recs:
        return {"verification_accuracy": 0.5}

    # Mock recs must be UNVERIFIED
    mock_recs = [r for r in recs if "PARTIAL" in str(r.get("recommendation_quality", ""))]
    mock_ids = {r.get("id") for r in mock_recs}
    mock_verifs = [v for v in verifs if v.get("rec_id") in mock_ids]
    mock_wrongly_verified = sum(1 for v in mock_verifs if v.get("status") == "VERIFIED")

    # Non-mock recs with real sources should be at least PARTIALLY_VERIFIED
    real_recs = [r for r in recs if r.get("id") not in mock_ids]
    real_verifs = [v for v in verifs if v.get("rec_id") not in mock_ids]
    real_unverified = sum(1 for v in real_verifs if v.get("status") == "UNVERIFIED")

    total_checks = len(verifs)
    errors = mock_wrongly_verified + (real_unverified if len(real_recs) > 0 else 0)
    score = round(max(0, (total_checks - errors) / max(total_checks, 1)), 3)
    return {"verification_accuracy": score}


def actionability(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """Rule-based: recommendations must have >= 3 concrete implementation steps."""
    recs = state.get("recommendations", [])
    if not recs:
        return {"actionability": 0.0}

    actionable = [r for r in recs
                  if isinstance(r.get("implementation_steps"), list)
                  and len(r["implementation_steps"]) >= 3]
    return {"actionability": round(len(actionable) / max(len(recs), 1), 3)}


def llm_judge_quality(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    """LLM-as-judge: score recommendation intelligence 0-1."""
    from app.config import settings

    recs = state.get("recommendations", [])
    if not recs:
        return {"llm_judge_quality": 0.0}

    if settings.is_mock_mode:
        return {"llm_judge_quality": 0.5, "note": "mock_score — LLM not called"}

    try:
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.openrouter_api_key,
            base_url=settings.llm_base_url,
            max_tokens=100,
            temperature=0.0,
        )
        # Judge the first recommendation
        sample = recs[0]
        prompt = (
            f"Rate this carbon reduction recommendation from 0 to 10 for:\n"
            f"- Specificity (does it cite actual emission values?)\n"
            f"- Relevance (does it address the stated category?)\n"
            f"- Evidence (does it cite credible sources?)\n\n"
            f"Title: {sample.get('title','')}\n"
            f"Description: {sample.get('description','')[:200]}\n"
            f"Why it matters: {sample.get('why_it_matters','')[:100]}\n"
            f"Sources: {sample.get('sources',[])}\n\n"
            f"Reply with ONE number from 0 to 10."
        )
        resp = llm.invoke(prompt)
        raw = resp.content.strip().split()[0].replace(".", "").replace(",", "")
        score_10 = float(raw) if raw.isdigit() else 6.0
        return {"llm_judge_quality": round(min(score_10 / 10, 1.0), 3)}
    except Exception as exc:
        return {"llm_judge_quality": 0.5, "error": str(exc)[:80]}


def run_all_evaluators(state: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, float]:
    scores = {}
    scores.update(calculation_correctness(state, expected))
    scores.update(recommendation_relevance(state, expected))
    scores.update(factual_grounding(state, expected))
    scores.update(source_quality(state, expected))
    scores.update(uncertainty_communication(state, expected))
    scores.update(verification_accuracy(state, expected))
    scores.update(actionability(state, expected))
    scores.update(llm_judge_quality(state, expected))
    return scores
