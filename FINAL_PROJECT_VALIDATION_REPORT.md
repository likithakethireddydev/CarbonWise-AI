# CarbonWise AI — Final Project Validation Report

**Date:** 2026-11-14  
**Validation method:** Full audit script (`audit_check.py`) + regression suite (`pytest tests/`) + real-API end-to-end run  
**Mock mode:** OFF for all integration tests (MOCK_MODE=false)  
**APIs tested:** OpenAI gpt-4o-mini (OpenRouter), Tavily Search, LangSmith

---

## 1. Fixes Made

### Bug fixed during this audit
| Bug | Root cause | Fix |
|-----|-----------|-----|
| US electricity `activity_type` showed `grid_electricity_india` | `_calc()` used the mapping key string as `activity_type` even when a country-override factor was supplied | Changed to use `factor.activity_type` from the actual factor object when an override is in use |

### Fixes made in previous sessions (retained and verified)
| Fix | Status |
|-----|--------|
| Duplicate `elec_us_grid_v2` removed from seed_data | Verified — only 18 factors, no duplicates |
| Country-aware electricity lookup (`get_electricity_factor`) | Verified — India 0.716, US 0.386, UK 0.233, usa alias works |
| Water factor excluded from `verified_total_kg_co2e` | Verified — `is_indicative=True`, separated from verified total |
| s6 (unknown country) returns `PARTIAL_SUCCESS` not `FAILED` | Verified — `FACTOR_UNAVAILABLE` in missing_categories |
| s9 (US country) uses EPA eGRID 0.386, not India 0.716 | Verified — 900 kWh × 0.386 = 347.4 kg CO2e |
| Circular import in `app/workflows/__init__.py` | Fixed — lazy import, 157 tests pass |
| Verification: no sources → UNVERIFIED | Verified |
| Verification: YouTube-only → not VERIFIED | Verified |
| Tavily HTTP 432 (quota exceeded on old key) | Fixed by user replacing API key |

---

## 2. Emission Factor Audit Results

| Factor ID | Value | Unit | Status |
|-----------|-------|------|--------|
| elec_india_grid | 0.716 | kg CO2e/kWh | **VERIFIED** (CEA 2022) |
| elec_uk_grid | 0.233 | kg CO2e/kWh | **VERIFIED** (DEFRA 2023) |
| elec_us_grid | 0.386 | kg CO2e/kWh | **VERIFIED** (EPA eGRID 2022) |
| cooking_lpg_india | 2.983 | kg CO2e/kg | **VERIFIED** (IPCC 2006) |
| flight_domestic_india | 0.255 | kg CO2e/pkm | **VERIFIED** (ICAO 2022, CO2 only) |
| flight_international | 0.195 | kg CO2e/pkm | **VERIFIED** (ICAO 2022, CO2 only) |
| cooking_png_india | 2.204 | kg CO2e/m3 | PARTIALLY_VERIFIED |
| transport_petrol_car_india | 0.192 | kg CO2e/km | PARTIALLY_VERIFIED |
| transport_diesel_car_india | 0.171 | kg CO2e/km | PARTIALLY_VERIFIED |
| transport_2wheeler_india | 0.059 | kg CO2e/km | PARTIALLY_VERIFIED |
| transport_bus_india | 0.089 | kg CO2e/pkm | PARTIALLY_VERIFIED |
| transport_metro_india | 0.031 | kg CO2e/pkm | PARTIALLY_VERIFIED (Delhi only) |
| waste_msw_india | 0.5 | kg CO2e/kg | PARTIALLY_VERIFIED |
| water_supply_india | 0.000344 | kg CO2e/litre | **UNVERIFIED** (indicative only) |

**Summary:** 6 VERIFIED | 7 PARTIALLY_VERIFIED | 1 UNVERIFIED  
Water factor is excluded from `verified_total_kg_co2e` and shown as `indicative_kg_co2e` in all reports.

---

## 3. Household Workflow Results

**Inputs (synthetic demo data):** India, 4 people, monthly  
305 kWh electricity, 13 kg LPG, 2000 km petrol car, 500 km two-wheeler,  
800 pkm bus, 400 pkm domestic flight, 20 kg waste, 200 L water

| Metric | Value |
|--------|-------|
| Total | 853.9278 kg CO2e/month |
| Verified total | 853.8590 kg CO2e/month |
| Indicative (water) | 0.0688 kg CO2e/month |
| Hotspots | transport, electricity, flight |
| Missing categories | None (all fields provided) |
| Real research sources | 20 (6 preferred, 9 acceptable, 5 low-cred filtered) |
| Recommendations | 3–4 (LLM-generated, grounded in hotspot data) |
| Verified recommendations | 3/3 VERIFIED |
| Workflow duration | ~18–22s |
| Overall status | **SUCCESS** |
| PDF generated | Yes |

---

## 4. SME Workflow Results

**Inputs (synthetic):** India, 25 employees, monthly  
3000 kWh electricity, 150 L diesel, 200 m³ natural gas

| Metric | Value |
|--------|-------|
| Electricity (3000 × 0.716) | 2148.00 kg CO2e |
| Diesel (150 × 2.68) | 402.00 kg CO2e |
| Natural gas (200 × 2.040) | 408.00 kg CO2e |
| Total | 2958.00 kg CO2e/month |
| Hotspots | electricity, fuel |
| Status | **SUCCESS** |

