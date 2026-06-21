"""Nó de Planning — descreve o plano de execução para a intenção detectada."""

from __future__ import annotations

import json
from typing import Any

from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState
from banco_copilot.prompts import load_prompt
from banco_copilot.services.llm_service import LLMUnavailableError


def make_planning_node(deps: GraphDependencies):
    async def planning_node(state: CopilotState) -> dict[str, Any]:
        intent = state["intent"]
        parameters = state.get("parameters", {})
        try:
            system = load_prompt("planning")
            user = (
                f"Intenção: {intent}\n"
                f"Parâmetros: {json.dumps(parameters, ensure_ascii=False)}"
            )
            plan = deps.llm.complete(system, user, service_type="planning")
        except LLMUnavailableError:
            plan = f"Buscar dados para a intenção '{intent}' e gerar resposta estruturada."

        return {"plan": plan, "trace": state.get("trace", []) + ["planning"]}

    return planning_node
