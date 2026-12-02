# CarbonWise AI — Agent Validation Report

**Scope:** Behavioural validation of the six LangGraph agents.
**Implementation:** `app/agents/*.py`, orchestrated by
`app/workflows/carbon_workflow.py`.
**State contract:** `app/workflows/state.py` (`WorkflowState`).

---

## 1. LangGraph Workflow Diagram

```
                         START
                           │
                           ▼
                  ┌─────────────────┐
                  │  collect_data   │  DataCollectionAgent (Agent 1)
                  └────────┬────────┘
                           │  route_after_collection
              ┌────────────┴────────────┐
              │                         │
        validated_data              validated_data is None
              │                    AND errors present
              ▼                         │
     ┌──────────────────┐                ▼
     │ calculate_emissions│  ←──── handle_error ──┐
     │  (Agent 2)        │                  (Agent 6
     └────────┬──────────┘                   fallback)
              ▼
     ┌──────────────────┐
     │ research_strategies│  ResearchAgent (Agent 3)
     │  (non-fatal)       │
     └────────┬──────────┘
              ▼
     ┌──────────────────┐
     │ generate_strategies│  StrategyAgent (Agent 4) ◀─────┐
     │  (Agent 4)        │                                │
     └────────┬──────────┘                                │
              ▼                                           │
     ┌──────────────────┐                                 │
     │ verify_recommend.│  VerificationAgent (Agent 5)    │
     │  (Agent 5)       │                                 │
     └────────┬─────────┘                                 │
              │  route_after_verification                 │
              │  (pass OR revision_count >= 2)             │
   ┌──────────┴───────────┐                               │
   │                      │                                │
   │ pass                 │ fail                           │
   ▼                      ▼                                │
┌──────────────┐   ┌──────────────┐                        │
│generate_report│   │handle_revision│───────────────────────┘
│ (Agent 6)     │   │  (increment   │   (max 2 revisions)
└──────┬───────┘   │  revision_count,
       │            │  clear recs)  │
       ▼            └───────────────┘
     END
```

Key routing rules (from `app/workflows/routing.py`):

- **`route_after_collection`** — a missing factor is *not* a hard failure; the
  workflow proceeds to `calculate_emissions` so a partial report with
  `FACTOR_UNAVAILABLE` labels can be produced. Only a complete data-collection
  failure (no `validated_data` at all) routes to `handle_error`.
- **`route_after_verification`** — verification passes when
  `verification_passed` is `True` or when `revision_count >= 2` (the loop is
  capped at two revisions). Otherwise the workflow returns to
  `generate_strategies` with the issues to fix.
- **Non-fatal research** — if `research_strategies` throws, the workflow sets
  `research_findings = []` and continues; the StrategyAgent then produces
  fallback recommendations and the report honestly marks research
  `UNAVAILABLE`.

---

## 2. Status Value Convention

Every agent writes one status into `WorkflowState.agent_statuses`. The values
used across the system:

| Status | Meaning |
|--------|---------|
| `SUCCESS` | Agent completed its job fully |
| `PARTIAL` | Agent produced a usable but degraded result (e.g. fallback recs) |
| `MOCK` | Agent ran in mock mode (LLM not called, deterministic fallback used) |
| `FAILED` | Agent could not complete its job |
| `SKIPPED` | Agent had nothing to do (e.g. no calculation report to research) |
| `UNAVAILABLE` | An external dependency could not be reached (e.g. Tavily down) |

The overall workflow `status` is derived (not assumed): `SUCCESS`,
`PARTIAL_SUCCESS`, or `FAILED`.

---

## 3. Agent 1 — DataCollectionAgent

**Role and responsibility.** Validate raw assessment input, standardise units,
and classify each field as provided, missing, zero, or invalid. It is the only
agent that touches raw user data before the calculator.

