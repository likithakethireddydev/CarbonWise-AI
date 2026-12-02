"""Request/response schemas for SME assessment."""
from typing import Optional
from pydantic import BaseModel, Field


class SMEInput(BaseModel):
    business_name: str = Field(default="SME Business")
    industry: str = Field(default="general")
    country: str = Field(default="india")
    region: str = Field(default="national")
    num_employees: int = Field(default=10, ge=1)
    reporting_period: str = Field(default="monthly")

    # Scope 1 - Direct emissions
    diesel_litres: Optional[float] = Field(default=None, ge=0)
    natural_gas_m3: Optional[float] = Field(default=None, ge=0)
    coal_kg: Optional[float] = Field(default=None, ge=0)

    # Scope 2 - Indirect energy
    electricity_kwh: Optional[float] = Field(default=None, ge=0)

    # Scope 3 - Value chain
    petrol_car_km: Optional[float] = Field(default=None, ge=0)
    diesel_car_km: Optional[float] = Field(default=None, ge=0)
    domestic_flight_pkm: Optional[float] = Field(default=None, ge=0)
    international_flight_pkm: Optional[float] = Field(default=None, ge=0)
    waste_kg: Optional[float] = Field(default=None, ge=0)
    water_litres: Optional[float] = Field(default=None, ge=0)
