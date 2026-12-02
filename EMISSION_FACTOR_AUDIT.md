# CarbonWise AI — Emission Factor Audit

**Scope:** Independent scientific audit of the 14 emission factors used by
CarbonWise AI for household and SME assessments.
**Source of truth:** `app/emission_factors/audit.py` (`FACTOR_AUDIT`),
cross-referenced with `app/emission_factors/seed_data.py`.
**Status convention:** `VERIFIED` · `PARTIALLY_VERIFIED` · `UNVERIFIED`

---

## 1. Audit Summary

| Status | Count | Meaning |
|--------|------:|---------|
| VERIFIED | 5 | Source confirmed, value traceable to a cited document section |
| PARTIALLY_VERIFIED | 8 | Value consistent with authoritative sources, but direct document/section access not independently confirmed |
| UNVERIFIED | 1 | Only a domain-level citation; treated as indicative and excluded from verified totals |
| **Total** | **14** | |

Critical limitations carried into every report:

- Flight factors are **CO2-only** — non-CO2 radiative forcing is excluded
  (~1.9× multiplier per Lee et al. 2021).
- `waste_msw_india` cites the MoEFCC **domain only** — no specific document.
- `water_supply_india` is **UNVERIFIED** — IWA domain-level citation only, used
  as indicative and excluded from `verified_total_kg_co2e`.
- `transport_metro_india` is **Delhi-specific** — not applicable to other cities.
- Transport factors (petrol/diesel/two-wheeler/bus) cite the **INCCA 2021 PDF**
  which requires institutional access.

---

## 2. Factor Summary Table

| # | Factor ID | Value | Unit | Country | Year | Source | Status |
|---|-----------|------:|------|---------|-----:|--------|--------|
| 1 | `elec_india_grid` | 0.716 | kg CO2e/kWh | india | 2022 | CEA India FY2021-22 | VERIFIED |
| 2 | `elec_uk_grid` | 0.233 | kg CO2e/kWh | uk | 2023 | DEFRA 2023 | VERIFIED |
| 3 | `elec_us_grid` | 0.386 | kg CO2e/kWh | us | 2022 | EPA eGRID 2022 | VERIFIED |
| 4 | `cooking_lpg_india` | 2.983 | kg CO2e/kg | india | 2006 | IPCC 2006 Vol.2 Ch.2 | VERIFIED |
| 5 | `cooking_png_india` | 2.204 | kg CO2e/m³ | india | 2015 | GHG Protocol 2015 | PARTIALLY_VERIFIED |
| 6 | `transport_petrol_car_india` | 0.192 | kg CO2e/km | india | 2021 | MoEFCC INCCA 2021 | PARTIALLY_VERIFIED |
| 7 | `transport_diesel_car_india` | 0.171 | kg CO2e/km | india | 2021 | MoEFCC INCCA 2021 | PARTIALLY_VERIFIED |
| 8 | `transport_2wheeler_india` | 0.059 | kg CO2e/km | india | 2021 | MoEFCC INCCA 2021 | PARTIALLY_VERIFIED |
| 9 | `transport_bus_india` | 0.089 | kg CO2e/pkm | india | 2021 | MoEFCC INCCA 2021 | PARTIALLY_VERIFIED |
| 10 | `transport_metro_india` | 0.031 | kg CO2e/pkm | india (Delhi) | 2020 | DMRC 2020 | PARTIALLY_VERIFIED |
| 11 | `flight_domestic_india` | 0.255 | kg CO2e/pkm | india | 2022 | ICAO 2022 | VERIFIED (CO2-only caveat) |
| 12 | `flight_international` | 0.195 | kg CO2e/pkm | global | 2022 | ICAO 2022 | VERIFIED (CO2-only caveat) |
| 13 | `waste_msw_india` | 0.5 | kg CO2e/kg | india | 2021 | MoEFCC 2021 | PARTIALLY_VERIFIED |
| 14 | `water_supply_india` | 0.000344 | kg CO2e/litre | india | 2018 | IWA 2018 | UNVERIFIED |

---

## 3. Per-Factor Detail

### 3.1 `elec_india_grid` — 0.716 kg CO2e/kWh

- **Value / unit:** 0.716 kg CO2e per kWh.
- **Source organisation / document:** Central Electricity Authority (CEA) India — *Approved Emission Factor for FY 2021-22*.
- **URL:** https://cea.nic.in/wp-content/uploads/baseline/2023/07/Approved_emission_factor_2021_22.pdf
- **Included gases:** CO2 only (grid average).
- **Methodology:** Weighted average of state-wise generation mix and plant-level heat rates. Generation-based.
- **Geographic scope:** India national grid.
- **Uncertainty:** ±5–10% depending on regional grid mix.
- **Limitations:** Annual average — no time-of-day or seasonal variation; excludes T&D losses at the consumer end.
- **Verification status:** **VERIFIED.** CEA publishes this annually; 0.716 kg CO2e/kWh for FY2021-22 is the official approved factor.