| Aspect | Detail |
|--------|--------|
| Input from `WorkflowState` | `raw_input`, `assessment_type` |
| Output to `WorkflowState` | `validated_data`, `validation_errors`, `missing_fields`, `agent_statuses[data_collection_agent]` |
| Tools used | `HouseholdInputValidator`, `SMEInputValidator` (Pydantic), `convert` (unit conversion) |
| LLM usage | No |
| Failure handling | Invalid input → status `FAILED`, errors populated; unknown `assessment_type` → `FAILED`; exceptions → `FAILED` |
| Status values | `SUCCESS` / `FAILED` |

**Key decisions.**

- A value of `0` is a *valid activity* ("I used 0 LPG"), distinct from `None`
  ("I did not provide LPG"). Only `None` optional fields are appended to
  `missing_fields`.
- Plausibility flags (e.g. implausibly high electricity) are written to the
  execution log as warnings, not used to reject input.
- Unit conversions are applied before the calculator sees the data (e.g.
  `two_wheeler_miles` → `two_wheeler_km`).

---

## 4. Agent 2 — CalculationAgent

**Role and responsibility.** Run the deterministic emission calculator. It is a
pure function of validated data, country, and reporting period. The LLM never
touches the numbers.

| Aspect | Detail |
|--------|--------|
| Input from `WorkflowState` | `validated_data`, `assessment_type`, `assessment_id` |
| Output to `WorkflowState` | `calculation_report` (dict), `agent_statuses[calculation_agent]` |
| Tools used | `calculate_household`, `calculate_sme`, `get_electricity_factor` (country-aware lookup), `get_uncertainty` |
| LLM usage | Yes, but **non-critical only** — generates a 2-sentence methodology narration; if it fails, the deterministic `methodology_note` is used instead |
| Failure handling | No `validated_data` → `FAILED`; unknown type → `FAILED`; exceptions → `FAILED` |
| Status values | `SUCCESS` / `PARTIAL` / `FAILED` |

**Key decisions.**

- **Country-aware electricity lookup.** Electricity uses the factor for the
  supplied country (India 0.716, UK 0.233, US 0.386); an unknown country yields
  no factor.
- **`FACTOR_UNAVAILABLE` labelling.** A valid activity with no matching factor
  is recorded as `FACTOR_UNAVAILABLE` in `missing_categories`, not zero-filled.
- **Partial status.** `has_partial_results` is set when any
  `FACTOR_UNAVAILABLE` appears; the agent status becomes `PARTIAL` and the
  report derives `PARTIAL_SUCCESS` — not `FAILED`.
- The LLM methodology note is generated only in live mode and only narrates
  existing results; it cannot change the totals.

---

## 5. Agent 3 — ResearchAgent

**Role and responsibility.** Run targeted Tavily web searches per hotspot
category, de-duplicate URLs, and filter results by category relevance. It never
silently substitutes mock data.

| Aspect | Detail |
|--------|--------|
| Input from `WorkflowState` | `calculation_report.hotspots`, `research_findings`, `assessment_type`, `validated_data.country` |
| Output to `WorkflowState` | `research_findings`, `research_status`, `agent_statuses[research_agent]` |
| Tools used | `_run_search` (Tavily), `get_tavily_status`, `_is_relevant` heuristic |
| LLM usage | No |
| Failure handling | No calculation report → `SKIPPED`; Tavily unavailable → entries marked `UNAVAILABLE` and status `UNAVAILABLE` |
| Status values | `SUCCESS` / `PARTIAL` / `UNAVAILABLE` / `SKIPPED` |

**Key decisions.**

- **Per-hotspot queries.** Each hotspot category (up to 4) gets 2 specific
  queries from `CATEGORY_QUERIES`, plus a general sustainability query. This
  keeps research aligned with the user's actual emission profile.
- **URL de-duplication.** A strict `seen_urls` set prevents the same URL
  appearing twice across categories.
- **Relevance filtering.** `_is_relevant` rejects results whose text lacks the
  category's keywords (a transport query must mention transport terms), so a
  mis-routed search does not back a recommendation in the wrong category.
