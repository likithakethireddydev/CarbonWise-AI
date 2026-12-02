"""
Agent 4 - StrategyAgent
LLM-powered recommendations grounded in per-activity emission data + Tavily research.
Addresses the dominant emission source within each category.
Supports optional appliance and flight-route context.
Never fabricates sources or invents percentages.
"""
import json
import logging
from collections import defaultdict
from typing import Any, List, Dict, Optional

from app.workflows.state import WorkflowState
from app.config import settings

logger = logging.getLogger(__name__)

LOW_CREDIBILITY_DOMAINS = {
    "youtube.com", "youtu.be", "flyawaysimulation.com", "flightsimulator.com",
    "reddit.com", "quora.com", "wikipedia.org", "linkedin.com",
    "twitter.com", "x.com", "facebook.com", "renouvo.net",
}

PREFERRED_DOMAINS = {
    "ipcc.ch", "ghgprotocol.org", "iea.org", "irena.org",
    "cea.nic.in", "beeindia.gov.in", "moef.gov.in", "powermin.gov.in",
    "icao.int", "unfccc.int", "climateactiontracker.org",
    "theicct.org", "catf.us", "ourworldindata.org",
    "pmc.ncbi.nlm.nih.gov", "isec.ac.in", "unep.org",
    "transitionsresearch.org",
}


def _source_tier(url: str) -> str:
    if not url:
        return "unknown"
    try:
        domain = url.split("/")[2].replace("www.", "").lower()
    except IndexError:
        return "unknown"
    if any(d in domain for d in PREFERRED_DOMAINS):
        return "preferred"
    if any(d in domain for d in LOW_CREDIBILITY_DOMAINS):
        return "low"
    return "acceptable"


def _filter_sources(research: List[Dict]) -> List[Dict]:
    tagged = [{**r, "source_tier": _source_tier(r.get("url", ""))} for r in research]
    return sorted(tagged, key=lambda x: {"preferred": 0, "acceptable": 1, "low": 2, "unknown": 3}[x["source_tier"]])


PROMPT = """\
You are a carbon reduction specialist for {country}.
Generate specific, evidence-based recommendations for this {atype} assessment.

## Emission Results ({period})
Total household emissions: {total_kg} kg CO2e

## Per-Activity Emission Breakdown — sorted largest to smallest
{activity_lines}

## Top Emission Hotspots
{hotspot_lines}

## Appliance Context (if provided)
{appliance_context}

## Flight Route Context (if provided)
{flight_context}

## Real Research — grouped by category
Only cite URLs from the matching category group below.
Do NOT cite YouTube, Facebook, Reddit, LinkedIn, simulation, or gaming websites.
Preferred sources: government agencies, IPCC, IEA, CEA, BEE, GHG Protocol, peer-reviewed journals.
{research_text}

## Strict Instructions
1. TRANSPORT: The activity breakdown above is sorted largest to smallest.
   Address the DOMINANT source (highest kg) first — not the smallest vehicle type.
   If petrol car is 384 kg and two-wheeler is 29 kg, focus on petrol car strategies:
   carpooling, trip consolidation, public transport mode shift, or EV transition.
   Only recommend two-wheeler EV if the two-wheeler itself is a top-3 contributor.

2. FLIGHTS: Only suggest train alternatives when:
   - A specific route is provided in Flight Route Context AND rail connectivity exists, OR
   - You explicitly qualify with "for routes under 500 km where rail is available".
   Never invent a specific km threshold as a universal rule.

3. ELECTRICITY: Prioritise behaviour optimisation first (settings, usage patterns,
   unplugging standby). Reference BEE star-ratings if appliance data is provided.
   New appliance purchase is a secondary recommendation.

4. Only state a reduction percentage if it is explicitly present in the cited research content.
   If no percentage is found, OMIT estimated_reduction_pct entirely — do not guess.

5. Each recommendation must reference actual kg CO2e values from the breakdown above.
6. Do NOT fabricate statistics, percentages, or source URLs.

Return a JSON array. Each object must have exactly these fields:
1. "id": string e.g. "rec_001"
2. "title": specific action under 10 words
3. "category": matching hotspot category
4. "priority": "high"|"medium"|"low"
5. "description": 2-3 sentences referencing actual kg CO2e values
6. "why_it_matters": one sentence citing actual emission value
7. "implementation_steps": list of 3-5 actionable steps for {country}
8. "estimated_reduction_pct": only if explicitly in cited research — else OMIT
9. "cost": "low"|"medium"|"high"|"variable"
10. "difficulty": "easy"|"moderate"|"hard"
11. "sources": list of real URLs from matching category research (empty list if none)
12. "limitations": specific constraints or assumptions

Return ONLY the JSON array. No markdown fences, no preamble.
"""


