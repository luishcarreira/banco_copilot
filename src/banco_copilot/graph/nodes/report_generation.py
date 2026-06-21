"""Nó de Report Generation — produz o texto de relatório/resumo a partir dos dados."""

from __future__ import annotations

from typing import Any

from banco_copilot.domain.enums import Intent
from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState


def _flatten_for_summary(state: CopilotState) -> dict[str, Any]:
    """Combina os dados recuperados em um único payload para o relatório."""
    data: dict[str, Any] = {}
    retrieved = state.get("retrieved_data", {})

    # Skills de dados gravam sob seus próprios nomes; achatamos o que for útil.
    for value in retrieved.values():
        if isinstance(value, dict):
            data.update(value)

    if state.get("risk_assessment"):
        data["expected_loss"] = state["risk_assessment"]["metrics"].get("expected_loss")
        data["expected_loss_ratio"] = state["risk_assessment"]["metrics"].get("expected_loss_ratio")
        data["risk_interpretation"] = state["risk_assessment"].get("interpretation")
    return data


def make_report_generation_node(deps: GraphDependencies):
    async def report_generation_node(state: CopilotState) -> dict[str, Any]:
        question = state["question"]
        intent = state.get("intent")
        ctx = deps.skill_ctx

        if intent == Intent.BOARD_REPORT.value:
            sections = {
                "Exposição": state.get("retrieved_data", {}).get("GetCreditExposure", {}),
                "Inadimplência": state.get("retrieved_data", {}).get("GetOverdueCustomers", {}),
                "Risco": state.get("risk_assessment", {}).get("metrics", {}),
            }
            report = await deps.report_agent.board_report(question, sections, ctx)
        else:
            data = _flatten_for_summary(state)
            report = await deps.report_agent.executive_summary(question, data, ctx)

        return {"generated_report": report, "trace": state.get("trace", []) + ["report"]}

    return report_generation_node