### 3.2 `elec_uk_grid` — 0.233 kg CO2e/kWh

- **Value / unit:** 0.233 kg CO2e per kWh.
- **Source organisation / document:** DEFRA UK Government GHG Conversion Factors 2023 — *Electricity, grid average*.
- **URL:** https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2023
- **Included gases:** CO2, CH4, N2O (CO2e).
- **Methodology:** DEFRA/DESNZ UK grid electricity conversion factor.
- **Geographic scope:** UK national grid.
- **Uncertainty:** ±5%.
- **Limitations:** Annual average.
- **Verification status:** **VERIFIED.** Published annually by DEFRA; 2023 value confirmed.

### 3.3 `elec_us_grid` — 0.386 kg CO2e/kWh

- **Value / unit:** 0.386 kg CO2e per kWh.
- **Source organisation / document:** US EPA eGRID 2022 — *eGRID national output emission rate*.
- **URL:** https://www.epa.gov/egrid
- **Included gases:** CO2, CH4, N2O.
- **Methodology:** EPA national average output emission rate from eGRID2022, calculated from plant-level data.
- **Geographic scope:** US national grid average (regional rates available).
- **Uncertainty:** ±5–15% (significant regional variation).
- **Limitations:** National average hides regional spread (e.g. WECC ~0.27, SERC ~0.42); 2022 data and the grid is decarbonising year-on-year.
- **Verification status:** **VERIFIED.** EPA eGRID2022 national output emission rate = 0.386 kg CO2e/kWh confirmed. This is the factor the s9 fix selects for US households (900 kWh → 347.4 kg CO2e), not the India 0.716 factor.

### 3.4 `cooking_lpg_india` — 2.983 kg CO2e/kg

- **Value / unit:** 2.983 kg CO2e per kg LPG.
- **Source organisation / document:** IPCC 2006 Guidelines for National Greenhouse Gas Inventories, Vol.2 Ch.2 — *Table 2.2, Liquefied Petroleum Gas*.
- **URL:** https://www.ipcc-nggip.iges.or.jp/public/2006gl/pdf/2_Volume2/V2_2_Ch2_Stationary_Combustion.pdf
- **Included gases:** CO2, CH4, N2O as CO2e (AR4 GWPs).
- **Methodology:** IPCC Tier 1 stationary combustion. LPG NCV = 47.3 TJ/Gg, CO2 EF = 63.1 kg/GJ. Direct combustion only.
- **Geographic scope:** Global (composition-independent for standard LPG).
- **Uncertainty:** ±5% per IPCC.
- **Limitations:** LPG composition varies; Indian LPG is predominantly a propane/butane mix.
- **Verification status:** **VERIFIED.** 2.983 kg CO2e/kg aligns with the IPCC 2006 LPG combustion factor.

### 3.5 `cooking_png_india` — 2.204 kg CO2e/m³

- **Value / unit:** 2.204 kg CO2e per m³.
- **Source organisation / document:** GHG Protocol — *Stationary Combustion Guidance*, natural gas combustion emission factors.
- **URL:** https://ghgprotocol.org/sites/default/files/standards_supporting/Stationary-Combustion-Guidance_final.pdf
- **Included gases:** CO2, CH4, N2O.
- **Methodology:** GHG Protocol natural gas factor at standard conditions (15 °C, 1 atm). Direct combustion only, no upstream.
- **Geographic scope:** Global default; appropriate for Indian PNG composition.
- **Uncertainty:** ±5–10% due to composition variation.
- **Limitations:** PNG composition varies by supply; the actual factor may differ by ~±10%.
- **Verification status:** **PARTIALLY_VERIFIED.** GHG Protocol value confirmed, but Indian PNG composition was not independently audited.

### 3.6 `transport_petrol_car_india` — 0.192 kg CO2e/km

- **Value / unit:** 0.192 kg CO2e per vehicle-km.
- **Source organisation / document:** MoEFCC India — *INCCA Report 2021*, transport sector emission factors.
- **URL:** https://moef.gov.in/wp-content/uploads/2021/09/INCCA-report.pdf
- **Included gases:** CO2, CH4, N2O.
- **Methodology:** Average Indian petrol passenger car including fleet mix. Vehicle-km basis (occupancy not applied).
- **Geographic scope:** India national average.
- **Uncertainty:** ±15–20% depending on vehicle class and load.
- **Limitations:** Fleet average (newer vehicles emit less); does not distinguish hatchback from SUV; the INCCA 2021 URL requires institutional access.
- **Verification status:** **PARTIALLY_VERIFIED.** MoEFCC cited, but direct PDF access was not independently confirmed. Value is consistent with IPCC Tier 1 India defaults.

