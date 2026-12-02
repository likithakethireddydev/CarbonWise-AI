"""
Unit conversion utilities for CarbonWise AI.
Pure Python - no external dependencies.
"""
from typing import Union

Number = Union[int, float]


def kwh_to_mwh(v: Number) -> float:
    return round(v / 1000, 6)


def mwh_to_kwh(v: Number) -> float:
    return round(v * 1000, 4)


def litres_to_m3(v: Number) -> float:
    return round(v / 1000, 6)


def m3_to_litres(v: Number) -> float:
    return round(v * 1000, 4)


def km_to_miles(v: Number) -> float:
    return round(v * 0.621371, 4)


def miles_to_km(v: Number) -> float:
    return round(v * 1.60934, 4)


def kg_to_tonnes(v: Number) -> float:
    return round(v / 1000, 6)


def tonnes_to_kg(v: Number) -> float:
    return round(v * 1000, 4)


def monthly_to_annual(v: Number) -> float:
    return round(v * 12, 4)


def annual_to_monthly(v: Number) -> float:
    return round(v / 12, 6)


# Conversion registry for the generic convert() function
_CONVERSIONS: dict[tuple[str, str], callable] = {
    ("kwh", "mwh"): kwh_to_mwh,
    ("mwh", "kwh"): mwh_to_kwh,
    ("litres", "m3"): litres_to_m3,
    ("liters", "m3"): litres_to_m3,
    ("m3", "litres"): m3_to_litres,
    ("m3", "liters"): m3_to_litres,
    ("km", "miles"): km_to_miles,
    ("miles", "km"): miles_to_km,
    ("kg", "tonnes"): kg_to_tonnes,
    ("tonnes", "kg"): tonnes_to_kg,
    ("monthly", "annual"): monthly_to_annual,
    ("annual", "monthly"): annual_to_monthly,
}


def convert(value: Number, from_unit: str, to_unit: str) -> float:
    """Generic unit conversion. Raises ValueError if pair not supported."""
    key = (from_unit.lower().strip(), to_unit.lower().strip())
    if key[0] == key[1]:
        return float(value)
    fn = _CONVERSIONS.get(key)
    if fn is None:
        raise ValueError(
            f"No conversion available from '{from_unit}' to '{to_unit}'. "
            f"Supported pairs: {list(_CONVERSIONS.keys())}"
        )
    return fn(value)
