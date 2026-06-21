"""Nó de Skill Selection — o supervisor escolhe agente e skills para a intenção."""

from __future__ import annotations

from typing import Any

from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState


def make_skill_selection_node(deps: GraphDependencies):
    async def skill_selection_node(state: CopilotState) -> dict[str, Any]:
        route = deps.supervisor.route(state["intent"])
        return {
            "agent": route.agent,
            "selected_skills": list(route.skills),
            "trace": state.get("trace", []) + [f"select:{route.agent}:{','.join(route.skills)}"],
        }

    return skill_selection_node
