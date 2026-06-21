"""Estado compartilhado do StateGraph do LangGraph.

O estado é o contrato que flui entre os nós do workflow. Cada nó lê e enriquece este
dicionário tipado. Os campos refletem o desenho do domínio:
UserQuestion → ExecutionPlan → SelectedSkills → RetrievedData → GeneratedReport → FinalResponse.
"""

from __future__ import annotations

from typing import Any, TypedDict


class CopilotState(TypedDict, total=False):
    """Estado do grafo do Banco Copilot."""

    # Entrada
    question: str
    customer_id: int | None

    # Guardrail de entrada (curto-circuita o grafo quando bloqueado)
    blocked: bool
    guardrail_category: str

    # Intent Analysis
    intent: str
    parameters: dict[str, Any]

    # Planning
    plan: str

    # Skill Selection
    selected_skills: list[str]
    agent: str

    # Data Retrieval
    retrieved_data: dict[str, Any]

    # Risk Analysis
    risk_assessment: dict[str, Any]

    # Report Generation
    generated_report: str

    # Compliance / Validação
    compliance_approved: bool
    compliance_notes: str

    # Saída final
    final_response: str

    # Próximas ações sugeridas (copiloto guiando o analista)
    next_actions: list[str]

    # Histórico de conversa (memória)
    history: list[dict[str, str]]

    # Human-in-the-Loop
    requires_human_approval: bool
    approval_id: str | None

    # Diagnóstico (etapas executadas, para observabilidade/depuração)
    trace: list[str]

