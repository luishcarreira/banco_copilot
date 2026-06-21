"""Nó de Input Guardrail — valida a pergunta antes de acionar o pipeline.

Roda como primeiro nó do grafo. Se a entrada for barrada (prompt injection, exfiltração de
segredos, burla de compliance ou fora de escopo), monta uma resposta segura de recusa e o
grafo é curto-circuitado direto para o END (sem chamar LLM/dados). Caso contrário, segue o
fluxo normal para a análise de intenção.
"""

from __future__ import annotations

from typing import Any

from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState


def make_input_guardrail_node(deps: GraphDependencies):
    async def input_guardrail_node(state: CopilotState) -> dict[str, Any]:
        question = state["question"]
        trace = state.get("trace", [])

        if not deps.settings.guardrails_enabled:
            return {"blocked": False, "trace": trace + ["guardrail:disabled"]}

        result = deps.guardrail_agent.check(question, deps.llm)

        if result.allowed:
            return {"blocked": False, "trace": trace + ["guardrail:pass"]}

        # Bloqueado: resposta segura + curto-circuito. Registra no histórico para a memória.
        history = state.get("history", []) + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": result.message},
        ]
        return {
            "blocked": True,
            "guardrail_category": result.category,
            "intent": "blocked",
            "final_response": result.message,
            "compliance_approved": True,
            "compliance_notes": f"Bloqueado pelo guardrail de entrada ({result.category}).",
            "requires_human_approval": False,
            "approval_id": None,
            "next_actions": [],
            "history": history,
            "trace": trace + [f"guardrail:block:{result.category}"],
        }

    return input_guardrail_node