- **UNAVAILABLE markers.** When Tavily returns `UNAVAILABLE`, the finding is
  kept with its reason and `research_status` reflects the degradation. Real
  status is `SUCCESS` (≥4 real sources), `PARTIAL` (>0 real), or `UNAVAILABLE`
  (0 real).

---

## 6. Agent 4 — StrategyAgent

**Role and responsibility.** Generate specific, evidence-based recommendations
using the LLM, grounded in per-activity emission data and the research from
Agent 3. It never fabricates sources or reduction percentages.

| Aspect | Detail |
|--------|--------|
| Input from `WorkflowState` | `calculation_report` (results, hotspots, totals), `research_findings`, `revision_count`, `verification_results` (on retry), `validated_data` (appliances, flight routes) |
| Output to `WorkflowState` | `recommendations`, `agent_statuses[strategy_agent]` |
| Tools used | `_filter_sources` (credibility ranking), `_build_appliance_context`, `_build_flight_context`, `_build_fallback_recs` |
| LLM usage | Yes — primary recommendation generation (temperature 0.1); not called in mock mode |
| Failure handling | No calculation report → `FAILED`; invalid LLM JSON → fallback recs, status `PARTIAL`; LLM exception → fallback recs, status `PARTIAL` |
| Status values | `SUCCESS` / `PARTIAL` / `MOCK` / `FAILED` |

**Key decisions.**

- **Activity breakdown sorted by size.** The prompt receives every activity
  sorted largest-to-smallest by kg CO2e, with an explicit instruction to
  address the dominant source first (e.g. petrol car before a small
  two-wheeler contribution).
- **Appliance / flight context.** Optional appliance data (watts, hours/day,
  BEE star rating, derived monthly kWh) and flight routes are passed into the
  prompt so recommendations can reference specific equipment and routes.
- **Source credibility tiering.** Research is ranked `preferred` →
  `acceptable` → `low` before being placed in the prompt, and the prompt
  forbids citing YouTube, Facebook, Reddit, LinkedIn, simulation, or gaming
  sites.
- **No invented percentages.** The LLM may only state a reduction percentage if
  it is explicitly present in the cited research; otherwise
  `estimated_reduction_pct` is omitted.
- **Fallback recs marked PARTIAL.** When the LLM is unavailable, the agent
  builds documented best-practice recs targeting the dominant activity per
  category and stamps each with
  `recommendation_quality: "PARTIAL — LLM unavailable"`. The VerificationAgent
  then correctly downgrades these to `UNVERIFIED`.

---

## 7. Agent 5 — VerificationAgent

**Role and responsibility.** Independently verify every recommendation against
the retrieved research. It is deliberately independent of the StrategyAgent —
it re-checks sources, categories, claims, and mock/partial status from scratch.

| Aspect | Detail |
|--------|--------|
| Input from `WorkflowState` | `recommendations`, `calculation_report.hotspots`, `research_findings`, `revision_count` |
| Output to `WorkflowState` | `verification_results`, `verification_passed`, `agent_statuses[verification_agent]` |
| Tools used | `_url_is_real`, `_url_credibility`, `_verify_one` |
| LLM usage | Yes, optional — audits UNVERIFIED items for fabricated statistics/unsupported claims; skipped in mock mode |
| Failure handling | No recommendations → `verification_passed = True` (nothing to verify); verification error → `verification_passed = True` (skip the revision loop on error) |
| Status values | `SUCCESS` (passed) / `PARTIAL` (failed) |

**Key decisions.**

- **No sources → UNVERIFIED.** A recommendation with no real source URLs is
  `UNVERIFIED` regardless of its content.
- **Low-credibility sources flagged.** YouTube and other low-credibility
  domains are detected; if *all* of a recommendation's sources are
  low-credibility, it is flagged.
- **Source-category mismatch check.** A transport-domain source backing an
  electricity recommendation is flagged as a mismatch.
