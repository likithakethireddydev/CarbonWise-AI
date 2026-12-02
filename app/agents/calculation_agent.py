"""
Agent 2 - CalculationAgent
Deterministic emission calculator — LLM never touches the numbers.
LLM only narrates the methodology summary.
"""
import logging
from app.workflows.state import WorkflowState
from app.calculations.emission_calculator import calculate_household, calculate_sme
from app.config import settings

logger = logging.getLogger(__name__)


class CalculationAgent:

    def run(self, state: WorkflowState) -> WorkflowState:
        log = list(state.get("execution_log", []))
        errors = list(state.get("errors", []))
        agent_statuses = dict(state.get("agent_statuses", {}))
        log.append("CalculationAgent: START")

        validated = state.get("validated_data")
        if not validated:
            errors.append("CalculationAgent: no validated_data")
            agent_statuses["calculation_agent"] = "FAILED"
            state.update({"errors": errors, "execution_log": log,
                          "agent_statuses": agent_statuses, "status": "FAILED"})
            return state

        atype = state.get("assessment_type", "household").lower()
        aid = state.get("assessment_id", "unknown")
        country = validated.get("country", "india")
        period = validated.get("reporting_period", "monthly")

        try:
            if atype == "household":
                report = calculate_household(aid, validated, country, period)
            elif atype == "sme":
                report = calculate_sme(aid, validated, country, period)
            else:
                errors.append(f"CalculationAgent: unknown type={atype}")
                agent_statuses["calculation_agent"] = "FAILED"
                state.update({"errors": errors, "execution_log": log,
                              "agent_statuses": agent_statuses, "status": "FAILED"})
                return state

            log.append(
                f"CalculationAgent: {len(report.results)} categories calculated | "
                f"total={report.total_kg_co2e} kg CO2e | "
                f"hotspots={report.hotspots} | "
                f"missing={len(report.missing_categories)} categories | "
                f"partial={report.has_partial_results}"
            )

            # LLM narrates methodology (non-critical)
            methodology_note = report.methodology_note
            if not settings.is_mock_mode:
                try:
                    from langchain_openai import ChatOpenAI
                    llm = ChatOpenAI(
                        model=settings.llm_model,
                        api_key=settings.openrouter_api_key,
                        base_url=settings.llm_base_url,
                        max_tokens=200,
                        temperature=0,
                    )
                    prompt = (
                        f"In 2 sentences, explain the GHG Protocol methodology for a "
                        f"{atype} carbon footprint of {report.total_tonnes_co2e:.3f} tCO2e/{period}. "
                        f"Top categories: {', '.join(report.hotspots)}. Be factual and concise."
                    )
                    resp = llm.invoke(prompt)
                    methodology_note = resp.content.strip()
                    log.append("CalculationAgent: LLM methodology note generated")
                except Exception as exc:
                    logger.warning("LLM methodology note failed: %s", exc)

            report_dict = report.model_dump()
            report_dict["methodology_note"] = methodology_note

            # PARTIAL_SUCCESS when factor unavailable — not FAILED
            calc_status = "PARTIAL" if report.has_partial_results else "SUCCESS"
            agent_statuses["calculation_agent"] = calc_status
            log.append(f"CalculationAgent: DONE | status={calc_status}")

            state.update({
                "calculation_report": report_dict,
                "agent_statuses": agent_statuses,
                "execution_log": log,
                "errors": errors,
            })

        except Exception as exc:
            logger.exception("CalculationAgent exception")
            errors.append(f"CalculationAgent exception: {exc}")
            agent_statuses["calculation_agent"] = "FAILED"
            state.update({"errors": errors, "execution_log": log,
                          "agent_statuses": agent_statuses, "status": "FAILED"})

        return state
