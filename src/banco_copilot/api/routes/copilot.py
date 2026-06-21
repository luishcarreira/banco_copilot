"""Rotas do copilot: query em linguagem natural, relatório consolidado e aprovações HITL.

Ambas as rotas de execução rodam o StateGraph do LangGraph ponta a ponta. Quando o grafo
detecta que um relatório envolve decisão de crédito, retorna status pendente e persiste o
conteúdo em ``report_approvals`` até que um revisor humano aprove ou rejeite.
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from prometheus_client import Counter, Histogram

from banco_copilot.api.deps import get_approval_repository, get_graph_dependencies, get_langfuse
from banco_copilot.api.schemas import (
    ApprovalActionRequest,
    ApprovalResponse,
    QueryRequest,
    QueryResponse,
    ReportRequest,
)
from banco_copilot.api.security import get_current_user, limiter
from banco_copilot.config import get_settings
from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.services.langfuse_service import LangfuseService
from banco_copilot.graph.workflow import run_workflow
from banco_copilot.repositories.approval_repository import ApprovalRepository

router = APIRouter(prefix="/copilot", tags=["copilot"])

# Métricas Prometheus (expostas em /metrics).
QUERY_COUNTER = Counter("copilot_queries_total", "Total de queries ao copilot", ["intent"])
QUERY_LATENCY = Histogram("copilot_query_seconds", "Latência das queries do copilot")

_RATE = get_settings().rate_limit


def _emit_scores(
    langfuse: LangfuseService,
    trace,
    state: dict,
    *,
    latency_seconds: float,
    requires_human_approval: bool | None = None,
) -> None:
    """Envia os scores de qualidade da execução para a trace do Langfuse (no-op se desabilitado)."""
    langfuse.score(trace, name="latency_seconds", value=latency_seconds, data_type="NUMERIC")
    langfuse.score(
        trace, name="intent", value=state.get("intent", "unknown"), data_type="CATEGORICAL"
    )
    langfuse.score(
        trace,
        name="compliance_approved",
        value=1.0 if state.get("compliance_approved", True) else 0.0,
        data_type="BOOLEAN",
    )
    langfuse.score(
        trace,
        name="guardrail_blocked",
        value=1.0 if state.get("blocked", False) else 0.0,
        data_type="BOOLEAN",
        comment=state.get("guardrail_category") or None,
    )
    if requires_human_approval is not None:
        langfuse.score(
            trace,
            name="requires_human_approval",
            value=1.0 if requires_human_approval else 0.0,
            data_type="BOOLEAN",
        )


def _to_response(state: dict, thread_id: str | None = None) -> QueryResponse:
    return QueryResponse(
        answer=state.get("final_response", ""),
        intent=state.get("intent", "unknown"),
        plan=state.get("plan", ""),
        agent=state.get("agent", ""),
        selected_skills=state.get("selected_skills", []),
        data=state.get("retrieved_data", {}),
        compliance_approved=state.get("compliance_approved", True),
        compliance_notes=state.get("compliance_notes", "OK"),
        trace=state.get("trace", []),
        next_actions=state.get("next_actions", []),
        blocked=state.get("blocked", False),
        guardrail_category=state.get("guardrail_category"),
        thread_id=thread_id,
    )


@router.post("/query", response_model=QueryResponse)
@limiter.limit(_RATE)
async def query(
    request: Request,
    payload: QueryRequest,
    deps: GraphDependencies = Depends(get_graph_dependencies),
    langfuse: LangfuseService = Depends(get_langfuse),
    _user: str = Depends(get_current_user),
) -> QueryResponse:
    """Interpreta a pergunta, executa o grafo multi-agente e devolve resposta estruturada.

    Quando o relatório envolve decisão de crédito, a resposta é retida para aprovação humana
    e retornada com ``pending_approval=True`` e um ``approval_id``.
    """
    thread_id = payload.thread_id or "default-session"
    lf_trace = langfuse.start_trace(
        name="copilot_query",
        input={"question": payload.question, "thread_id": thread_id},
        metadata={"user": _user},
        session_id=thread_id,
        user_id=_user,
        tags=["copilot_query", get_settings().environment],
    )
    started = time.perf_counter()
    with QUERY_LATENCY.time():
        state = await run_workflow(deps, payload.question, thread_id=thread_id)
    latency_seconds = time.perf_counter() - started
    QUERY_COUNTER.labels(intent=state.get("intent", "unknown")).inc()

    if deps.conversation_repo:
        await deps.conversation_repo.save_interaction(
            thread_id=thread_id,
            question=payload.question,
            answer=state.get("final_response", ""),
            intent=state.get("intent", "unknown"),
        )

    # Human-in-the-Loop: relatórios de decisão de crédito aguardam aprovação humana
    if state.get("requires_human_approval") and deps.approval_repo:
        approval_id = await deps.approval_repo.create_pending(
            thread_id=thread_id,
            question=payload.question,
            report=state.get("generated_report", state.get("final_response", "")),
            intent=state.get("intent", "unknown"),
        )
        _emit_scores(
            langfuse, lf_trace, state,
            latency_seconds=latency_seconds, requires_human_approval=True,
        )
        langfuse.end_trace(lf_trace, output={"pending_approval": True, "approval_id": approval_id})
        return QueryResponse(
            answer=(
                "⏳ Este relatório envolve uma decisão de crédito e requer aprovação humana "
                f"antes de ser liberado. Use `GET /copilot/approval/{approval_id}` para "
                "verificar o status após revisão."
            ),
            intent=state.get("intent", "unknown"),
            plan=state.get("plan", ""),
            agent=state.get("agent", ""),
            selected_skills=state.get("selected_skills", []),
            data={},
            compliance_approved=state.get("compliance_approved", True),
            compliance_notes=state.get("compliance_notes", "OK"),
            trace=state.get("trace", []),
            next_actions=[],
            thread_id=thread_id,
            pending_approval=True,
            approval_id=approval_id,
        )

    _emit_scores(
        langfuse, lf_trace, state,
        latency_seconds=latency_seconds, requires_human_approval=False,
    )
    langfuse.end_trace(
        lf_trace,
        output={"answer": state.get("final_response", ""), "intent": state.get("intent")},
        metadata={"compliance_approved": state.get("compliance_approved", True)},
    )
    return _to_response(state, thread_id=thread_id)


@router.post("/report", response_model=QueryResponse)
@limiter.limit(_RATE)
async def report(
    request: Request,
    payload: ReportRequest,
    deps: GraphDependencies = Depends(get_graph_dependencies),
    langfuse: LangfuseService = Depends(get_langfuse),
    _user: str = Depends(get_current_user),
) -> QueryResponse:
    """Gera um relatório consolidado da carteira (opcionalmente por segmento)."""
    question = payload.question
    if payload.segment:
        question = f"{question} (carteira {payload.segment})"
    lf_trace = langfuse.start_trace(
        name="copilot_report",
        input={"question": question, "segment": payload.segment},
        metadata={"user": _user},
        session_id=f"report-{payload.segment or 'all'}",
        user_id=_user,
        tags=["copilot_report", get_settings().environment],
    )
    started = time.perf_counter()
    with QUERY_LATENCY.time():
        state = await run_workflow(deps, question)
    latency_seconds = time.perf_counter() - started
    QUERY_COUNTER.labels(intent=state.get("intent", "unknown")).inc()
    _emit_scores(langfuse, lf_trace, state, latency_seconds=latency_seconds)
    langfuse.end_trace(
        lf_trace,
        output={"answer": state.get("final_response", ""), "intent": state.get("intent")},
    )
    return _to_response(state)


# ─── Endpoints de aprovação HITL ────────────────────────────────────────────


def _to_approval_response(approval) -> ApprovalResponse:
    return ApprovalResponse(
        approval_id=approval.id,
        status=approval.status,
        question=approval.question,
        report=approval.report,
        intent=approval.intent,
        reviewer=approval.reviewer,
        reviewer_notes=approval.reviewer_notes,
        created_at=approval.created_at,
        reviewed_at=approval.reviewed_at,
        thread_id=approval.thread_id,
    )


@router.get("/approval/pending", response_model=list[ApprovalResponse])
@limiter.limit(_RATE)
async def list_pending_approvals(
    request: Request,
    approval_repo: ApprovalRepository = Depends(get_approval_repository),
    _user: str = Depends(get_current_user),
) -> list[ApprovalResponse]:
    """Lista todos os relatórios aguardando aprovação humana."""
    pending = await approval_repo.list_pending()
    return [_to_approval_response(a) for a in pending]


@router.get("/approval/{approval_id}", response_model=ApprovalResponse)
@limiter.limit(_RATE)
async def get_approval(
    request: Request,
    approval_id: str,
    approval_repo: ApprovalRepository = Depends(get_approval_repository),
    _user: str = Depends(get_current_user),
) -> ApprovalResponse:
    """Retorna o estado atual de uma aprovação (incluindo o relatório quando aprovado)."""
    approval = await approval_repo.get_by_id(approval_id)
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aprovação não encontrada")
    return _to_approval_response(approval)


@router.post("/approval/{approval_id}/approve", response_model=ApprovalResponse)
@limiter.limit(_RATE)
async def approve_report(
    request: Request,
    approval_id: str,
    payload: ApprovalActionRequest,
    approval_repo: ApprovalRepository = Depends(get_approval_repository),
    user: str = Depends(get_current_user),
) -> ApprovalResponse:
    """Aprova o relatório pendente e o libera para o solicitante."""
    ok = await approval_repo.approve(approval_id, reviewer=user, notes=payload.reviewer_notes)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Aprovação não encontrada ou já processada",
        )
    approval = await approval_repo.get_by_id(approval_id)
    return _to_approval_response(approval)


@router.post("/approval/{approval_id}/reject", response_model=ApprovalResponse)
@limiter.limit(_RATE)
async def reject_report(
    request: Request,
    approval_id: str,
    payload: ApprovalActionRequest,
    approval_repo: ApprovalRepository = Depends(get_approval_repository),
    user: str = Depends(get_current_user),
) -> ApprovalResponse:
    """Rejeita o relatório pendente."""
    ok = await approval_repo.reject(approval_id, reviewer=user, notes=payload.reviewer_notes)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Aprovação não encontrada ou já processada",
        )
    approval = await approval_repo.get_by_id(approval_id)
    return _to_approval_response(approval)
