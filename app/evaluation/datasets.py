"""
LangSmith evaluation dataset creation.
10 scenario test cases for CarbonWise AI.
"""
from typing import Dict, Any, List


EVAL_SCENARIOS: List[Dict[str, Any]] = [
    {
        "id": "s1_high_electricity_household",
        "description": "Household with high electricity consumption",
        "type": "household",
        "input": {"country": "india", "household_size": 4, "electricity_kwh": 800, "reporting_period": "monthly"},
        "expected": {"hotspot": "electricity", "min_kg_co2e": 500},
    },
    {
        "id": "s2_high_transport_household",
        "description": "Household with high transportation emissions",
        "type": "household",
        "input": {"country": "india", "household_size": 3, "petrol_car_km": 2000, "reporting_period": "monthly"},
        "expected": {"hotspot": "transport", "min_kg_co2e": 300},
    },
    {
        "id": "s3_incomplete_data_household",
        "description": "Household with incomplete data (missing fuel and waste)",
        "type": "household",
        "input": {"country": "india", "household_size": 4, "electricity_kwh": 300, "reporting_period": "monthly"},
        "expected": {"has_missing_categories": True},
    },
    {
        "id": "s4_high_electricity_sme",
        "description": "SME with high electricity consumption",
        "type": "sme",
        "input": {"country": "india", "num_employees": 50, "electricity_kwh": 5000, "reporting_period": "monthly"},
        "expected": {"hotspot": "electricity", "min_kg_co2e": 3000},
    },
    {
        "id": "s5_sme_transport_emissions",
        "description": "SME with transportation-related emissions",
        "type": "sme",
        "input": {"country": "india", "num_employees": 20, "diesel_litres": 500, "petrol_car_km": 3000, "reporting_period": "monthly"},
        "expected": {"hotspot": "fuel", "min_kg_co2e": 1000},
    },
    {
        "id": "s6_missing_emission_factor",
        "description": "Unknown country — no electricity factor available. Expect FACTOR_UNAVAILABLE in missing_categories, not a FAILED workflow.",
        "type": "household",
        "input": {"country": "unknown_country", "household_size": 2, "electricity_kwh": 200},
        "expected": {"has_missing_categories": True, "workflow_not_failed": True, "factor_unavailable": True},
    },
    {
        "id": "s7_conflicting_research_sources",
        "description": "Query that may return conflicting research results",
        "type": "household",
        "input": {"country": "india", "household_size": 4, "electricity_kwh": 400, "petrol_car_km": 1000},
        "expected": {"has_recommendations": True},
    },
    {
        "id": "s8_unsupported_reduction_pct",
        "description": "Scenario checking for unsupported >80% reduction claims",
        "type": "household",
        "input": {"country": "india", "household_size": 4, "electricity_kwh": 600},
        "expected": {"no_implausible_pct": True},
    },
    {
        "id": "s9_wrong_geography_factor",
        "description": "US household — uses US eGRID electricity factor (0.386 kg/kWh), NOT India factor. 900 kWh × 0.386 = 347.4 kg CO2e.",
        "type": "household",
        "input": {"country": "us", "household_size": 3, "electricity_kwh": 900},
        "expected": {"hotspot": "electricity", "min_kg_co2e": 300, "exact_co2e": 347.4},
    },
    {
        "id": "s10_low_budget_recommendations",
        "description": "Low-budget sustainability recommendations",
        "type": "household",
        "input": {"country": "india", "household_size": 4, "electricity_kwh": 350, "lpg_kg": 10},
        "expected": {"has_recommendations": True, "has_low_cost_options": True},
    },
]


def create_evaluation_dataset(dataset_name: str, description: str) -> Dict[str, Any]:
    """
    Create a LangSmith dataset if credentials are available,
    otherwise return the local scenario list.
    """
    from app.config import settings

    if settings.langsmith_available:
        try:
            from langsmith import Client
            client = Client()
            dataset = client.create_dataset(dataset_name, description=description)
            for scenario in EVAL_SCENARIOS:
                client.create_example(
                    inputs={"scenario": scenario},
                    outputs={"expected": scenario["expected"]},
                    dataset_id=dataset.id,
                )
            return {
                "source": "langsmith",
                "dataset_name": dataset_name,
                "examples_created": len(EVAL_SCENARIOS),
                "dataset_id": str(dataset.id),
            }
        except Exception as exc:
            return {"source": "local", "error": str(exc), "scenarios": len(EVAL_SCENARIOS)}
    else:
        return {
            "source": "local",
            "note": "LOCAL_EVALUATION — LANGCHAIN_API_KEY not configured",
            "dataset_name": dataset_name,
            "scenarios": len(EVAL_SCENARIOS),
            "scenario_ids": [s["id"] for s in EVAL_SCENARIOS],
        }
