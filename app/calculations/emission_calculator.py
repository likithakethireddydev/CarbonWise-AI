"""
Deterministic emission calculator — no LLM involvement.
Formula: emissions_kg_co2e = activity_value × emission_factor.value

Country-aware electricity lookup. Partial results on unavailable factors.
Water factor (water_supply_india) is UNVERIFIED — shown as indicative,
excluded from verified_total_kg_co2e but included in total_kg_co2e.
Never sets missing activity to zero.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

from app.emission_factors.repository import get_factor, get_electricity_factor
from app.calculations.uncertainty import get_uncertainty

NOT_PROVIDED = "NOT_PROVIDED"
FACTOR_UNAVAILABLE = "FACTOR_UNAVAILABLE"
INVALID_VALUE = "INVALID_VALUE"

# Factors flagged as UNVERIFIED — included in total but excluded from verified_total
UNVERIFIED_FACTOR_IDS = {"water_supply_india"}


class EmissionResult(BaseModel):
    category: str
    activity_type: str
    activity_value: float
    activity_unit: str
    emission_factor: float
    factor_unit: str
    emissions_kg_co2e: float
    factor_source: str
    factor_year: int
    factor_geography: str
    calculation: str
    uncertainty: Optional[Dict[str, Any]] = None
    is_indicative: bool = False
    factor_id: str = ""


class CalculationReport(BaseModel):
    assessment_id: str
    assessment_type: str
    reporting_period: str
    results: List[EmissionResult]
    total_kg_co2e: float            # all results including indicative
    verified_total_kg_co2e: float   # excludes UNVERIFIED factors
    indicative_kg_co2e: float       # UNVERIFIED contributions
    total_tonnes_co2e: float
    per_person_kg_co2e: Optional[float] = None
    hotspots: List[str]
    missing_categories: List[str]
    has_partial_results: bool
    methodology_note: str


def _calc(
    category: str,
    activity_type: str,
    activity_value: float,
    activity_unit: str,
    country: str = "india",
    factor_override: Any = None,
) -> Optional[EmissionResult]:
    """Return EmissionResult if factor exists, else None."""
    factor = factor_override or get_factor(category, activity_type, country)
    if factor is None:
        return None
    emissions = round(activity_value * factor.value, 4)
    uncertainty = get_uncertainty(category, emissions)
    is_indicative = factor.factor_id in UNVERIFIED_FACTOR_IDS
    # Use the actual activity_type from the factor (not the mapping key)
    # so US electricity shows grid_electricity_us, not grid_electricity_india
    actual_type = factor.activity_type if factor_override else activity_type
    calc_str = (
        f"{activity_value} {activity_unit} x {factor.value} {factor.unit} "
        f"= {emissions} kg CO2e | {factor.source_name} ({factor.reference_year})"
        + (" [INDICATIVE]" if is_indicative else "")
    )
    return EmissionResult(
        category=category,
        activity_type=actual_type,
        activity_value=activity_value,
        activity_unit=activity_unit,
        emission_factor=factor.value,
        factor_unit=factor.unit,
        emissions_kg_co2e=emissions,
        factor_source=factor.source_name,
        factor_year=factor.reference_year,
        factor_geography=f"{factor.country}/{factor.region}",
        calculation=calc_str,
        uncertainty=uncertainty,
        is_indicative=is_indicative,
        factor_id=factor.factor_id,
    )


def _top_hotspots(results: List[EmissionResult], n: int = 3) -> List[str]:
    seen: list = []
    for r in sorted(results, key=lambda x: x.emissions_kg_co2e, reverse=True):
        if r.category not in seen:
            seen.append(r.category)
        if len(seen) >= n:
            break
    return seen


def _process_mapping(
    mapping: List[tuple],
    data: Dict[str, Any],
    country: str,
    results: List[EmissionResult],
    missing: List[str],
    electricity_factor: Any = None,
) -> None:
    for category, activity_type, data_key, unit in mapping:
        value = data.get(data_key)
        if value is None:
            missing.append(f"{category}/{data_key}:{NOT_PROVIDED}")
            continue
        try:
            value = float(value)
        except (ValueError, TypeError):
            missing.append(f"{category}/{data_key}:{INVALID_VALUE}")
            continue
        if value < 0:
            missing.append(f"{category}/{data_key}:{INVALID_VALUE} (negative)")
            continue
        override = electricity_factor if category == "electricity" else None
        result = _calc(category, activity_type, value, unit, country, override)
        if result:
            results.append(result)
        else:
            missing.append(f"{category}/{activity_type}:{FACTOR_UNAVAILABLE} (country={country})")


def _build_report(
    assessment_id: str,
    assessment_type: str,
    country: str,
    reporting_period: str,
    results: List[EmissionResult],
    missing: List[str],
    hh_size: int = 0,
    methodology: str = "",
) -> CalculationReport:
    total = round(sum(r.emissions_kg_co2e for r in results), 4)
    indicative = round(sum(r.emissions_kg_co2e for r in results if r.is_indicative), 4)
    verified_total = round(total - indicative, 4)
    has_partial = any(FACTOR_UNAVAILABLE in m for m in missing)

    return CalculationReport(
        assessment_id=assessment_id,
        assessment_type=assessment_type,
        reporting_period=reporting_period,
        results=results,
        total_kg_co2e=total,
        verified_total_kg_co2e=verified_total,
        indicative_kg_co2e=indicative,
        total_tonnes_co2e=round(total / 1000, 6),
        per_person_kg_co2e=round(total / hh_size, 4) if hh_size > 0 and total > 0 else None,
        hotspots=_top_hotspots([r for r in results if not r.is_indicative]),
        missing_categories=missing,
        has_partial_results=has_partial,
        methodology_note=methodology,
    )


def calculate_household(
    assessment_id: str,
    data: Dict[str, Any],
    country: str = "india",
    reporting_period: str = "monthly",
) -> CalculationReport:
    results: List[EmissionResult] = []
    missing: List[str] = []
    hh_size = max(int(data.get("household_size", 1)), 1)
    elec_factor = get_electricity_factor(country)

    _mapping = [
        ("electricity",  "grid_electricity_india",        "electricity_kwh",          "kWh"),
        ("cooking_fuel", "lpg_cooking_india",              "lpg_kg",                   "kg"),
        ("cooking_fuel", "png_cooking_india",              "png_m3",                   "m3"),
        ("transport",    "petrol_car_india",               "petrol_car_km",            "km"),
        ("transport",    "diesel_car_india",               "diesel_car_km",            "km"),
        ("transport",    "two_wheeler_petrol_india",       "two_wheeler_km",           "km"),
        ("transport",    "bus_india",                      "bus_km",                   "pkm"),
        ("transport",    "metro_rail_india",               "metro_km",                 "pkm"),
        ("flight",       "domestic_flight_india",          "domestic_flight_pkm",      "pkm"),
        ("flight",       "international_flight",           "international_flight_pkm", "pkm"),
        ("waste",        "municipal_solid_waste_india",    "waste_kg",                 "kg"),
        ("water",        "water_supply_treatment_india",   "water_litres",             "litres"),
    ]
    _process_mapping(_mapping, data, country, results, missing, elec_factor)

    return _build_report(
        assessment_id, "household", country, reporting_period, results, missing, hh_size,
        methodology=(
            f"GHG Protocol Scope 1 & 2. Country: {country}. "
            "Electricity: CEA 2022 (India), DEFRA 2023 (UK), EPA eGRID 2022 (US). "
            "Transport: MoEFCC India 2021 (PARTIALLY_VERIFIED — institutional access required). "
            "Cooking: IPCC 2006. Flights: ICAO 2022 (CO2 only — non-CO2 warming excluded). "
            "Waste: MoEFCC 2021 (landfill assumption, ±50% uncertainty). "
            "Water: IWA 2018 (UNVERIFIED — shown as indicative only)."
        ),
    )


def calculate_sme(
    assessment_id: str,
    data: Dict[str, Any],
    country: str = "india",
    reporting_period: str = "monthly",
) -> CalculationReport:
    results: List[EmissionResult] = []
    missing: List[str] = []
    elec_factor = get_electricity_factor(country)

    _mapping = [
        ("electricity", "grid_electricity_india",    "electricity_kwh",          "kWh"),
        ("fuel",        "natural_gas_sme",            "natural_gas_m3",           "m3"),
        ("fuel",        "diesel_generator_india",     "diesel_litres",            "litres"),
        ("fuel",        "coal_india",                 "coal_kg",                  "kg"),
        ("transport",   "petrol_car_india",           "petrol_car_km",            "km"),
        ("transport",   "diesel_car_india",           "diesel_car_km",            "km"),
        ("flight",      "domestic_flight_india",      "domestic_flight_pkm",      "pkm"),
        ("flight",      "international_flight",       "international_flight_pkm", "pkm"),
        ("waste",       "municipal_solid_waste_india","waste_kg",                 "kg"),
        ("water",       "water_supply_treatment_india","water_litres",            "litres"),
    ]
    _process_mapping(_mapping, data, country, results, missing, elec_factor)

    return _build_report(
        assessment_id, "sme", country, reporting_period, results, missing, 0,
        methodology=(
            f"GHG Protocol Scope 1 & 2 for SMEs. Country: {country}. "
            "Direct emissions (Scope 1): diesel, natural gas, coal. "
            "Indirect energy (Scope 2): purchased electricity. "
            "Electricity: CEA 2022 (India), EPA eGRID 2022 (US). "
            "Fuels: IPCC 2006, GHG Protocol."
        ),
    )
