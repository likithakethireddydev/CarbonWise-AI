# CarbonWise AI — Final Demo Guide

A practical guide to running CarbonWise AI end to end. All commands target
PowerShell on Windows.

---

## 1. Prerequisites

- **Python 3.14** installed.
- **Virtual environment** at `c:\Users\Likitha Reddy\Desktop\Lab2\venv`.
- **Project root** at `c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai`.

If the virtual environment does not yet exist, create it once:

```powershell
python -m venv "c:\Users\Likitha Reddy\Desktop\Lab2\venv"
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -m pip install -r "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai\requirements.txt"
```

---

## 2. API Keys

Three keys drive the live path. Without them the system falls back to mock mode
honestly (calculation is still fully functional; research and LLM
recommendations degrade gracefully).

| Key | Required for | When missing |
|-----|--------------|--------------|
| `OPENROUTER_API_KEY` | LLM recommendations + methodology note | Mock mode; fallback recommendations produced |
| `TAVILY_API_KEY` | Per-hotspot web research | `research_status = UNAVAILABLE`; recs based on documented best practices |
| `LANGCHAIN_API_KEY` | LangSmith experiment push + tracing | Experiments run locally; LangSmith push skipped |

The `.env` file lives at:

```
c:\Users\Likitha Reddy\Desktop\Lab2\.env
```

The application loads it via `python-dotenv` (the project's `.env.example` shows
the expected variable names). Do not commit or expose the `.env` file.

---

## 3. Environment Setup (every shell session)

Set these before running any demo so the import path and Windows console
encoding are correct:

```powershell
Set-Location "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONIOENCODING = "utf-8"
```

`MOCK_MODE` controls the live path. Unset it (or set it to `false`) for the
real LLM; set it to `true` for offline/deterministic runs and tests.

---

## 4. Demo 1 — Interactive Household Assessment

Walks a user through entering their own household or SME data and runs the full
six-agent workflow against the live APIs.

```powershell
Set-Location "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONIOENCODING = "utf-8"
Remove-Item Env:MOCK_MODE -ErrorAction SilentlyContinue
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -W ignore run_demo.py
```

`run_demo.py` clears `MOCK_MODE` before loading config so the real LLM is used.
Choose `1` for a household or `2` for an SME, then answer the prompts (press
Enter to skip optional fields). The script prints the agent execution log, the
emission breakdown, research findings, recommendations, verification results,
and the final status. At the end it offers to run another assessment.

### Sample household inputs (synthetic)

Use these values to reproduce a known run:

| Field | Value |
|-------|-------|
| Country | `india` |
| Household size | `4` |
| Reporting period | `monthly` |
| Electricity | `300` kWh |
| LPG | `10` kg |
| Petrol car | `2000` km |
| Bus travel | `800` pkm |
| Domestic flights | `400` pkm |
| Waste | `20` kg |

Skip the other fields by pressing Enter. This produces a transport-dominant
footprint (petrol car is the largest contributor) with hotspots
`transport`, `electricity`, `flight`.

---

## 5. Demo 2 — Scientific Validation (All Agents, Real APIs)

Runs the full validation suite: the emission-factor audit, the s6 and s9 fix
checks, a live household run, an SME run, the six-agent status, and the two
LangSmith experiments.

```powershell
Set-Location "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONIOENCODING = "utf-8"
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -W ignore scientific_validation.py
```

This script toggles `MOCK_MODE` internally as needed (the s6/s9 checks run in
mock mode; the household and LangSmith-improved runs use the live LLM). It
prints each section with a header banner and ends with a remaining-limitations
summary. Expect this to take longer than the other demos because it makes live
LLM and Tavily calls.

---

## 6. Demo 3 — Run the Test Suite

Runs the 157-test regression suite in mock mode (offline and deterministic).

```powershell
Set-Location "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:MOCK_MODE = "true"
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -m pytest tests/ -W ignore
```

Expected outcome:

```
157 passed in 0.92s
```

The suite covers agents, calculations, workflows, routing, the API layer,
evaluation, the factor audit, and validation.

---

## 7. Demo 4 — Emission Factor Audit / Seed

Loads/refreshes the emission-factor database and prints the audit summary,
including each factor's verification status and the critical limitations.

```powershell
Set-Location "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:PYTHONIOENCODING = "utf-8"
& "c:\Users\Likitha Reddy\Desktop\Lab2\venv\Scripts\python.exe" -W ignore scripts/seed_emission_factors.py
```

This is the fastest way to inspect the 14 audited factors and confirm which are
`VERIFIED`, `PARTIALLY_VERIFIED`, or `UNVERIFIED` without running a workflow.

---

## 8. Expected Output Locations

| Artifact | Location | Notes |
|----------|----------|-------|
| PDF report | `carbonwise-ai\reports\{assessment_id}.pdf` | One PDF per assessment; named by assessment ID (e.g. `sci-hh-001.pdf`, `user-assessment-001.pdf`) |
| JSON report | In-memory | Returned in `WorkflowState.final_report`; accessible via the API or printed by `scientific_validation.py` |

For Demo 1, the interactive run writes `user-assessment-001.pdf` to the
`reports` directory. For Demo 2, the scientific validation writes
`sci-hh-001.pdf` and `sci-sme-001.pdf` among others. The reports directory is
created automatically if it does not exist.

---

## 9. Known Limitations

The system surfaces these in every report rather than hiding them.

1. **Water factor is UNVERIFIED.** `water_supply_india` (0.000344 kg CO2e/litre)
   cites the IWA domain only, not a specific publication. Its contribution is
   marked indicative and excluded from `verified_total_kg_co2e`; it remains in
   `total_kg_co2e`.
2. **Flight factors are CO2-only.** `flight_domestic_india` and
   `flight_international` exclude non-CO2 radiative forcing (contrails, NOx),
   which is roughly 1.9× the CO2 impact per Lee et al. 2021. The caveat is
   surfaced in the methodology note and the report limitations.
3. **Transport factors are partially verified.** The MoEFCC INCCA 2021 factors
   (petrol, diesel, two-wheeler, bus) are `PARTIALLY_VERIFIED`; the source PDF
   requires institutional access, so the exact document was not independently
   confirmed. Values are consistent with IPCC Tier 1 India defaults.
4. **Metro factor is Delhi-specific.** `transport_metro_india` (0.031 kg/pkm)
   derives from DMRC operational data and does not apply to Mumbai, Bangalore,
   or other Indian metro systems.
5. **Waste factor has high uncertainty.** `waste_msw_india` (0.5 kg/kg) is
   `PARTIALLY_VERIFIED` (MoEFCC domain URL only) with ±50% uncertainty and
   assumes landfill disposal; composting would be ~0.1 kg/kg.

---

## 10. Quick-Start Checklist

1. Confirm the venv exists at `c:\Users\Likitha Reddy\Desktop\Lab2\venv`.
2. Confirm the three API keys are in `c:\Users\Likitha Reddy\Desktop\Lab2\.env`.
3. Set `PYTHONPATH` and `PYTHONIOENCODING` for the session.
4. Run Demo 1 for an interactive live assessment, Demo 2 for the full
   scientific validation, Demo 3 for the test suite, or Demo 4 for the factor
   audit.
5. Read the PDF in `carbonwise-ai\reports\` and the printed JSON summary for
   the result; note the `verified_total_kg_co2e` vs `total_kg_co2e` distinction
   and the limitations list.
