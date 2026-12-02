# CarbonWise AI — Scientific Methodology

**Scope:** How CarbonWise AI computes, classifies, and reports carbon
footprints.
**Implementation:** `app/calculations/emission_calculator.py`,
`app/calculations/uncertainty.py`, `app/emission_factors/`,
`app/agents/report_agent.py`.

---

## 1. GHG Protocol Framework

CarbonWise AI follows the **GHG Protocol Corporate and Scope 2 Guidance**, the
dominant international standard for greenhouse-gas accounting. The assessment
boundary is **Scope 1** (direct emissions from owned/controlled sources) and
**Scope 2** (indirect emissions from purchased electricity), with selected
Scope 3 categories (business travel, waste, water).

Category-to-scope mapping for the SME pathway:

| Scope | CarbonWise categories | Examples |
|-------|-----------------------|----------|
| Scope 1 (direct) | `fuel` (diesel, natural gas, coal) | Diesel generator combustion |
| Scope 2 (indirect energy) | `electricity` | Purchased grid electricity |
| Scope 3 (other indirect) | `transport`, `flight`, `waste`, `water` | Business travel, landfill, supply |

For households the same categories apply but the Scope 1/2/3 distinction is
less formal — the household pathway reports by activity category rather than
by scope.

---

## 2. Emission Calculation Formula

Every emission estimate is a single deterministic multiplication:

```
emissions_kg_co2e = activity_value × emission_factor.value
```

- `activity_value` is a user-supplied quantity in the factor's activity unit
  (kWh, km, pkm, kg, m³, litres).
- `emission_factor.value` is the published factor for that activity, country,
  and year.
- The LLM never participates in this multiplication. The calculator is a pure
  function of `(validated_data, country, reporting_period)`.

Each result carries the full provenance string:

```
305 kWh x 0.716 kg_co2e_per_kwh = 218.38 kg CO2e | Central Electricity Authority (CEA) India (2022)
```

so every number in the report is independently reproducible from the activity
and the cited factor.

---

## 3. Unit Conventions

| Unit | Activity type | Notes |
|------|---------------|-------|
| kWh | Grid electricity | Net consumption billed by the utility |
| km | Petrol car, diesel car, two-wheeler | Vehicle-km (the distance the vehicle travels) |
| pkm | Bus, metro, flights | Passenger-km (distance × passengers carried) |
| kg | LPG, coal, waste | Mass of fuel or waste |
| m³ | PNG, natural gas | Volume at standard conditions (15 °C, 1 atm) |
| litres | Diesel, water | Liquid volume |

The DataCollectionAgent standardises units before calculation (for example,
converting `two_wheeler_miles` → `two_wheeler_km`). Factors whose `unit`
suffix differs from the input unit are never silently mixed: the calculator
matches `activity_type` to a factor and uses the factor's declared unit.

---

## 4. Vehicle-km vs Passenger-km

This distinction is critical and is enforced by the factor units:

- **vehicle-km** (`kg_co2e_per_km`): the distance a *vehicle* travels. Used for
  private cars and two-wheelers (`transport_petrol_car_india`,
  `transport_diesel_car_india`, `transport_2wheeler_india`). The user enters
  how far the vehicle was driven; the per-vehicle factor applies directly.
- **passenger-km** (`kg_co2e_per_pkm`): distance × passengers carried. Used for
  shared/public transport (`transport_bus_india`, `transport_metro_india`) and
  flights. The factor already accounts for average occupancy, so the user
  enters the distance travelled as a passenger.

Mixing the two is a common error: applying a per-vehicle factor to a
passenger-km input, or vice versa, changes the result by the occupancy ratio
(the bus factor assumes ~40 passengers). CarbonWise prevents this by binding
the unit to the factor. The hotspot logic and the StrategyAgent prompt both
sort activities by their absolute kg CO2e, so the dominant source within a
category is addressed first regardless of unit.

---

## 5. CO2 vs CO2e

