"""Testes do fluxo Human-in-the-Loop (HITL) para aprovação de relatórios críticos."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from banco_copilot.agents.compliance_agent import ComplianceAgent
from banco_copilot.api.deps import get_approval_repository, get_graph_dependencies, get_langfuse
from banco_copilot.main import create_app
from banco_copilot.repositories.approval_repository import ApprovalRepository
from tests.conftest import FakeApprovalRepository, FakeCustomerRepository


# ─── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture
def fake_approval_repo() -> FakeApprovalRepository:
    return FakeApprovalRepository()


class _NoopLangfuse:
    enabled = False
    def start_trace(self, *a, **kw): return None
    def end_trace(self, *a, **kw): pass
    def score(self, *a, **kw): pass
    def callback_handler(self): return None
    def flush(self): pass


@pytest.fixture
def client_hitl(graph_deps, fake_approval_repo):
    """TestClient com approval_repo compartilhado entre query e endpoints de aprovação."""
    graph_deps.approval_repo = fake_approval_repo

    app = create_app()
    app.dependency_overrides[get_graph_dependencies] = lambda: graph_deps
    app.dependency_overrides[get_approval_repository] = lambda: fake_approval_repo
    app.dependency_overrides[get_graph_dependencies.__class__] = lambda: graph_deps
    app.dependency_overrides[get_langfuse] = lambda: _NoopLangfuse()
    # override customer repo used by /customers endpoint
    from banco_copilot.api.deps import get_customer_repository
    app.dependency_overrides[get_customer_repository] = FakeCustomerRepository

    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _token(client: TestClient) -> str:
    resp = client.post("/auth/token", data={"username": "analista", "password": "copilot123"})
    return resp.json()["access_token"]


# ─── ComplianceAgent.requires_approval ───────────────────────────────────────


def test_requires_approval_triggers_on_decision_terms():
    agent = ComplianceAgent()
    assert agent.requires_approval("aprovar crédito para cliente", "") is True
    assert agent.requires_approval("", "negar crédito ao solicitante") is True
    assert agent.requires_approval("conceder limite de R$1M", "") is True
    assert agent.requires_approval("rejeitar proposta de financiamento", "") is True


def test_requires_approval_false_for_normal_queries():
    agent = ComplianceAgent()
    assert agent.requires_approval("Quais clientes têm exposição acima de R$1M?", "") is False
    assert agent.requires_approval("", "A carteira agro tem 12 clientes.") is False
    assert agent.requires_approval("Liste inadimplentes", "Nenhum inadimplente.") is False


# ─── ApprovalRepository ──────────────────────────────────────────────────────


async def test_approval_repo_create_and_get(db_session):
    repo = ApprovalRepository(db_session)
    approval_id = await repo.create_pending(
        thread_id="t-abc", question="Aprovar crédito?",
        report="Relatório completo aqui.", intent="credit_decision",
    )
    assert approval_id

    approval = await repo.get_by_id(approval_id)
    assert approval is not None
    assert approval.status.value == "pending"
    assert approval.question == "Aprovar crédito?"
    assert approval.report == "Relatório completo aqui."
    assert approval.reviewer is None


async def test_approval_repo_approve(db_session):
    repo = ApprovalRepository(db_session)
    aid = await repo.create_pending("t-1", "Q", "R", "credit_decision")

    ok = await repo.approve(aid, reviewer="supervisor", notes="Aprovado após revisão")
    assert ok is True

    approval = await repo.get_by_id(aid)
    assert approval.status.value == "approved"
    assert approval.reviewer == "supervisor"
    assert approval.reviewer_notes == "Aprovado após revisão"
    assert approval.reviewed_at is not None


async def test_approval_repo_reject(db_session):
    repo = ApprovalRepository(db_session)
    aid = await repo.create_pending("t-2", "Q", "R", "credit_decision")

    ok = await repo.reject(aid, reviewer="supervisor", notes="Risco elevado")
    assert ok is True

    approval = await repo.get_by_id(aid)
    assert approval.status.value == "rejected"
    assert approval.reviewer_notes == "Risco elevado"


async def test_approval_repo_approve_already_processed(db_session):
    repo = ApprovalRepository(db_session)
    aid = await repo.create_pending("t-3", "Q", "R", "credit_decision")
    await repo.approve(aid, reviewer="sup")

    # Segunda aprovação deve retornar False
    ok = await repo.approve(aid, reviewer="sup2")
    assert ok is False


async def test_approval_repo_list_pending(db_session):
    repo = ApprovalRepository(db_session)
    await repo.create_pending("t-a", "Q1", "R1", "credit_decision")
    aid2 = await repo.create_pending("t-b", "Q2", "R2", "credit_decision")
    await repo.approve(aid2, reviewer="sup")

    pending = await repo.list_pending()
    assert len(pending) == 1
    assert pending[0].question == "Q1"


async def test_approval_repo_get_nonexistent(db_session):
    repo = ApprovalRepository(db_session)
    result = await repo.get_by_id("nonexistent-id")
    assert result is None


# ─── Fluxo end-to-end via API ────────────────────────────────────────────────


def test_query_triggers_hitl_for_credit_decision(client_hitl):
    """Perguntas sobre decisão de crédito devem retornar pending_approval=True."""
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}
    resp = client_hitl.post(
        "/copilot/query",
        headers=headers,
        json={"question": "Aprovar crédito para Agro Vale Cooperativa"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["pending_approval"] is True
    assert body["approval_id"] is not None
    assert "aprovação" in body["answer"].lower()


def test_query_no_hitl_for_normal_questions(client_hitl):
    """Perguntas analíticas normais NÃO devem acionar HITL."""
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}
    resp = client_hitl.post(
        "/copilot/query",
        headers=headers,
        json={"question": "Quais clientes têm exposição acima de R$ 1 milhão?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["pending_approval"] is False
    assert body["approval_id"] is None


def test_list_pending_approvals(client_hitl):
    """Após uma query com HITL, o endpoint de listagem deve retornar o item pendente."""
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}

    # Cria uma aprovação pendente
    client_hitl.post(
        "/copilot/query", headers=headers,
        json={"question": "Conceder limite de R$10M para cliente X"},
    )

    resp = client_hitl.get("/copilot/approval/pending", headers=headers)
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    assert items[0]["status"] == "pending"


def test_get_approval_by_id(client_hitl):
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}

    query_resp = client_hitl.post(
        "/copilot/query", headers=headers,
        json={"question": "Negar crédito ao cliente de alto risco"},
    )
    approval_id = query_resp.json()["approval_id"]

    resp = client_hitl.get(f"/copilot/approval/{approval_id}", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["approval_id"] == approval_id
    assert body["status"] == "pending"
    assert body["report"]  # relatório está disponível para revisão


def test_approve_report(client_hitl):
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}

    query_resp = client_hitl.post(
        "/copilot/query", headers=headers,
        json={"question": "Aprovar crédito para cooperativa agro"},
    )
    approval_id = query_resp.json()["approval_id"]

    resp = client_hitl.post(
        f"/copilot/approval/{approval_id}/approve",
        headers=headers,
        json={"reviewer_notes": "Documentação completa, risco aceitável."},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "approved"
    assert body["reviewer"] == "analista"
    assert body["reviewer_notes"] == "Documentação completa, risco aceitável."


def test_reject_report(client_hitl):
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}

    query_resp = client_hitl.post(
        "/copilot/query", headers=headers,
        json={"question": "Conceder limite adicional para empresa inadimplente"},
    )
    approval_id = query_resp.json()["approval_id"]

    resp = client_hitl.post(
        f"/copilot/approval/{approval_id}/reject",
        headers=headers,
        json={"reviewer_notes": "Cliente com histórico de inadimplência recente."},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "rejected"
    assert "inadimplência" in body["reviewer_notes"]


def test_approve_nonexistent_returns_409(client_hitl):
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}
    resp = client_hitl.post(
        "/copilot/approval/nonexistent-id/approve",
        headers=headers,
        json={},
    )
    assert resp.status_code == 409


def test_get_nonexistent_approval_returns_404(client_hitl):
    headers = {"Authorization": f"Bearer {_token(client_hitl)}"}
    resp = client_hitl.get("/copilot/approval/nonexistent-id", headers=headers)
    assert resp.status_code == 404


def test_approval_requires_auth(client_hitl):
    resp = client_hitl.get("/copilot/approval/pending")
    assert resp.status_code == 401
