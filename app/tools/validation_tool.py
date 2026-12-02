"""
Input validation — CarbonWise AI.
- Zero values are VALID activity inputs (not missing).
- None values are genuinely missing/not-provided.
- Plausibility warnings for unusual values (not rejections).
"""
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class ValidationResult(BaseModel):
    is_valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    plausibility_flags: List[str] = []   # unusual but not invalid
    standardized_data: Dict[str, Any] = {}


# Plausibility thresholds — warning only, not rejection
HOUSEHOLD_PLAUSIBILITY = {
    "electricity_kwh":           (0,   2000,  "Typical India household: 50–500 kWh/month"),
    "lpg_kg":                    (0,    50,   "Typical India household: 3–15 kg/month"),
    "png_m3":                    (0,   100,   "Typical India household: 2–20 m3/month"),
    "petrol_car_km":             (0,  5000,   "Typical India household: 200–1500 km/month"),
    "diesel_car_km":             (0,  5000,   "Typical India household: 200–1500 km/month"),
    "two_wheeler_km":            (0,  2000,   "Typical India 2-wheeler: 100–800 km/month"),
    "waste_kg":                  (0,    50,   "Typical India household: 10–30 kg/month"),
    "water_litres":              (0,  6000,   "Typical India household: 500–3000 litres/month"),
    "domestic_flight_pkm":       (0, 20000,   "Domestic flight pkm: 0–5000/month typical"),
    "international_flight_pkm":  (0, 50000,   "International flight pkm: 0–10000/month typical"),
}

SME_PLAUSIBILITY = {
    "electricity_kwh":   (0, 500000, "Check if annual vs monthly"),
    "diesel_litres":     (0,  50000, "Check if annual vs monthly"),
}


class HouseholdRawInput(BaseModel):
    household_size: int = Field(ge=1, le=50)
    electricity_kwh: Optional[float] = Field(default=None, ge=0, le=10000)
    lpg_kg: Optional[float] = Field(default=None, ge=0, le=500)
    png_m3: Optional[float] = Field(default=None, ge=0, le=1000)
    petrol_car_km: Optional[float] = Field(default=None, ge=0, le=50000)
    diesel_car_km: Optional[float] = Field(default=None, ge=0, le=50000)
    two_wheeler_km: Optional[float] = Field(default=None, ge=0, le=10000)
    bus_km: Optional[float] = Field(default=None, ge=0, le=10000)
    metro_km: Optional[float] = Field(default=None, ge=0, le=10000)
    domestic_flight_pkm: Optional[float] = Field(default=None, ge=0, le=100000)
    international_flight_pkm: Optional[float] = Field(default=None, ge=0, le=200000)
    waste_kg: Optional[float] = Field(default=None, ge=0, le=10000)
    water_litres: Optional[float] = Field(default=None, ge=0, le=200000)
    country: str = "india"
    reporting_period: str = "monthly"


class HouseholdInputValidator:
    RECOMMENDED_FIELDS = ["electricity_kwh", "lpg_kg", "petrol_car_km"]

    def validate(self, raw: Dict[str, Any]) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []
        plausibility_flags: List[str] = []

        try:
            parsed = HouseholdRawInput(**raw)
        except Exception as exc:
            return ValidationResult(is_valid=False, errors=[str(exc)])

        data_dict = parsed.model_dump()

        # Warn about missing recommended fields (None only — not zero)
        for field in self.RECOMMENDED_FIELDS:
            if data_dict.get(field) is None:
                warnings.append(f"'{field}' not provided — excluded from totals")

        # Zero is valid activity — not missing
        # Only None means not-provided
        activity_fields = [
            k for k, v in data_dict.items()
            if k not in ("household_size", "country", "reporting_period")
            and v is not None  # zero IS a value
        ]
        if not activity_fields:
            errors.append("At least one activity field must be provided")
            return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

        # Plausibility checks
        for field, (lo, hi, hint) in HOUSEHOLD_PLAUSIBILITY.items():
            val = data_dict.get(field)
            if val is not None and val > hi:
                plausibility_flags.append(
                    f"'{field}'={val} is unusually high. {hint}. "
                    f"Please confirm this is total household consumption for the period."
                )

        return ValidationResult(
            is_valid=True,
            errors=errors,
            warnings=warnings,
            plausibility_flags=plausibility_flags,
            standardized_data=data_dict,
        )


class SMERawInput(BaseModel):
    organisation_name: Optional[str] = None
    num_employees: Optional[int] = Field(default=None, ge=1, le=100000)
    electricity_kwh: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    natural_gas_m3: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    diesel_litres: Optional[float] = Field(default=None, ge=0, le=500_000)
    coal_kg: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    petrol_car_km: Optional[float] = Field(default=None, ge=0, le=5_000_000)
    diesel_car_km: Optional[float] = Field(default=None, ge=0, le=5_000_000)
    domestic_flight_pkm: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    international_flight_pkm: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    waste_kg: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    water_litres: Optional[float] = Field(default=None, ge=0, le=100_000_000)
    country: str = "india"
    reporting_period: str = "monthly"


class SMEInputValidator:
    RECOMMENDED_FIELDS = ["electricity_kwh", "diesel_litres", "petrol_car_km"]

    def validate(self, raw: Dict[str, Any]) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []
        plausibility_flags: List[str] = []

        try:
            parsed = SMERawInput(**raw)
        except Exception as exc:
            return ValidationResult(is_valid=False, errors=[str(exc)])

        data_dict = parsed.model_dump()

        for field in self.RECOMMENDED_FIELDS:
            if data_dict.get(field) is None:
                warnings.append(f"'{field}' not provided — excluded from totals")

        activity_fields = [
            k for k, v in data_dict.items()
            if k not in ("organisation_name", "num_employees", "country", "reporting_period")
            and v is not None
        ]
        if not activity_fields:
            errors.append("At least one activity field must be provided")
            return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

        for field, (lo, hi, hint) in SME_PLAUSIBILITY.items():
            val = data_dict.get(field)
            if val is not None and val > hi:
                plausibility_flags.append(f"'{field}'={val} is unusually high. {hint}.")

        return ValidationResult(
            is_valid=True,
            errors=errors,
            warnings=warnings,
            plausibility_flags=plausibility_flags,
            standardized_data=data_dict,
        )