- **PARTIAL recs → UNVERIFIED.** Recommendations stamped
  `recommendation_quality: PARTIAL` (the fallback path) are downgraded to
  `UNVERIFIED` because they cannot be source-verified.
- **Implausible percentages.** Any `estimated_reduction_pct` above 80%, or any
  percentage claim with no supporting source, is flagged.
- **Revision cap.** `verification_passed` is true when the UNVERIFIED fraction
  is ≤ 0.30 (the `VERIFY_THRESHOLD`) or when `revision_count >= 2`. This caps
  the revision loop at two iterations.

A recommendation is `VERIFIED` only when all critical checks pass, all
evidence checks pass, the description references actual emission values, and
there are no issues. Otherwise it is `PARTIALLY_VERIFIED` (some evidence gaps)
or `UNVERIFIED` (critical failure or no sources).

---

## 8. Agent 6 — ReportAgent

**Role and responsibility.** Consolidate all agent outputs into a final
structured report (JSON + PDF), annotate recommendations with their
verification status, and derive an honest overall status.

| Aspect | Detail |
|--------|--------|
| Input from `WorkflowState` | `assessment_id`, `assessment_type`, `calculation_report`, `recommendations`, `verification_results`, `research_findings`, `agent_statuses`, `revision_count`, `errors` |
| Output to `WorkflowState` | `final_report`, `pdf_path`, `status`, `agent_statuses[report_agent]` |
| Tools used | `generate_pdf` (`app/reports/pdf_generator.py`), `_derive_status` |
| LLM usage | No |
| Failure handling | PDF generation failure → status `PARTIAL` (JSON report still produced); no calculation report → overall `FAILED` |
| Status values | `SUCCESS` / `PARTIAL` |

**Key decisions.**

- **Honest status derivation.** `_derive_status` returns `FAILED` only when
  there is no calculation report (or a zero-total, non-partial run). A
  `FACTOR_UNAVAILABLE` run returns `PARTIAL_SUCCESS`. Any errors, no real
  research, fallback (PARTIAL) recommendations, low verification, or partial
  calculation also yield `PARTIAL_SUCCESS`. A clean run is `SUCCESS`.
- **`verified_total_kg_co2e` vs `total_kg_co2e`.** The report surfaces both
  totals; the verified total excludes indicative (UNVERIFIED) factors so the
  reader sees the defensible number separately from the provisional one.
- **All six agents listed.** The final report's `agent_statuses` records every
  agent's outcome, and `verification_summary` records verified /
  partially-verified / unverified counts plus the revision count, so the
  reader can audit the run.
- **Annotated recommendations.** Each recommendation is stamped with its
  `verification_status` from the VerificationAgent before being written to the
  report.
- **Fixed limitations list.** Every report carries a limitations list
  (missing categories excluded not zeroed; factors are published estimates;
  flight excludes non-CO2; waste assumes landfill) plus, when research is
  unavailable, a note that recommendations are based on documented best
  practices only.

---

## 9. Agent Validation Summary

| Agent | LLM? | Deterministic core? | Honest degradation? |
|-------|:----:|:-------------------:|:--------------------:|
| DataCollectionAgent | No | Yes (Pydantic) | Yes — classifies missing/zero/invalid |
| CalculationAgent | Narration only | Yes | Yes — `FACTOR_UNAVAILABLE` → `PARTIAL_SUCCESS` |
| ResearchAgent | No | Yes (Tavily queries) | Yes — `UNAVAILABLE` markers |
| StrategyAgent | Yes (primary) | Fallback engine | Yes — PARTIAL recs stamped |
| VerificationAgent | Yes (audit) | Yes (rule checks) | Yes — PARTIAL recs → `UNVERIFIED` |
| ReportAgent | No | Yes | Yes — derives status, surfaces both totals |

The six agents form a pipeline in which the only non-deterministic step
(recommendation generation) is bracketed by deterministic verification and an
honest fallback, and every degradation is surfaced as a status code rather
than hidden.