def _build_appliance_context(validated_data: Dict) -> str:
    appliances = validated_data.get("appliances") or []
    if not appliances:
        return "No appliance data provided."
    lines = []
    for a in appliances:
        if isinstance(a, dict):
            name = a.get("name", "unknown")
            watts = a.get("power_watts")
            hours = a.get("usage_hours_per_day")
            age = a.get("age_years")
            bee = a.get("bee_star_rating")
            monthly_kwh = round((watts * hours * 30) / 1000, 1) if watts and hours else None
            line = f"  - {name}"
            if watts:
                line += f" ({watts}W"
            if hours:
                line += f", {hours}h/day"
            if monthly_kwh:
                line += f" ≈ {monthly_kwh} kWh/month"
            if watts:
                line += ")"
            if age:
                line += f" | Age: {age} years"
            if bee:
                line += f" | BEE: {bee}-star"
            lines.append(line)
    return "\n".join(lines)


def _build_flight_context(validated_data: Dict) -> str:
    routes = validated_data.get("flight_routes") or []
    if not routes:
        return "No specific flight route information provided."
    lines = []
    for r in routes:
        if isinstance(r, dict):
            origin = r.get("origin", "?")
            dest = r.get("destination", "?")
            freq = r.get("frequency_per_month")
            line = f"  - {origin} → {dest}"
            if freq:
                line += f" ({freq}x/month)"
            lines.append(line)
    return "\n".join(lines)


