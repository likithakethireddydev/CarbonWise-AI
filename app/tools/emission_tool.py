"""
Emission factor lookup as a LangChain-compatible tool.
"""
from langchain_core.tools import tool
from typing import Optional

from app.emission_factors.repository import get_factor, list_factors


@tool
def lookup_emission_factor(category: str, activity_type: str, country: str = "india") -> str:
    """
    Look up an emission factor by category, activity_type, and country.
    Returns factor value and metadata as a formatted string.
    """
    factor = get_factor(category, activity_type, country)
    if factor is None:
        available = [
            f"{f.activity_type} ({f.country})"
            for f in list_factors(category=category)
        ]
        return (
            f"No emission factor found for category='{category}', "
            f"activity_type='{activity_type}', country='{country}'. "
            f"Available in category '{category}': {available}"
        )
    return (
        f"Emission Factor: {factor.value} {factor.unit}\n"
        f"Activity: {factor.activity_type}\n"
        f"Category: {factor.category}\n"
        f"Country: {factor.country}\n"
        f"Source: {factor.source_name} ({factor.reference_year})\n"
        f"URL: {factor.source_url}\n"
        f"Methodology: {factor.methodology}"
    )


@tool
def list_emission_factors(category: Optional[str] = None, country: Optional[str] = None) -> str:
    """
    List available emission factors, optionally filtered by category and/or country.
    """
    factors = list_factors(category=category, country=country)
    if not factors:
        return f"No factors found for category={category}, country={country}"
    lines = [
        f"- {f.factor_id}: {f.value} {f.unit} | {f.category}/{f.activity_type} ({f.country})"
        for f in factors
    ]
    return "\n".join(lines)
