"""
Quick validation — real APIs, no LangSmith experiment loop.
Runs household + SME workflows and shows all 6 agent statuses.
"""
import sys, os, time, uuid
sys.path.insert(0, os.path.dirname(__file__))
os.environ.pop("MOCK_MODE", None)
os.environ["MOCK_MODE"] = "false"
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from app.config import settings
from app.tools.tavily_tool import get_tavily_status
from app.workflows.carbon_workflow import run_workflow
from app.agents.strategy_agent import _source_tier
from app.emission_factors.audit import get_audit_summary

print("=" * 65)
print("  CARBONWISE AI — QUICK VALIDATION")
print("=" * 65)
llm_st = settings.llm_connection_status()
print(f"  LLM       : {llm_st['status']} | {settings.llm_model}")
print(f"  Tavily    : {get_tavily_status()}")
print(f"  LangSmith : {'ENABLED' if settings.langsmith_available else 'LOCAL'}")
print(f"  Mock mode : {settings.is_mock_mode}")

summary = get_audit_summary()
print(f"\n  Factor Audit: {summary['VERIFIED']} VERIFIED | "
      f"{summary['PARTIALLY_VERIFIED']} PARTIAL | "
      f"{summary['UNVERIFIED']} UNVERIFIED")

# ── Household assessment ───────────────────────────────────
print("\n--- HOUSEHOLD (India, synthetic demo data) ---")
t0 = time.time()
hh = run_workflow("demo-hh-final", "household", {
    "country": "india", "household_size": 4, "reporting_period": "monthly",
    "electricity_kwh": 305, "lpg_kg": 13,
    "petrol_car_km": 2000, "two_wheeler_km": 500, "bus_km": 800,
    "domestic_flight_pkm": 400, "waste_kg": 20, "water_litres": 200,
})
hh_dur = round(time.time() - t0, 1)
hh_r = hh.get("calculation_report", {})
print(f"  Completed in     : {hh_dur}s")
print(f"  Total            : {hh_r.get('total_kg_co2e', 0):.4f} kg CO2e/month")
print(f"  Verified total   : {hh_r.get('verified_total_kg_co2e', 0):.4f} kg CO2e/month")
print(f"  Indicative       : {hh_r.get('indicative_kg_co2e', 0):.4f} kg CO2e/month (water, UNVERIFIED)")
print(f"  Hotspots         : {hh_r.get('hotspots')}")
print(f"  Missing          : {hh_r.get('missing_categories', [])}")
recs = hh.get("recommendations", [])
verifs = hh.get("verification_results", [])
verified = sum(1 for v in verifs if v["status"] == "VERIFIED")
print(f"  Recommendations  : {len(recs)} | Verified: {verified}/{len(verifs)}")
for rec in recs[:3]:
    q = "[LLM]" if not rec.get("recommendation_quality") else "[PARTIAL]"
    pct = rec.get("estimated_reduction_pct", "not stated")
    print(f"    {q} [{rec.get('priority','?').upper()}] {rec.get('category','')}: {rec.get('title','')}")
    for src in rec.get("sources", [])[:1]:
        print(f"         [{_source_tier(src)}] {src[:60]}")

print(f"\n  Overall status   : {hh.get('status')}")
if hh.get("pdf_path"):
    print(f"  PDF              : {hh['pdf_path']}")

# ── SME assessment ─────────────────────────────────────────
print("\n--- SME (India, synthetic demo data, mock mode) ---")
os.environ["MOCK_MODE"] = "true"
sme = run_workflow("demo-sme-final", "sme", {
    "country": "india", "num_employees": 25,
    "electricity_kwh": 3000, "diesel_litres": 150,
    "reporting_period": "monthly",
})
os.environ["MOCK_MODE"] = "false"
sme_r = sme.get("calculation_report", {})
print(f"  Total            : {sme_r.get('total_kg_co2e', 0):.2f} kg CO2e/month")
print(f"  Hotspots         : {sme_r.get('hotspots')}")
print(f"  Status           : {sme.get('status')}")

# ── s6 partial scenario ────────────────────────────────────
print("\n--- s6: Unknown country (PARTIAL_SUCCESS, not FAILED) ---")
os.environ["MOCK_MODE"] = "true"
s6 = run_workflow(str(uuid.uuid4()), "household",
    {"country": "unknown_country", "household_size": 2, "electricity_kwh": 200})
os.environ["MOCK_MODE"] = "false"
s6_r = s6.get("calculation_report", {})
missing_str = " ".join(s6_r.get("missing_categories", []))
print(f"  Status           : {s6.get('status')}")
print(f"  FACTOR_UNAVAILABLE present: {'FACTOR_UNAVAILABLE' in missing_str}")
print(f"  NOT FAILED: {s6.get('status') != 'FAILED'}")

# ── s9 US factor scenario ──────────────────────────────────
print("\n--- s9: US country (EPA eGRID 0.386, NOT India 0.716) ---")
os.environ["MOCK_MODE"] = "true"
s9 = run_workflow(str(uuid.uuid4()), "household",
    {"country": "us", "household_size": 3, "electricity_kwh": 900})
os.environ["MOCK_MODE"] = "false"
s9_r = s9.get("calculation_report", {})
elec = next((r for r in s9_r.get("results", []) if r["category"] == "electricity"), None)
if elec:
    print(f"  Factor used      : {elec['emission_factor']} (expected 0.386)")
    print(f"  Source           : {elec['factor_source']}")
    print(f"  Emissions        : {elec['emissions_kg_co2e']:.1f} kg (expected 347.4)")
    print(f"  US factor correct: {abs(elec['emission_factor'] - 0.386) < 0.001}")

# ── Six-agent status ───────────────────────────────────────
print("\n" + "=" * 65)
print("SIX-AGENT STATUS (Household run)")
print("=" * 65)
agent_order = ["data_collection_agent", "calculation_agent", "research_agent",
               "strategy_agent", "verification_agent", "report_agent"]
for i, agent in enumerate(agent_order, 1):
    status = hh.get("agent_statuses", {}).get(agent, "NOT_REPORTED")
    print(f"  {i}. {agent:<35} {status}")
print(f"\n  OVERALL: {hh.get('status','?').upper()}")

print("\n" + "=" * 65)
print("  Quick validation complete.")
print("=" * 65)