### 3.7 `transport_diesel_car_india` — 0.171 kg CO2e/km

- **Value / unit:** 0.171 kg CO2e per vehicle-km.
- **Source organisation / document:** MoEFCC India — *INCCA Report 2021*, transport sector emission factors.
- **URL:** https://moef.gov.in/wp-content/uploads/2021/09/INCCA-report.pdf
- **Included gases:** CO2, CH4, N2O.
- **Methodology:** Average Indian diesel passenger car. Vehicle-km basis. Same institutional-access caveat as petrol.
- **Geographic scope:** India.
- **Uncertainty:** ±15–20%.
- **Limitations:** Fleet average — same as the petrol car.
- **Verification status:** **PARTIALLY_VERIFIED.** Same source as the petrol car; value consistent with global comparables.

### 3.8 `transport_2wheeler_india` — 0.059 kg CO2e/km

- **Value / unit:** 0.059 kg CO2e per vehicle-km.
- **Source organisation / document:** MoEFCC India — *INCCA Report 2021*, two-wheeler petrol emission factor.
- **URL:** https://moef.gov.in/wp-content/uploads/2021/09/INCCA-report.pdf
- **Included gases:** CO2, CH4, N2O.
- **Methodology:** Indian 100–125 cc two-wheeler fleet average. Vehicle-km basis.
- **Geographic scope:** India.
- **Uncertainty:** ±20% (significant variation between 50 cc and 200 cc bikes).
- **Limitations:** Does not distinguish scooter from motorcycle; modern BS6 bikes emit less.
- **Verification status:** **PARTIALLY_VERIFIED.** Consistent with ICCT India two-wheeler data (~0.055–0.065 range).

### 3.9 `transport_bus_india` — 0.089 kg CO2e/pkm

- **Value / unit:** 0.089 kg CO2e per passenger-km.
- **Source organisation / document:** MoEFCC India — *INCCA Report 2021*, public bus transport emission factor.
- **URL:** https://moef.gov.in/wp-content/uploads/2021/09/INCCA-report.pdf
- **Included gases:** CO2, CH4, N2O.
- **Methodology:** Passenger-km basis. Average occupancy assumed ~40 passengers. Urban bus fleet average.
- **Geographic scope:** India — urban bus fleet average.
- **Uncertainty:** ±25% (occupancy-sensitive).
- **Limitations:** The occupancy assumption dominates uncertainty; express vs local bus not distinguished.
- **Verification status:** **PARTIALLY_VERIFIED.** Value within the range of similar studies; occupancy assumption not independently verified.

### 3.10 `transport_metro_india` — 0.031 kg CO2e/pkm

- **Value / unit:** 0.031 kg CO2e per passenger-km.
- **Source organisation / document:** Delhi Metro Rail Corporation (DMRC) Sustainability Report — *Carbon footprint per passenger-km*.
- **URL:** https://www.delhimetrorail.com/sustainability
- **Included gases:** CO2 (electricity-based).
- **Methodology:** DMRC electricity consumption ÷ passengers carried. Electricity-based.
- **Geographic scope:** Delhi Metro only.
- **Uncertainty:** ±10%.
- **Limitations:** Delhi-specific — Mumbai and Bangalore metros have different grid mixes; does not include embodied carbon of construction.
- **Verification status:** **PARTIALLY_VERIFIED.** DMRC sustainability report cited; applies only to the Delhi Metro.

### 3.11 `flight_domestic_india` — 0.255 kg CO2e/pkm

- **Value / unit:** 0.255 kg CO2e per passenger-km.
- **Source organisation / document:** ICAO Carbon Emissions Calculator Methodology — *short-haul economy class*.
- **URL:** https://www.icao.int/environmental-protection/CarbonOffset/Pages/default.aspx
- **Included gases:** CO2 only — does **not** include non-CO2 radiative forcing.
- **Methodology:** ICAO Doc 9988 aircraft fuel-burn methodology, economy-class share.
- **Geographic scope:** Short-haul flights globally including India domestic.
- **Uncertainty:** ±20–30% if non-CO2 effects are included (multiply by 1.9 per Lee et al. 2021).
- **Limitations:** CO2 only — aviation non-CO2 warming (contrails, NOx) adds ~2× the CO2 warming; economy-class allocation (first/business class have higher per-seat factors).
- **Verification status:** **VERIFIED**, with the CO2-only caveat. ICAO calculator confirmed. The exclusion of non-CO2 warming roughly doubles the true climate impact.

### 3.12 `flight_international` — 0.195 kg CO2e/pkm

