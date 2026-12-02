"""Seed script — prints all loaded emission factors for verification."""
from app.emission_factors.repository import list_factors

factors = list_factors()
print(f"Total emission factors loaded: {len(factors)}\n")
for f in factors:
    print(f"  [{f.factor_id}] {f.category}/{f.activity_type} = {f.value} {f.unit} ({f.country}, {f.reference_year}) — {f.source_name}")