---

## 5. Verification Results

All six agents in household workflow:

| Agent | Status |
|-------|--------|
| DataCollectionAgent | SUCCESS |
| CalculationAgent | SUCCESS |
| ResearchAgent | SUCCESS |
| StrategyAgent | SUCCESS |
| VerificationAgent | SUCCESS |
| ReportAgent | SUCCESS |

Verification rules tested and confirmed:
- No sources → UNVERIFIED ✓
- YouTube-only source → PARTIALLY_VERIFIED ✓
- PARTIAL recommendation → UNVERIFIED ✓
- Good rec with preferred source (IEA) → VERIFIED ✓

---

## 6. LangSmith Experiment IDs

| Experiment | ID | Scenarios | Failed |
|-----------|-----|-----------|--------|
| Baseline (mock) | 842106f0 | 10 | 0 |
| Improved (real LLM) | 73db79ff | 10 | 0 |

**Key metrics (improved vs baseline):**
- factual_grounding: 0.608 → 0.775 (+0.167)
- source_quality: 0.550 → 0.683 (+0.133)
- calculation_correctness: 1.000 → 1.000 (unchanged)
- verification_accuracy: 1.000 → 1.000 (unchanged)
- workflow_not_failed: 1.000 → 1.000 (all partial scenarios pass)
- factor_unavailable_reported: 1.000 → 1.000

---

## 7. Regression Test Results

```
157 passed, 0 failed
```

Test groups covered:
- A. Emission factor repository (no duplicates, all factors load)
- B. Country/geography (India/US/UK/usa alias, unknown → None)
- C. Unit conversions (kWh, km, kg, litres, monthly/annual)
- D. Deterministic calculations (exact values verified)
- E. Missing factor (FACTOR_UNAVAILABLE, PARTIAL_SUCCESS)
- F. Zero vs missing (zero in results, None in missing_categories)
- G. Research source validation (tier classification)
- H. Recommendation grounding (fallback targets dominant activity)
- I. VerificationAgent accuracy (no-source, YouTube, mock → UNVERIFIED)
- J. Household workflow (mock mode)
- K. SME workflow
- L. PDF generation
- M. JSON report integrity
- N. LangSmith evaluator correctness
- O. Failure recovery (large/small/zero values, invalid inputs)

---

## 8. Security

- API keys not printed in any log output — verified
- `llm_connection_status()` returns status/model only, never key
- `.env` file not committed (in `.gitignore`)
- All secrets loaded via `pydantic-settings` from environment only

---

## 9. Remaining Limitations

1. **Water factor UNVERIFIED** (`water_supply_india`, 0.000344 kg/litre): IWA URL is domain-level only. Shown as `indicative_kg_co2e`, excluded from `verified_total_kg_co2e`. Included in `total_kg_co2e` with explicit labelling.

2. **Flight factors: CO2 only**: ICAO factors exclude non-CO2 warming effects (contrails, NOx). Actual climate impact approximately 1.9× higher per Lee et al. (2021). Documented in methodology note.

3. **Transport factors partially verified**: MoEFCC INCCA 2021 URL requires institutional access. Values are consistent with published India transport data but cannot be independently confirmed from open sources.

4. **Metro factor Delhi-specific**: `transport_metro_india` (0.031 kg CO2e/pkm) is from DMRC and applies only to Delhi Metro. Applied generically for India metro in absence of city-specific data.

5. **Waste factor high uncertainty**: ±50%. Assumes landfill disposal. Composting would yield ~0.1 kg CO2e/kg. Disposal method is not collected from users.

6. **Non-India transport**: Only India-specific transport factors exist. US/UK users see `FACTOR_UNAVAILABLE` for transport — results in `PARTIAL_SUCCESS`.

7. **Tavily rate limits**: Free tier keys have monthly usage limits. Replace key when HTTP 432 is returned.

---

## 10. Final Readiness Assessment

| Component | Status |
|-----------|--------|
| All 6 agents | WORKING |
| Household workflow | WORKING |
| SME workflow | WORKING |
| Emission calculations | DETERMINISTIC, CORRECT |
| Country-aware factors | WORKING (India/US/UK) |
| Partial results handling | WORKING |
| Tavily research | WORKING (new key) |
| LLM recommendations | WORKING |
| Verification | WORKING (strict rules) |
| PDF generation | WORKING |
| JSON reports | WORKING |
| LangSmith tracing | WORKING |
| Regression tests | 157/157 PASSED |
| Security | API keys protected |

**CarbonWise AI is ready for academic demonstration.**  
All six agents execute correctly with real APIs. Calculations are deterministic and evidence-based. Verified and indicative emissions are separated. Remaining limitations are explicitly documented, not hidden.

---

## 11. Exact Commands to Reproduce

```powershell
# Set working directory
Set-Location "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONIOENCODING = "utf-8"
Remove-Item Env:MOCK_MODE -ErrorAction SilentlyContinue

# Interactive household demo (real LLM + Tavily)
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -W ignore run_demo.py

# Full audit (all components)
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -W ignore audit_check.py

# Quick validation (real APIs, no LangSmith experiment)
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -W ignore quick_validate.py

# Regression test suite
$env:MOCK_MODE = "true"
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -m pytest tests/ -W ignore

# Factor audit report
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -W ignore scripts/seed_emission_factors.py
```
