"""
Uncertainty ranges for emission factor categories.
Based on IPCC AR6 and GHG Protocol uncertainty guidelines.
"""
from typing import Dict, Tuple

# category → (lower_pct, upper_pct) uncertainty bands
UNCERTAINTY_RANGES: Dict[str, Tuple[float, float]] = {
    "electricity": (5.0, 10.0),
    "transport": (10.0, 20.0),
    "cooking_fuel": (5.0, 10.0),
    "flight": (15.0, 25.0),
    "waste": (20.0, 50.0),
    "water": (10.0, 20.0),
    "fuel": (5.0, 10.0),
    "default": (10.0, 20.0),
}


def get_uncertainty(category: str, emissions_kg: float) -> Dict[str, float]:
    """Return lower and upper bounds for an emission estimate."""
    low_pct, high_pct = UNCERTAINTY_RANGES.get(category, UNCERTAINTY_RANGES["default"])
    return {
        "lower_bound_kg": round(emissions_kg * (1 - low_pct / 100), 4),
        "upper_bound_kg": round(emissions_kg * (1 + high_pct / 100), 4),
        "uncertainty_note": (
            f"±{low_pct}-{high_pct}% based on IPCC AR6 / GHG Protocol guidance "
            f"for {category} category"
        ),
    }
