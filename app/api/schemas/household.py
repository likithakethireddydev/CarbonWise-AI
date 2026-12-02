"""Request/response schemas for household assessment.
Extended with optional appliance and flight-route information.
"""
from typing import Optional, List
from pydantic import BaseModel, Field


class ApplianceInfo(BaseModel):
    """Optional appliance detail for electricity recommendations."""
    name: str = Field(description="e.g. AC, refrigerator, washing machine")
    power_watts: Optional[float] = Field(default=None, ge=0)
    usage_hours_per_day: Optional[float] = Field(default=None, ge=0, le=24)
    age_years: Optional[int] = Field(default=None, ge=0)
    bee_star_rating: Optional[int] = Field(default=None, ge=1, le=5)


class FlightRouteInfo(BaseModel):
    """Optional flight route for train-alternative comparison."""
    origin: Optional[str] = Field(default=None, description="e.g. Delhi, Mumbai")
    destination: Optional[str] = Field(default=None, description="e.g. Bangalore")
    frequency_per_month: Optional[int] = Field(default=None, ge=0)


class HouseholdInput(BaseModel):
    country: str = Field(default="india")
    region: str = Field(default="national")
    household_size: int = Field(default=4, ge=1, le=50)
    reporting_period: str = Field(default="monthly")

    # Energy
    electricity_kwh: Optional[float] = Field(default=None, ge=0)
    lpg_kg: Optional[float] = Field(default=None, ge=0)
    png_m3: Optional[float] = Field(default=None, ge=0)

    # Optional appliance context for smarter electricity recommendations
    appliances: Optional[List[ApplianceInfo]] = Field(default=None)

    # Transport
    petrol_car_km: Optional[float] = Field(default=None, ge=0)
    diesel_car_km: Optional[float] = Field(default=None, ge=0)
    two_wheeler_km: Optional[float] = Field(default=None, ge=0)
    bus_km: Optional[float] = Field(default=None, ge=0)
    metro_km: Optional[float] = Field(default=None, ge=0)

    # Flights — optional route info for train-alternative recommendations
    domestic_flight_pkm: Optional[float] = Field(default=None, ge=0)
    international_flight_pkm: Optional[float] = Field(default=None, ge=0)
    flight_routes: Optional[List[FlightRouteInfo]] = Field(default=None)

    # Waste & water
    waste_kg: Optional[float] = Field(default=None, ge=0)
    water_litres: Optional[float] = Field(default=None, ge=0)