def _build_fallback_recs(
    hotspots: List[str],
    activity_emissions: List[Dict],
    emissions_by_cat: Dict[str, float],
    period: str,
    real_research: List[Dict],
) -> List[Dict[str, Any]]:
    """Honest partial recs targeting dominant activity per category."""
    source_urls = [r["url"] for r in real_research
                   if r.get("url") and _source_tier(r["url"]) != "low"]

    dominant: Dict[str, Dict] = {}
    for a in activity_emissions:
        cat = a["category"]
        if cat not in dominant or a["emissions_kg_co2e"] > dominant[cat]["emissions_kg_co2e"]:
            dominant[cat] = a

    ACTIONS: Dict[str, Dict] = {
        "electricity": {
            "title": "Optimise electricity usage before replacing appliances",
            "steps": [
                "Set AC to 24-26°C — each degree below 24°C increases consumption significantly",
                "Replace remaining incandescent bulbs with BEE 5-star LED equivalents",
                "Unplug chargers, TVs, and set-top boxes when not in use — standby can be 10% of bill",
                "Check appliance BEE star rating before next purchase decision",
            ],
            "cost": "low", "difficulty": "easy",
            "limitations": "Actual savings depend on current appliance efficiency and usage patterns",
        },
        "transport": {
            "title": "Reduce petrol car journeys through consolidation",
            "steps": [
                "Plan weekly errands to combine multiple trips — fewer journeys, same outcomes",
                "Use metro or bus for predictable daily commutes where available",
                "Carpool with colleagues on regular work routes",
                "Service the car every 10,000 km — poor maintenance increases fuel consumption by 10-20%",
                "Consider EV when due for vehicle replacement; evaluate total cost of ownership",
            ],
            "cost": "low", "difficulty": "easy",
            "limitations": "Depends on public transport availability; EV requires upfront investment",
        },
        "cooking_fuel": {
            "title": "Improve cooking efficiency to reduce LPG consumption",
            "steps": [
                "Use a pressure cooker — reduces cooking time and gas use by 50-70%",
                "Keep burners and burner caps clean for complete combustion",
                "Match burner size to pot size to avoid heat waste",
                "Consider induction for high-frequency cooking tasks",
            ],
            "cost": "low", "difficulty": "easy",
            "limitations": "Induction requires reliable electricity supply",
        },
        "flight": {
            "title": "Replace qualifying short-haul flights with trains",
            "steps": [
                "For routes under 500 km with direct rail, compare journey time vs flight time",
                "Use video conferencing for meetings where travel is not essential",
                "If flying is necessary, choose direct flights to avoid extra fuel burn at takeoff",
            ],
            "cost": "variable", "difficulty": "moderate",
            "limitations": "Rail alternatives depend on specific route and connectivity — not all routes have viable trains",
        },
        "waste": {
            "title": "Reduce waste sent to landfill through segregation",
            "steps": [
                "Separate wet (organic) and dry waste at source daily",
                "Compost kitchen scraps — reduces landfill methane generation",
                "Reduce single-use packaging at purchase",
            ],
            "cost": "low", "difficulty": "easy",
            "limitations": "Municipal composting collection varies by city",
        },
        "fuel": {
            "title": "Reduce diesel generator usage",
            "steps": [
                "Track generator hours monthly to identify reduction opportunities",
                "Install solar with battery backup for daytime loads",
                "Regular servicing improves combustion efficiency",
            ],
            "cost": "high", "difficulty": "hard",
            "limitations": "Solar installation has 5-8 year payback period in India",
        },
    }

    recs = []
    for i, cat in enumerate(hotspots[:4]):
        info = ACTIONS.get(cat, {
            "title": f"Reduce {cat.replace('_',' ')} emissions",
            "steps": ["Audit current consumption", "Identify top sources", "Implement efficiency measures"],
            "cost": "variable", "difficulty": "moderate",
            "limitations": "Detailed assessment required",
        })
        em = emissions_by_cat.get(cat, 0)
        dom = dominant.get(cat, {})
        dom_desc = ""
        if dom and dom.get("emissions_kg_co2e", 0) > 0:
            dom_desc = (f" The dominant activity is {dom.get('activity_type','').replace('_',' ')} "
                        f"at {dom.get('emissions_kg_co2e',0):.1f} kg CO2e/{period}.")

        recs.append({
            "id": f"rec_{i+1:03d}",
            "title": info["title"],
            "category": cat,
            "priority": "high" if i == 0 else ("medium" if i == 1 else "low"),
            "description": (
                f"Your {cat.replace('_',' ')} emissions total {em:.1f} kg CO2e/{period}.{dom_desc} "
                f"{info['title']} is a practical starting point."
            ),
            "why_it_matters": f"{cat.replace('_',' ').capitalize()} contributes {em:.1f} kg CO2e/{period} to your footprint.",
            "implementation_steps": info["steps"],
            "cost": info["cost"],
            "difficulty": info["difficulty"],
            "sources": source_urls[:2],
            "limitations": info["limitations"],
            "recommendation_quality": "PARTIAL — LLM unavailable; based on documented best practices",
        })
    return recs


