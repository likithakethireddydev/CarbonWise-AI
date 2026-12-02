# CarbonWise AI
## Multi-Agent Carbon Footprint Estimator & Intelligent Sustainability Advisor
### Academic Project — Subject: Agentic AI

---

## 1. Project Overview

CarbonWise AI is a backend-only Agentic AI system that estimates household and SME carbon footprints and recommends evidence-based carbon-reduction strategies. It demonstrates genuine multi-agent collaboration, autonomous tool calling, conditional decision-making, verification loops, and LangSmith-based evaluation.

---

## 2. Problem Statement

Individuals and small businesses lack affordable, accurate tools to understand and reduce their carbon emissions. Generic advice is useless without grounding in actual emission data. CarbonWise AI solves this by combining deterministic emission calculations with real-time web research and LLM reasoning — with every claim verified before it reaches the user.

---

## 3. Why This Is an Agentic AI Project

This is not a chatbot or a sequential Python script. It demonstrates:

- **Autonomous agent execution** — each of 6 specialized agents runs independently with its own role, tools, and decision logic
- **Multi-agent collaboration** — agents pass structured state through a LangGraph workflow, with outputs from one becoming inputs to the next
- **Tool calling** — agents invoke Tavily search, emission factor lookup, unit conversion, and PDF generation as callable tools
- **Conditional routing** — the LangGraph workflow routes conditionally based on verification results, looping back for revision when recommendations fail quality checks
- **Verification and self-correction** — Agent 5 independently audits Agents 4's outputs and triggers revision cycles (up to 2 retries)
- **Evidence-based reasoning** — the LLM never invents emission factors or statistics; all numbers come from documented sources
- **Measurable evaluation** — LangSmith (or local) evaluation with 5 custom evaluators and 10 test scenarios

---

## 4. System Architecture

```mermaid
graph TD
    A[User Request] --> B[Agent 1: Data Collection]
    B -->|Validated Data| C[Agent 2: Emission Calculator]
    C -->|Calculation Report| D[Agent 3: Research Agent]
    D -->|Research Findings| E[Agent 4: Strategy Agent]
    E -->|Recommendations| F[Agent 5: Verification Agent]
    F -->|PASS| G[Agent 6: Report Agent]
    F -->|FAIL - revision count < 2| H[Handle Revision]
    H --> E
    G --> I[JSON + PDF Report]
    B -->|Validation Error| J[Error Handler]

    subgraph LangGraph StateGraph
        B
        C
        D
        E
        F
        G
        H
        J
    end

    subgraph Tools
        T1[Tavily Search]
        T2[Emission Factor Repository]
        T3[Unit Conversion]
        T4[Pydantic Validation]
        T5[ReportLab PDF]
    end

    D --> T1
    C --> T2
    B --> T3
    B --> T4
    G --> T5
```

---

## 5. Multi-Agent Responsibilities

| Agent | Role | Key Tools | LLM Used? |
|-------|------|-----------|-----------|
| Agent 1 — Data Collection | Validates and standardises input | Pydantic, unit conversion | No |
| Agent 2 — Emission Calculator | Deterministic emission calculation | Emission factor repository | Only for explanation text |
| Agent 3 — Research | Finds sustainability strategies | Tavily Search API | No |
| Agent 4 — Strategy | Generates recommendations | LLM reasoning | Yes |
| Agent 5 — Verification | Audits claims, triggers revisions | Deterministic checks + LLM | Optional |
| Agent 6 — Report | Assembles final report and PDF | ReportLab | No |

---

## 6. Agent Collaboration

Agents share state via a `WorkflowState` TypedDict passed through the LangGraph graph. Each agent reads from and writes to specific keys. No agent can bypass another — the graph enforces the execution order.

The verification loop (Agent 5 → revision → Agent 4 → Agent 5) is a genuine autonomous retry cycle with a maximum of 2 revisions, preventing infinite loops.

---

## 7. LangChain Usage

- `ChatOpenAI` from `langchain_openai` for all LLM calls, pointed at OpenRouter
- `langchain_core.vectorstores.InMemoryVectorStore` for research context
- LangChain tool wrappers for Tavily integration

---

## 8. CrewAI Note

CrewAI requires Python ≤ 3.13. This environment runs Python 3.14. **LangGraph is used as the equivalent orchestration framework** — it provides the same multi-agent coordination, state management, and conditional routing that CrewAI offers, with more explicit control over workflow transitions.

---

## 9. LangGraph Usage

LangGraph `StateGraph` orchestrates all six agents as nodes with explicit edge definitions:

- Linear edges: collect → calculate → research → strategize → verify
- Conditional edge after verification: pass → report, fail → revision
- Revision loop: handle_revision → generate_strategies (back-edge)
- Error edge: any node failure → handle_error → END

---

## 10. Tavily Integration

`langchain_tavily.TavilySearchResults` is used as a callable tool in the Research Agent. It searches for carbon-reduction strategies, government guidelines, and industry-specific recommendations. When `TAVILY_API_KEY` is absent, the tool returns clearly labelled `[MOCK]` results.

---

## 11. LangSmith Tracing

Set `LANGCHAIN_TRACING_V2=true` and `LANGCHAIN_API_KEY` in `.env` to enable automatic trace capture of every LLM call and agent execution. All traces are grouped under the `carbonwise-ai` project.

---

## 12. LangSmith Experiments

10 evaluation scenarios are defined in `app/evaluation/datasets.py`:

1. High electricity household
2. High transportation household
3. Incomplete data household
4. High electricity SME
5. SME transport emissions
6. Missing emission factor
7. Conflicting research sources
8. Unsupported reduction percentage
9. Wrong geography factor
10. Low-budget recommendations

