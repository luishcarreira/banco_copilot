"""Schemas de request/response da API (camada de apresentação)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


PROMPT_EXAMPLES = [
    # Crédito / exposição
    "Quais clientes possuem exposição acima de R$ 1 milhão?",
    "Liste os clientes com maior saldo devedor na carteira agro.",
    "Qual a exposição total da carteira corporate?",
    # Inadimplência
    "Liste os clientes inadimplentes há mais de 90 dias.",
    "Qual o volume de parcelas vencidas no segmento agro?",
    # Risco
    "Quais operações apresentam maior risco atualmente?",
    "Mostre o perfil de risco do cliente Frigorífico Sul S.A.",
    "Qual a probabilidade de default da carteira agro?",
    # Relatórios
    "Monte um resumo executivo da carteira agro.",
    "Crie um relatório consolidado da carteira de crédito.",
    "Qual o expected loss total da carteira?",
    # Compliance / políticas
    "Quais políticas de compliance se aplicam a operações acima de R$ 5 milhões?",
    "Existe alguma restrição para crédito no segmento de commodities?",
]


class QueryRequest(BaseModel):
    """Pergunta em linguagem natural para o copilot."""

    question: str = Field(
        min_length=3,
        max_length=500,
        examples=PROMPT_EXAMPLES[:4],
    )
    thread_id: str | None = Field(
        default=None,
        description="Identificador único da conversa para histórico/memória",
    )


class QueryResponse(BaseModel):
    """Resposta estruturada do copilot."""

    answer: str
    intent: str
    plan: str
    agent: str
    selected_skills: list[str]
    data: dict[str, Any]
    compliance_approved: bool
    compliance_notes: str
    trace: list[str]
    next_actions: list[str] = Field(default_factory=list, description="Próximos passos sugeridos pelo copiloto para guiar o analista")
    blocked: bool = Field(default=False, description="True quando o guardrail de entrada barrou a pergunta")
    guardrail_category: str | None = Field(default=None, description="Categoria do bloqueio (prompt_injection, secret_exfil, compliance_bypass, out_of_scope)")
    thread_id: str | None = Field(default=None, description="Identificador único da conversa para histórico/memória")
    pending_approval: bool = Field(default=False, description="True quando o relatório requer aprovação humana antes de ser liberado")
    approval_id: str | None = Field(default=None, description="ID da aprovação pendente (use GET /copilot/approval/{id})")



class ReportRequest(BaseModel):
    """Solicitação de relatório consolidado (opcionalmente por segmento)."""

    segment: str | None = Field(default=None, examples=["agro"])
    question: str = Field(
        default="Crie um relatório consolidado da carteira de crédito.",
        max_length=500,
    )


class ApprovalActionRequest(BaseModel):
    """Body para aprovar ou rejeitar um relatório pendente."""

    reviewer_notes: str | None = Field(default=None, max_length=1000)


class ApprovalResponse(BaseModel):
    """Estado de uma aprovação de relatório."""

    approval_id: str
    status: str
    question: str
    report: str
    intent: str | None
    reviewer: str | None
    reviewer_notes: str | None
    created_at: datetime
    reviewed_at: datetime | None
    thread_id: str | None


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    llm_active: bool
    langfuse_active: bool
    rag_enabled: bool
    redis_active: bool