class StrategyAgent:

    def run(self, state: WorkflowState) -> WorkflowState:
        log = list(state.get("execution_log", []))
        errors = list(state.get("errors", []))
        agent_statuses = dict(state.get("agent_statuses", {}))
        log.append("StrategyAgent: START")

        report = state.get("calculation_report", {})
        research = state.get("research_findings", [])
        revision_count = state.get("revision_count", 0)
        validated = state.get("validated_data") or {}

        if not report:
            errors.append("StrategyAgent: no calculation_report")
            agent_statuses["strategy_agent"] = "FAILED"
            state.update({"recommendations": [], "errors": errors,
                          "execution_log": log, "agent_statuses": agent_statuses})
            return state

        hotspots = report.get("hotspots", [])
        total_kg = report.get("total_kg_co2e", 0)
        period = report.get("reporting_period", "monthly")
        atype = state.get("assessment_type", "household")
        country = validated.get("country", "india")

        # Per-activity emissions sorted by size within each category
        results = report.get("results", [])
        emissions_by_cat: Dict[str, float] = {}
        for r in results:
            cat = r["category"]
            emissions_by_cat[cat] = emissions_by_cat.get(cat, 0) + r["emissions_kg_co2e"]

        # Sort all activities globally by emission size
        sorted_results = sorted(results, key=lambda x: x["emissions_kg_co2e"], reverse=True)
        activity_lines_parts = []
        for r in sorted_results:
            if r["emissions_kg_co2e"] > 0 or r["activity_value"] == 0:
                activity_lines_parts.append(
                    f"  [{r['category']}] {r['activity_type'].replace('_',' ')}: "
                    f"{r['activity_value']} {r['activity_unit']} "
                    f"= {r['emissions_kg_co2e']:.2f} kg CO2e/{period}"
                )
        activity_lines = "\n".join(activity_lines_parts) or "No activity data"

        hotspot_lines = "\n".join(
            f"- {cat}: {emissions_by_cat.get(cat, 0):.2f} kg CO2e/{period}"
            for cat in hotspots
        )

        # Appliance and flight context
        appliance_context = _build_appliance_context(validated)
        flight_context = _build_flight_context(validated)

        # Filter and rank research by credibility
        real_research = _filter_sources([r for r in research if r.get("is_real", False)])

        by_category: dict = defaultdict(list)
        for r in real_research[:15]:
            cat = r.get("hotspot_category", "general")
            by_category[cat].append(r)

        research_sections = []
        for cat in hotspots + ["general"]:
            entries = by_category.get(cat, [])
            if entries:
                research_sections.append(f"### [{cat}] — {len(entries)} sources")
                for r in entries[:3]:
                    tier = r.get("source_tier", "?")
                    research_sections.append(
                        f"  [tier={tier}] URL: {r.get('url','')}\n"
                        f"  Title: {r.get('title','')}\n"
                        f"  Content: {r.get('content','')[:300]}"
                    )
        research_text = "\n".join(research_sections) if research_sections else "NO_REAL_RESEARCH_AVAILABLE"

        pref = sum(1 for r in real_research if r.get("source_tier") == "preferred")
        acc  = sum(1 for r in real_research if r.get("source_tier") == "acceptable")
        low  = sum(1 for r in real_research if r.get("source_tier") == "low")
        log.append(f"StrategyAgent: sources — {pref} preferred, {acc} acceptable, {low} low-credibility excluded from primary evidence")

        if settings.is_mock_mode:
            log.append("StrategyAgent: MOCK_MODE=true — LLM not called")
            recs = _build_fallback_recs(hotspots, results, emissions_by_cat, period, real_research)
            agent_statuses["strategy_agent"] = "MOCK"
            state.update({"recommendations": recs, "errors": errors,
                          "execution_log": log, "agent_statuses": agent_statuses})
            return state

        revision_note = ""
        if revision_count > 0:
            prev = state.get("verification_results", [])
            issues = [i for r in prev if r.get("status") == "UNVERIFIED" for i in r.get("issues", [])]
            if issues:
                revision_note = (
                    f"\n\n## REVISION #{revision_count} — fix these issues:\n"
                    + "\n".join(f"- {i}" for i in issues[:5])
                )
                log.append(f"StrategyAgent: revision #{revision_count}, {len(issues)} issues")

        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model=settings.llm_model,
                api_key=settings.openrouter_api_key,
                base_url=settings.llm_base_url,
                max_tokens=3000,
                temperature=0.1,
            )

            prompt = PROMPT.format(
                n=min(5, max(3, len(hotspots) + 1)),
                atype=atype,
                country=country,
                total_kg=round(total_kg, 2),
                period=period,
                activity_lines=activity_lines,
                hotspot_lines=hotspot_lines,
                appliance_context=appliance_context,
                flight_context=flight_context,
                research_text=research_text,
            ) + revision_note

            log.append(f"StrategyAgent: calling {settings.llm_model} (temp=0.1)")
            response = llm.invoke(prompt)
            content = response.content.strip()

            if content.startswith("```"):
                lines = content.split("\n")
                content = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

            recs = json.loads(content)
            if not isinstance(recs, list):
                recs = [recs]

            for rec in recs:
                rec["research_available"] = len(real_research) > 0
                rec.pop("recommendation_quality", None)

            log.append(f"StrategyAgent: DONE | {len(recs)} recommendations via LLM")
            agent_statuses["strategy_agent"] = "SUCCESS"

        except json.JSONDecodeError as exc:
            errors.append(f"StrategyAgent: LLM returned invalid JSON — {exc}")
            recs = _build_fallback_recs(hotspots, results, emissions_by_cat, period, real_research)
            agent_statuses["strategy_agent"] = "PARTIAL"

        except Exception as exc:
            errors.append(f"StrategyAgent: LLM error — {str(exc)[:200]}")
            recs = _build_fallback_recs(hotspots, results, emissions_by_cat, period, real_research)
            agent_statuses["strategy_agent"] = "PARTIAL"

        state["recommendations"] = recs
        state["agent_statuses"] = agent_statuses
        state["execution_log"] = log
        state["errors"] = errors
        return state