Five custom evaluators score each scenario:
- `calculation_correctness` — deterministic check vs expected values
- `recommendation_relevance` — do recommendations address hotspots?
- `factual_grounding` — are source URLs provided?
- `uncertainty_communication` — are limitations documented?
- `llm_judge_quality` — LLM-as-judge scores recommendation quality

When `LANGCHAIN_API_KEY` is absent, results are labelled `LOCAL_EVALUATION`.

---

## 13. Emission Calculation Methodology

**Formula:** `emissions_kg_co2e = activity_value × emission_factor`

All calculations are deterministic Python — no LLM involvement. Missing data is recorded in `missing_categories`, never silently set to zero.

**Emission factors used:**

| Activity | Factor | Source |
|----------|--------|--------|
| India grid electricity | 0.716 kg CO₂e/kWh | CEA 2022 |
| India LPG cooking | 2.983 kg CO₂e/kg | IPCC 2006 |
| Petrol car (India) | 0.192 kg CO₂e/km | MoEFCC |
| Diesel generator | 2.68 kg CO₂e/litre | IPCC 2006 |
| India domestic flight | 0.255 kg CO₂e/pkm | ICAO |
| Municipal solid waste | 0.5 kg CO₂e/kg | MoEFCC |

---

## 14. Data Sources

- Central Electricity Authority, India (CEA): https://cea.nic.in
- Ministry of Environment, Forest and Climate Change, India (MoEFCC)
- Bureau of Energy Efficiency, India: https://beeindia.gov.in
- IPCC 2006 Guidelines for National Greenhouse Gas Inventories
- GHG Protocol Corporate Standard
- ICAO Carbon Emissions Calculator
- International Water Association (IWA)

---

## 15. API Documentation

Interactive docs at `http://localhost:8000/docs` after starting the server.

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/assessment/household` | Run household carbon assessment |
| POST | `/api/v1/assessment/sme` | Run SME carbon assessment |
| POST | `/api/v1/carbon/calculate` | Quick deterministic calculation |
| POST | `/api/v1/agents/run` | Manually trigger agent workflow |
| GET | `/api/v1/agents/status/{run_id}` | Check workflow status |
| GET | `/api/v1/agents/traces/{run_id}` | Inspect agent execution trace |
| POST | `/api/v1/research/search` | Tavily sustainability search |
| GET | `/api/v1/recommendations/{id}` | Get recommendations for assessment |
| GET | `/api/v1/assessment/{id}/report` | Full assessment report |
| GET | `/api/v1/assessment/history` | List all assessments |
| POST | `/api/v1/evaluation/datasets` | Create LangSmith dataset |
| POST | `/api/v1/evaluation/run` | Run evaluation experiment |
| GET | `/api/v1/evaluation/results` | Get latest evaluation results |
| GET | `/health` | Service health check |

---

## 16. Installation

```powershell
# From Lab2 directory
cd carbonwise-ai

# Install dependencies (uses existing Lab2 venv)
..\venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 17. Environment Variables

Copy `.env.example` to `.env` in the `carbonwise-ai` folder and fill in your keys:

```
OPENROUTER_API_KEY=your_openrouter_key     # Required
TAVILY_API_KEY=your_tavily_key             # Optional - mocked if absent
LANGCHAIN_API_KEY=your_langsmith_key       # Optional - local eval if absent
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=carbonwise-ai
DATABASE_URL=sqlite:///./carbonwise.db
MOCK_MODE=false
```

The `.env` file from the parent `Lab2` folder is also read automatically.

---

## 18. Running the Project

```powershell
cd c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai

# Start the API server
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
..\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# API docs: http://localhost:8000/docs
```

---

## 19. Testing

```powershell
cd c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai
$env:PYTHONPATH = "c:\Users\Likitha Reddy\Desktop\Lab2\carbonwise-ai"
$env:MOCK_MODE = "true"

# Run all 58 tests
..\venv\Scripts\python.exe -m pytest tests/ -v

# Run only calculation tests
..\venv\Scripts\python.exe -m pytest tests/test_calculations.py -v

# Run evaluation suite
..\venv\Scripts\python.exe scripts/run_evaluations.py

# Verify emission factors
..\venv\Scripts\python.exe scripts/seed_emission_factors.py
```

---

## 20. Limitations and Future Improvements

**Current limitations:**
- Scope 3 (supply chain) emissions not fully covered for SMEs
- Emission factors are manually seeded; no live database sync
- CrewAI not used (requires Python ≤ 3.13; LangGraph used instead)
- PDF generation is text-based; charts/graphs not included

**Future improvements:**
- Async workflow execution for better API throughput
- Real-time emission factor database (CEA API, GHG Protocol feeds)
- Scope 3 supply-chain emissions calculator
- Multi-language support for India's regional languages
- Time-series tracking for emission reduction progress

---

## Deterministic Calculators vs LLM Agents

| Aspect | Deterministic Calculator | LLM Agent |
|--------|--------------------------|-----------|
| Used for | Emission calculations | Recommendations, explanations |
| Input | Activity data + emission factors | Context, research, instructions |
| Output | Exact numbers | Natural language, structured JSON |
| Reproducibility | Identical output for same input | May vary |
| Trust | Fully auditable | Requires verification (Agent 5) |
| Examples in this project | `emission_calculator.py` | `strategy_agent.py`, `report_agent.py` |

The LLM is **never** used for arithmetic or for inventing emission factors. It is used only for reasoning about what the numbers mean and how to act on them.