**All CarbonWise emission factors are expressed as CO2e** (carbon-dioxide
equivalent), converting CO2, CH4, and N2O to a single mass using 100-year Global
Warming Potentials (IPCC AR4 GWPs for the IPCC 2006 factors). The one
exception is the India grid electricity factor (`elec_india_grid`), which is
CO2-only because CEA publishes the grid average as CO2.

Because factors are already CO2e, the calculator does not perform a separate
GWP step. The user never has to choose between CO2 and CO2e — every reported
number is CO2e unless explicitly labelled otherwise.

---

## 6. Aviation CO2-only Limitation

The two flight factors (`flight_domestic_india` 0.255 kg/pkm,
`flight_international` 0.195 kg/pkm) are **CO2-only**. They exclude the non-CO2
warming effects of aviation — contrail-induced cirrus cloud and
NOx-mediated ozone/methane changes — which are specific to altitude and not
captured by combustion CO2 factors.

Per Lee et al. (2021), aviation's total radiative forcing is approximately
**1.9×** its CO2-only forcing (range ~1.7–2.0). CarbonWise reports the CO2-only
number and surfaces the caveat in three places: the factor `methodology`
metadata, the calculation-report methodology note, and the final-report
limitations list. A user wanting the full-impact estimate can multiply the
flight contribution by ~1.9; the system does not do this silently because the
multiplier is an assumption the reader should see.

---

## 7. Country-Aware Electricity Lookup

Electricity is the one category whose factor depends on the country. The
calculator calls `get_electricity_factor(country)` and uses the returned factor
for every electricity activity in the run, overriding the default
`grid_electricity_india` activity type.

| Country | Factor selected | Value | Source |
|---------|-----------------|------:|--------|
| india | `elec_india_grid` | 0.716 kg/kWh | CEA India FY2021-22 |
| uk | `elec_uk_grid` | 0.233 kg/kWh | DEFRA 2023 |
| us | `elec_us_grid` | 0.386 kg/kWh | EPA eGRID 2022 |
| other / unknown | none | — | `FACTOR_UNAVAILABLE` reported |

This is the mechanism behind the s9 fix: a US household with 900 kWh now uses
0.386 (→ 347.4 kg CO2e) instead of the India 0.716 factor (→ 644.4 kg CO2e, an
85% overstatement). An unknown country yields no factor; the calculator labels
the electricity line `FACTOR_UNAVAILABLE` and the report derives
`PARTIAL_SUCCESS` rather than failing (the s6 fix).

---

## 8. Partial Results Handling

A partial result is not a failure. The calculator distinguishes three reasons
an activity is not counted:

| Reason label | Meaning | Example |
|--------------|---------|---------|
| `FACTOR_UNAVAILABLE` | No matching factor for the activity+country | Unknown country electricity |
| `NOT_PROVIDED` | The user left the field blank (None) | LPG field skipped |
| `INVALID_VALUE` | The value could not be parsed or was negative | `"abc"` or `-5` |

Each missing activity is appended to `missing_categories` with its reason, for
example:

```
electricity/grid_electricity_india:FACTOR_UNAVAILABLE (country=unknown_country)
cooking_fuel/lpg_kg:NOT_PROVIDED
```

`has_partial_results` is `True` when any `FACTOR_UNAVAILABLE` appears. The
ReportAgent maps this to `PARTIAL_SUCCESS` (not `FAILED`), so a user who
provided valid activities still gets a usable report and a clear statement of
what could not be calculated. Missing activities are never silently set to
zero — zero is a valid activity value (you genuinely used 0 LPG) and is
distinct from "I don't know".

---

## 9. Verified vs Indicative Totals

To avoid lending false precision to an unverified factor, the report carries
three totals:

- **`total_kg_co2e`** — every calculated activity, including indicative ones.
- **`verified_total_kg_co2e`** — total minus the indicative contributions; the
  defensible number.
- **`indicative_kg_co2e`** — the excluded indicative sum.

A factor is indicative when its `factor_id` is in `UNVERIFIED_FACTOR_IDS`.
Currently that set contains only `water_supply_india` (the one UNVERIFIED
factor). The household example makes the distinction concrete:

