"""Nó de Response Validation — valida compliance e monta a resposta final."""

from __future__ import annotations

from typing import Any

from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState
from banco_copilot.logging_config import get_logger
from banco_copilot.prompts import load_prompt

logger = get_logger(__name__)

# Sugestões determinísticas por intenção — usadas quando o LLM está indisponível ou falha,
# garantindo que o copiloto sempre ofereça próximos passos ao analista.
_FALLBACK_ACTIONS: dict[str, list[str]] = {
    "credit_exposure": [
        "Detalhar o cliente de maior exposição",
        "Comparar exposição entre segmentos",
        "Gerar relatório consolidado da carteira",
    ],
    "overdue_customers": [
        "Ver perfil do maior inadimplente",
        "Calcular expected loss da carteira",
        "Inadimplentes acima de 90 dias",
    ],
    "portfolio_risk": [
        "Detalhar operações de maior risco",
        "Probabilidade de default por segmento",
        "Gerar relatório executivo de risco",
    ],
    "customer_profile": [
        "Ver contratos e vencimentos do cliente",
        "Analisar risco deste cliente",
        "Compliance das operações do cliente",
    ],
    "executive_summary": [
        "Detalhar exposição por segmento",
        "Listar inadimplentes da carteira",
        "Gerar relatório para o board",
    ],
    "board_report": [
        "Detalhar maiores riscos da carteira",
        "Comparar agro vs corporate",
        "Expected loss total da carteira",
    ],
    "policy_question": [
        "Quais clientes se enquadram nessa política",
        "Compliance para operações acima de R$5M",
        "Gerar resumo executivo da carteira",
    ],
}

_GENERIC_ACTIONS = [
    "Gerar relatório consolidado da carteira",
    "Listar clientes com maior exposição",
    "Inadimplentes há mais de 90 dias",
]


def _fallback_actions(intent: str) -> list[str]:
    return _FALLBACK_ACTIONS.get(intent, _GENERIC_ACTIONS)


def _generate_next_actions(deps: GraphDependencies, question: str, answer: str, intent: str) -> list[str]:
    """Pede ao LLM 2-3 próximos passos; cai para sugestões por intenção em caso de falha."""
    try:
        user = (
            f"Pergunta do analista:\n{question}\n\n"
            f"Resposta entregue:\n{answer}\n\n"
            f"Intenção detectada: {intent}\n\n"
            "Gere as próximas ações sugeridas."
        )
        raw = deps.llm.complete(
            system=load_prompt("next_actions"),
            user=user,
            service_type="next_actions",
        )
        actions: list[str] = []
        for line in raw.splitlines():
            cleaned = line.strip().lstrip("-*•0123456789. ").strip().strip('"').strip()
            if cleaned:
                actions.append(cleaned)
        actions = actions[:3]
        return actions or _fallback_actions(intent)
    except Exception as exc:  # noqa: BLE001 - próximos passos são best-effort
        logger.warning("next_actions_generation_failed", error=str(exc))
        return _fallback_actions(intent)


def make_response_validation_node(deps: GraphDependencies):
    async def response_validation_node(state: CopilotState) -> dict[str, Any]:
        report = state.get("generated_report", "")
        question = state["question"]

        approved, notes = deps.compliance_agent.validate(question, report, deps.llm)
        requires_approval = deps.compliance_agent.requires_approval(question, report)

        final = report
        if not approved:
            final = (
                "⚠️ Resposta retida pela validação de compliance.\n"
                f"Motivo: {notes}"
            )
        elif notes != "OK":
            final = f"{report}\n\n[Compliance] {notes}"

        # Injeta citações do RAG quando presentes (aninhadas sob o resultado do MCP Agent)
        mcp_result = state.get("retrieved_data", {}).get("mcp", {})
        citations = mcp_result.get("policy_citations", [])
        if citations and approved:
            citation_text = ", ".join(
                f"{c['source']}#{c['chunk_index']}" for c in citations
            )
            final += f"\n\n**Fontes consultadas:** {citation_text}"

        # Atualiza o histórico de conversas (para memória persistente)
        history = state.get("history", []) + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": final},
        ]

        # Próximos passos sugeridos — só quando a resposta foi liberada pelo compliance.
        intent = state.get("intent", "unknown")
        next_actions = (
            _generate_next_actions(deps, question, final, intent) if approved else []
        )

        return {
            "compliance_approved": approved,
            "compliance_notes": notes,
            "requires_human_approval": requires_approval,
            "approval_id": None,
            "final_response": final,
            "next_actions": next_actions,
            "history": history,
            "trace": state.get("trace", []) + ["validate"],
        }

    return response_validation_node
