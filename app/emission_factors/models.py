"""
Pydantic model for a single emission factor entry.
"""
from pydantic import BaseModel
from typing import Optional


class EmissionFactor(BaseModel):
    factor_id: str
    category: str           # electricity, transport, cooking_fuel, waste, water, flight, fuel
    activity_type: str      # grid_electricity_india, petrol_car_per_km, etc.
    value: float            # emission factor value
    unit: str               # kg_co2e_per_kwh, kg_co2e_per_km, etc.
    country: str
    region: str = "national"
    reference_year: int
    source_name: str
    source_url: str
    methodology: str