```
total               = 853.9278   (includes 0.0688 water)
indicative          = 0.0688
verified_total      = 853.859
```

Hotspots are computed from non-indicative results only, so an indicative
factor cannot become a misleading top hotspot. Both totals appear in the PDF
and JSON so the reader knows which number is defensible.

---

## 10. Missing Data Classification

The DataCollectionAgent and the calculator cooperate to classify every field:

| Classification | Set when | Consequence |
|---------------|----------|-------------|
| `NOT_PROVIDED` | Field value is `None` (skipped) | Excluded from totals; listed in `missing_categories` |
| `FACTOR_UNAVAILABLE` | Valid activity but no factor for the country | Excluded from totals; sets `has_partial_results`; status → `PARTIAL_SUCCESS` |
| `INVALID_VALUE` | Value unparseable or negative | Excluded; listed in `missing_categories` with the invalid marker |
| `ZERO_ACTIVITY` | Value is exactly `0` | Counted (emissions = 0); treated as a real "I did not use this" answer, not missing |

The DataCollectionAgent also emits plausibility warnings (for example,
implausibly high electricity) into the execution log without rejecting the
input, so the user is warned but the data is not silently discarded.

---

## 11. Uncertainty Ranges

Each result carries an uncertainty band from `app/calculations/uncertainty.py`,
derived from IPCC AR6 / GHG Protocol guidance. The band is applied as a
symmetric percentage around the point estimate:

| Category | Lower bound | Upper bound | Notes |
|----------|------------:|------------:|-------|
| electricity | ±5% | +10% | Grid-average factors are well constrained |
| transport | ±10% | +20% | Fleet-average, occupancy-sensitive for bus |
| cooking_fuel | ±5% | +10% | IPCC default composition |
| flight | ±15% | +25% | CO2-only; rises to ±20–30% if non-CO2 included |
| waste | ±20% | +50% | Landfill composition and gas-capture vary widely |
| water | ±10% | +20% | Indicative only; utility-specific variation is large |
| fuel | ±5% | +10% | IPCC stationary combustion defaults |
| default | ±10% | +20% | Fallback |

For an estimate of 384.0 kg CO2e (petrol car, transport), the calculator
reports `lower_bound_kg = 345.6` and `upper_bound_kg = 460.8`, plus an
`uncertainty_note` citing the source guidance. The flight uncertainty in the
table is the CO2-only band; the non-CO2 multiplier (Section 6) is an
additional, separate caveat rather than part of this percentage band.

---

## 12. Reporting Period Normalisation

All inputs are captured against a `reporting_period` of `monthly` or
`annual`. The period is stored on the calculation report and threaded through
the StrategyAgent prompt and the PDF/JSON output, so every kg CO2e figure,
every hotspot, and every recommendation is labelled with its period.

The system does not silently rescale between periods. A monthly input produces
a monthly footprint; an annual input produces an annual footprint. Where a
user needs the other period, they re-run with the appropriate `reporting_period`
rather than the system guessing a 12× conversion (which would be wrong for
seasonal loads such as heating or cooling). The period label travels with the
per-person figure (`per_person_kg_co2e`) so "213.48 kg CO2e/month per person"
is unambiguous.

---

## 13. Reporting Honesty

The methodology is designed so that the system cannot overstate its own
certainty:

- The LLM does not touch the numbers (Section 2).
- Missing data is classified, never zero-filled (Sections 8, 10).
- Unverified factors are separated from verified totals (Section 9).
- Uncertainty is attached to every estimate (Section 11).
- The flight non-CO2 caveat is surfaced, not hidden (Section 6).
- The overall status is *derived* from agent outcomes (`SUCCESS`,
  `PARTIAL_SUCCESS`, `FAILED`), not assumed.

This is why a run with an unknown country returns `PARTIAL_SUCCESS` with a
`FACTOR_UNAVAILABLE` label instead of a green "success" or a hard failure —
both of which would misrepresent what actually happened.
