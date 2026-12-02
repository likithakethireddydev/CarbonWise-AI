"""
Agent 1 - DataCollectionAgent
Validates and standardises raw assessment input.
Distinguishes: zero activity vs missing information vs invalid input.
"""
import logging
from typing import Any

from app.workflows.state import WorkflowState
from app.tools.validation_tool import HouseholdInputValidator, SMEInputValidator
from app.tools.unit_conversion import convert

logger = logging.getLogger(__name__)


class DataCollectionAgent:

    def run(self, state: WorkflowState) -> WorkflowState:
        log = list(state.get("execution_log", []))
        errors = list(state.get("errors", []))
        agent_statuses = dict(state.get("agent_statuses", {}))
        log.append("DataCollectionAgent: START")

        raw = state.get("raw_input", {})
        atype = state.get("assessment_type", "household").lower()

        try:
            if atype == "household":
                validator = HouseholdInputValidator()
            elif atype == "sme":
                validator = SMEInputValidator()
            else:
                errors.append(f"DataCollectionAgent: unknown assessment_type={atype}")
                agent_statuses["data_collection_agent"] = "FAILED"
                state.update({"errors": errors, "execution_log": log,
                              "agent_statuses": agent_statuses, "status": "FAILED"})
                return state

            result = validator.validate(raw)
            log.append(
                f"DataCollectionAgent: validation complete | valid={result.is_valid} | "
                f"errors={result.errors} | warnings={len(result.warnings)} warnings"
            )

            if not result.is_valid:
                errors.extend(result.errors)
                agent_statuses["data_collection_agent"] = "FAILED"
                state.update({
                    "validation_errors": result.errors,
                    "missing_fields": [],
                    "validated_data": None,
                    "errors": errors,
                    "execution_log": log,
                    "agent_statuses": agent_statuses,
                    "status": "FAILED",
                })
                return state

            # Identify genuinely missing (None) optional fields
            # Zero is valid activity — None means not provided
            missing = []
            std = dict(result.standardized_data)
            for field, val in std.items():
                if val is None and field not in ("country", "reporting_period",
                                                  "organisation_name", "num_employees",
                                                  "region", "industry", "business_name"):
                    missing.append(field)

            # Surface plausibility flags as warnings in log
            for flag in result.plausibility_flags:
                log.append(f"DataCollectionAgent: PLAUSIBILITY WARNING — {flag}")

            # Unit conversions
            if std.get("two_wheeler_miles") is not None:
                std["two_wheeler_km"] = convert(std.pop("two_wheeler_miles"), "miles", "km")
                log.append("DataCollectionAgent: converted two_wheeler_miles -> km")

            provided = {k: v for k, v in std.items() if v is not None and k not in
                        ("country", "reporting_period", "organisation_name", "num_employees")}
            log.append(
                f"DataCollectionAgent: DONE | "
                f"{len(provided)} fields provided | {len(missing)} fields missing"
            )
            agent_statuses["data_collection_agent"] = "SUCCESS"

            state.update({
                "validated_data": std,
                "validation_errors": result.errors,
                "missing_fields": missing,
                "agent_statuses": agent_statuses,
                "execution_log": log,
                "errors": errors,
            })

        except Exception as exc:
            logger.exception("DataCollectionAgent error")
            errors.append(f"DataCollectionAgent exception: {exc}")
            agent_statuses["data_collection_agent"] = "FAILED"
            state.update({"errors": errors, "execution_log": log,
                          "agent_statuses": agent_statuses, "status": "FAILED"})

        return state
