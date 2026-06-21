"""Nó de Risk Analysis — aciona o Risk Agent quando a intenção exige análise de risco."""

from __future__ import annotations

from typing import Any

from banco_copilot.domain.enums import Intent
from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState

# Intenções que demandam cálculo explícito de risco.
_RISK_INTENTS = {Intent.PORTFOLIO_RISK.value, Intent.BOARD_REPORT.value}


def make_risk_analysis_node(deps: GraphDependencies):
    async def risk_analysis_node(state: CopilotState) -> dict[str, Any]:
        if state.get("intent") not in _RISK_INTENTS:
            return {"trace": state.get("trace", []) + ["risk:skip"]}

        assessment = await deps.risk_agent.assess(state.get("parameters", {}), deps.skill_ctx)
        return {
            "risk_assessment": assessment,
            "trace": state.get("trace", []) + ["risk"],
        }

    return risk_analysis_node
