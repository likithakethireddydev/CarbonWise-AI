"""
CarbonWise AI - Interactive Terminal
User enters their own household or SME data.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

# CRITICAL: clear MOCK_MODE before loading config so real LLM is used
os.environ.pop("MOCK_MODE", None)
os.environ["MOCK_MODE"] = "false"
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from app.config import settings
from app.tools.tavily_tool import get_tavily_status
from app.workflows.carbon_workflow import run_workflow


def get_float(prompt, required=False):
    """Ask for a number. Return None if skipped."""
    while True:
        val = input(prompt).strip()
        if val == "":
            if required:
                print("  This field is required. Please enter a value.")
                continue
            return None
        try:
            f = float(val)
            if f < 0:
                print("  Value cannot be negative. Try again.")
                continue
            return f
        except ValueError:
            print("  Invalid number. Try again.")


def get_int(prompt, min_val=1, max_val=9999):
    while True:
        val = input(prompt).strip()
        try:
            i = int(val)
            if i < min_val or i > max_val:
                print(f"  Must be between {min_val} and {max_val}.")
                continue
            return i
        except ValueError:
            print("  Please enter a whole number.")


def get_choice(prompt, choices):
    while True:
        val = input(prompt).strip().lower()
        if val in choices:
            return val
        print(f"  Choose from: {', '.join(choices)}")


def collect_household_input():
    print("\n" + "=" * 60)
    print("  HOUSEHOLD CARBON FOOTPRINT ASSESSMENT")
    print("=" * 60)
    print("Press Enter to skip optional fields.\n")

    data = {}

    # Basic info
    country = input("Country (india/us/uk) [india]: ").strip().lower() or "india"
    data["country"] = country
    data["household_size"] = get_int("Number of people in household: ", 1, 50)
    data["reporting_period"] = get_choice(
        "Reporting period (monthly/annual) [monthly]: ",
        ["monthly", "annual", ""]
    ) or "monthly"

    # Energy
    print("\n--- ENERGY ---")
    data["electricity_kwh"] = get_float(f"Electricity usage (kWh/{data['reporting_period']}): ")
    data["lpg_kg"]          = get_float(f"LPG / cooking gas (kg/{data['reporting_period']}): ")
    data["png_m3"]          = get_float(f"Piped natural gas (m3/{data['reporting_period']}): ")

    # Transport
    print("\n--- TRANSPORT ---")
    data["petrol_car_km"]   = get_float(f"Petrol car distance (km/{data['reporting_period']}): ")
    data["diesel_car_km"]   = get_float(f"Diesel car distance (km/{data['reporting_period']}): ")
    data["two_wheeler_km"]  = get_float(f"2-wheeler / scooter (km/{data['reporting_period']}): ")
    data["bus_km"]          = get_float(f"Bus travel (km/{data['reporting_period']}): ")
    data["metro_km"]        = get_float(f"Metro / train (km/{data['reporting_period']}): ")

    # Flights
    print("\n--- FLIGHTS ---")
    data["domestic_flight_pkm"]       = get_float("Domestic flights (passenger-km, e.g. 500): ")
    data["international_flight_pkm"]  = get_float("International flights (passenger-km, e.g. 2000): ")

    # Waste & Water
    print("\n--- WASTE & WATER ---")
    data["waste_kg"]     = get_float(f"Household waste generated (kg/{data['reporting_period']}): ")
    data["water_litres"] = get_float(f"Water consumed (litres/{data['reporting_period']}): ")

    return data


def collect_sme_input():
    print("\n" + "=" * 60)
    print("  SME CARBON FOOTPRINT ASSESSMENT")
    print("=" * 60)
    print("Press Enter to skip optional fields.\n")

    data = {}

    data["business_name"]     = input("Business name: ").strip() or "My Business"
    data["industry"]          = input("Industry (e.g. retail, IT, manufacturing): ").strip() or "general"
    data["country"]           = input("Country (india/us/uk) [india]: ").strip().lower() or "india"
    data["num_employees"]     = get_int("Number of employees: ", 1, 100000)
    data["reporting_period"]  = get_choice(
        "Reporting period (monthly/annual) [monthly]: ",
        ["monthly", "annual", ""]
    ) or "monthly"

    # Scope 2 - Electricity
    print("\n--- SCOPE 2 : ELECTRICITY ---")
    data["electricity_kwh"] = get_float(f"Electricity usage (kWh/{data['reporting_period']}): ")

    # Scope 1 - Direct fuels
    print("\n--- SCOPE 1 : DIRECT FUELS ---")
    data["diesel_litres"]   = get_float(f"Diesel for generators/vehicles (litres/{data['reporting_period']}): ")
    data["natural_gas_m3"]  = get_float(f"Natural gas (m3/{data['reporting_period']}): ")
    data["coal_kg"]         = get_float(f"Coal (kg/{data['reporting_period']}): ")

    # Scope 3 - Business travel
    print("\n--- SCOPE 3 : BUSINESS TRAVEL ---")
    data["petrol_car_km"]            = get_float(f"Petrol car (km/{data['reporting_period']}): ")
    data["diesel_car_km"]            = get_float(f"Diesel car (km/{data['reporting_period']}): ")
    data["domestic_flight_pkm"]      = get_float("Domestic flights (passenger-km): ")
    data["international_flight_pkm"] = get_float("International flights (passenger-km): ")

    # Waste & Water
    print("\n--- WASTE & WATER ---")
    data["waste_kg"]     = get_float(f"Waste generated (kg/{data['reporting_period']}): ")
    data["water_litres"] = get_float(f"Water consumed (litres/{data['reporting_period']}): ")

    return data


def print_results(state):
    print("\n\n" + "=" * 60)
    print("  CARBONWISE AI — RESULTS")
    print("=" * 60)

    # Agent log
    print("\n--- AGENT EXECUTION LOG ---")
    for entry in state.get("execution_log", []):
        print(f"  {entry}")

    # Calculations
    report = state.get("calculation_report", {})
    if report:
        print("\n--- EMISSION CALCULATIONS ---")
        print(f"  {'Category':<15} {'Activity':<35} {'Emissions':>12}")
        print("  " + "-" * 65)
        for r in report.get("results", []):
            print(f"  {r['category']:<15} {r['activity_type']:<35} {r['emissions_kg_co2e']:>8.2f} kg CO2e")
        print("  " + "-" * 65)
        print(f"  {'TOTAL':<51} {report['total_kg_co2e']:>8.2f} kg CO2e")
        print(f"  {'':51} {report['total_tonnes_co2e']:>8.4f} tonnes CO2e")
        if report.get("per_person_kg_co2e"):
            print(f"\n  Per person : {report['per_person_kg_co2e']:.2f} kg CO2e/{report.get('reporting_period','month')}")
        print(f"\n  Top Hotspots   : {', '.join(report.get('hotspots', []))}")
        if report.get("missing_categories"):
            print(f"  Missing Data   : {', '.join(report['missing_categories'])}")

    # Research
    findings = state.get("research_findings", [])
    real_findings = [f for f in findings if f.get("is_real", False)]
    unavail_findings = [f for f in findings if f.get("status") == "UNAVAILABLE"]
    print(f"\n--- RESEARCH FINDINGS ({len(real_findings)} real, {len(unavail_findings)} unavailable) ---")
    if real_findings:
        for i, f in enumerate(real_findings[:5], 1):
            print(f"  [{i}] {f.get('title','')[:70]}")
            print(f"      {f.get('url','')[:70]}")
    else:
        print("  No real research retrieved.")
        for u in unavail_findings[:3]:
            print(f"  UNAVAILABLE: {u.get('reason','')}")

    # Recommendations
    recs = state.get("recommendations", [])
    print(f"\n--- RECOMMENDATIONS ({len(recs)} strategies) ---")
    for i, rec in enumerate(recs, 1):
        print(f"\n  [{i}] {rec.get('title','N/A')}")
        print(f"       Category    : {rec.get('category','N/A')}")
        print(f"       Est. saving : {rec.get('estimated_reduction_pct','N/A')}")
        print(f"       Cost        : {rec.get('cost','N/A')}")
        print(f"       Difficulty  : {rec.get('difficulty','N/A')}")
        desc = rec.get("description", "")
        if desc:
            print(f"       Details     : {desc[:150]}")
        steps = rec.get("implementation_steps", [])
        if steps:
            print(f"       Steps       :")
            for s in steps[:3]:
                print(f"         - {s}")
        sources = rec.get("sources", [])
        if sources:
            print(f"       Sources     : {sources[0]}")

    # Verification
    verifications = state.get("verification_results", [])
    print(f"\n--- VERIFICATION RESULTS (revisions: {state.get('revision_count',0)}) ---")
    for v in verifications:
        status = v.get("status", "?")
        icon = "PASS" if status == "VERIFIED" else ("PART" if status == "PARTIALLY_VERIFIED" else "FAIL")
        print(f"  [{icon}] {v.get('title','')[:50]} — {status}")
        for issue in v.get("issues", []):
            print(f"         Issue: {issue}")

    # Final summary
    final = state.get("final_report", {})
    print("\n--- FINAL REPORT ---")
    if final:
        calc = final.get("calculation_summary", {})
        if calc:
            print(f"  Total CO2e   : {calc.get('total_kg_co2e', 0):.2f} kg / {calc.get('total_tonnes_co2e', 0):.4f} tonnes")
            print(f"  Hotspots     : {', '.join(calc.get('hotspots', []))}")
        pdf = state.get("pdf_path")
        if pdf:
            print(f"  PDF Report   : {pdf}")

    # Errors
    errors = state.get("errors", [])
    if errors:
        print("\n--- WARNINGS ---")
        for e in errors:
            print(f"  ! {e}")

    print("\n" + "=" * 60)
    print(f"  Status : {state.get('status','unknown').upper()}")
    if state.get("agent_statuses"):
        print("  Agent Statuses:")
        for agent, s in state.get("agent_statuses", {}).items():
            print(f"    {agent:<25} {s}")
    print("=" * 60)


def main():
    print("\n" + "=" * 60)
    print("       CARBONWISE AI")
    print("  Multi-Agent Carbon Footprint Estimator")
    print("=" * 60)

    # Show integration status upfront
    llm_st = settings.llm_connection_status()
    tavily_st = get_tavily_status()
    print(f"\n  LLM      : {llm_st.get('status')} ({settings.llm_model})")
    print(f"  Tavily   : {tavily_st}")
    print(f"  LangSmith: {'ENABLED' if settings.langsmith_available else 'LOCAL'}")
    if llm_st.get("status") != "CONNECTED":
        print(f"  LLM Reason: {llm_st.get('reason','')}")

    # Choose assessment type
    print("\nWhat would you like to assess?")
    print("  1. Household")
    print("  2. SME / Business")
    choice = input("\nEnter 1 or 2: ").strip()

    if choice == "1":
        data = collect_household_input()
        atype = "household"
    elif choice == "2":
        data = collect_sme_input()
        atype = "sme"
    else:
        print("Invalid choice. Exiting.")
        return

    print("\n" + "=" * 60)
    print("  Running 6-agent workflow... please wait.")
    print("=" * 60)

    state = run_workflow("user-assessment-001", atype, data)
    print_results(state)

    # Ask to run another
    again = input("\nRun another assessment? (yes/no): ").strip().lower()
    if again in ("yes", "y"):
        main()


if __name__ == "__main__":
    main()
