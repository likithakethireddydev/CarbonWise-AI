"""
Emission Factor Repository.
Country-aware lookup with explicit FACTOR_UNAVAILABLE status.
Never substitutes a factor from an unrelated geography silently.
"""
from typing import Optional, Dict, Tuple
from app.emission_factors.models import EmissionFactor
from app.emission_factors.seed_data import EMISSION_FACTORS

# Indexes
_by_id: Dict[str, EmissionFactor] = {f.factor_id: f for f in EMISSION_FACTORS}
_by_key: Dict[Tuple[str, str, str], EmissionFactor] = {
    (f.category, f.activity_type, f.country): f for f in EMISSION_FACTORS
}

# Country-to-electricity-activity mapping
# Maps user-provided country to the correct activity_type in the repository
COUNTRY_ELECTRICITY_MAP: Dict[str, str] = {
    "india":  "grid_electricity_india",
    "uk":     "grid_electricity_uk",
    "us":     "grid_electricity_us",
    "usa":    "grid_electricity_us",
    "united states": "grid_electricity_us",
    "united kingdom": "grid_electricity_uk",
}


def get_factor(
    category: str,
    activity_type: str,
    country: str = "india",
) -> Optional[EmissionFactor]:
    """
    Return matching EmissionFactor or None.
    Tries exact country match first, then global fallback.
    Does NOT silently cross-substitute geography.
    """
    key = (category.lower(), activity_type.lower(), country.lower())
    factor = _by_key.get(key)
    if factor:
        return factor
    # Fallback only to 'global' — never to a different named country
    key_global = (category.lower(), activity_type.lower(), "global")
    return _by_key.get(key_global)


def get_electricity_factor(country: str) -> Optional[EmissionFactor]:
    """
    Country-aware electricity factor lookup.
    Returns the correct national grid factor or None.
    """
    country_lower = country.lower()
    activity_type = COUNTRY_ELECTRICITY_MAP.get(country_lower)
    if not activity_type:
        return None
    # Canonical country keys used in the repository index
    canonical = {
        "grid_electricity_india": "india",
        "grid_electricity_uk": "uk",
        "grid_electricity_us": "us",
    }
    canonical_country = canonical.get(activity_type, country_lower)
    return get_factor("electricity", activity_type, canonical_country)


def get_factor_by_id(factor_id: str) -> Optional[EmissionFactor]:
    return _by_id.get(factor_id)


def list_factors(
    category: Optional[str] = None,
    country: Optional[str] = None,
) -> list:
    results = list(EMISSION_FACTORS)
    if category:
        results = [f for f in results if f.category.lower() == category.lower()]
    if country:
        results = [f for f in results if f.country.lower() == country.lower()]
    return results


def factor_available(category: str, activity_type: str, country: str = "india") -> bool:
    return get_factor(category, activity_type, country) is not None


def all_factor_ids() -> list:
    return list(_by_id.keys())