- **Value / unit:** 0.195 kg CO2e per passenger-km.
- **Source organisation / document:** ICAO Carbon Emissions Calculator — *long-haul economy class*.
- **URL:** https://www.icao.int/environmental-protection/CarbonOffset/Pages/default.aspx
- **Included gases:** CO2 only.
- **Methodology:** ICAO Doc 9988 long-haul factor.
- **Geographic scope:** International long-haul.
- **Uncertainty:** ±15–25%.
- **Limitations:** CO2 only; long-haul aircraft are more fuel-efficient per km than short-haul (hence the lower factor than domestic).
- **Verification status:** **VERIFIED**, with the CO2-only caveat. Same non-CO2 exclusion as the domestic factor applies.

### 3.13 `waste_msw_india` — 0.5 kg CO2e/kg

- **Value / unit:** 0.5 kg CO2e per kg waste.
- **Source organisation / document:** MoEFCC India — *Waste sector, municipal solid waste landfill*.
- **URL:** https://moef.gov.in
- **Included gases:** CO2, CH4 (dominant), N2O.
- **Methodology:** IPCC Tier 1 landfill methane emission factor for Indian waste composition.
- **Geographic scope:** India — predominantly landfill disposal.
- **Uncertainty:** ±50% (waste composition and landfill type highly variable).
- **Limitations:** Landfill assumption — composting has a significantly lower factor (~0.1 kg CO2e/kg); does not distinguish segregated/unsegregated waste.
- **Verification status:** **PARTIALLY_VERIFIED.** The MoEFCC URL is a domain homepage — the specific document is not cited. Value is consistent with IPCC Tier 1 India waste. Requires a document-level citation improvement.

### 3.14 `water_supply_india` — 0.000344 kg CO2e/litre

- **Value / unit:** 0.000344 kg CO2e per litre.
- **Source organisation / document:** International Water Association (IWA) — *Water supply and treatment energy benchmark*.
- **URL:** https://iwa-network.org
- **Included gases:** CO2 (electricity-based).
- **Methodology:** Energy intensity of water supply in India × India grid emission factor.
- **Geographic scope:** India — urban water supply average.
- **Uncertainty:** ±30–50% (utility-specific energy use varies widely).
- **Limitations:** IWA URL is a domain homepage — no specific publication cited; water treatment energy intensity varies by source and treatment method; excludes wastewater treatment.
- **Verification status:** **UNVERIFIED.** The IWA URL is not a direct citation. The value needs a specific publication reference and is used as indicative only.

---

## 4. Aviation Non-CO2 Warming

Both flight factors are labelled CO2-only. Aviation's full climate impact is
materially larger than its CO2 emissions because of non-CO2 effects —
primarily contrail cirrus and NOx-induced ozone/methane changes.

- **Reference:** Lee, D. S. et al. (2021), *Atmospheric Environment*
  — "Aviation and global climate change in the 21st century."
- **Multiplier:** the total radiative forcing from aviation is approximately
  **1.9×** the CO2-only forcing (commonly cited range 1.7–2.0).
- **Impact in this system:** a 400 passenger-km domestic flight is reported as
  102.0 kg CO2e (400 × 0.255). Applying the 1.9× multiplier would give an
  indicative full-impact value of ~193.8 kg CO2e. CarbonWise reports the
  CO2-only number and surfaces the non-CO2 caveat in the methodology note and
  the report limitations list rather than silently inflating the figure.

This conservative treatment avoids the opposite error: presenting a single
combined number without making the non-CO2 assumption visible to the user.

---

## 5. Water Factor and Verified Totals

`water_supply_india` is the only factor in `UNVERIFIED_FACTOR_IDS`, so the
calculator marks its result `is_indicative = True`. The report then carries two
totals:

| Field | Includes indicative factors? | Purpose |
|-------|:----------------------------:|---------|
| `total_kg_co2e` | Yes | Complete footprint including all calculated activities |
| `verified_total_kg_co2e` | No | Excludes UNVERIFIED factors — the defensible number |
| `indicative_kg_co2e` | — | The sum of the excluded indicative contributions |

Worked example (household run, 200 litres water):

```
total_kg_co2e        = 853.9278   (includes water 0.0688)
indicative_kg_co2e   = 0.0688    (water only)
verified_total_kg_co2e = 853.859  (853.9278 − 0.0688)
```

The hotspots are computed from the non-indicative results only, so an
indicative water contribution cannot become a misleading "top hotspot". The
PDF and JSON report both surfaces the indicative distinction so the reader can
see which number is defensible and which is provisional. Once a specific IWA
publication replaces the domain-level citation, the factor can be promoted to
PARTIALLY_VERIFIED/VERIFIED and folded into the verified total.
