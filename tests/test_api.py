"""Testes da API (FastAPI TestClient) com dependências sobrescritas por fakes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from banco_copilot.api.deps import get_customer_repository, get_graph_dependencies, get_langfuse
from banco_copilot.main import create_app
from banco_copilot.services.langfuse_service import LangfuseService
from tests.conftest import FakeCustomerRepository


class _NoopLangfuse:
    """LangfuseService desabilitado para testes."""
    enabled = False
    def start_trace(self, *a, **kw): return None
    def end_trace(self, *a, **kw): pass
    def score(self, *a, **kw): pass
    def callback_handler(self): return None
    def flush(self): pass


@pytest.fixture
def client(graph_deps):
    """TestClient com get_graph_dependencies / get_customer_repository sobrescritos."""
    app = create_app()
    app.dependency_overrides[get_graph_dependencies] = lambda: graph_deps
    app.dependency_overrides[get_customer_repository] = FakeCustomerRepository
    app.dependency_overrides[get_langfuse] = lambda: _NoopLangfuse()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _token(client: TestClient) -> str:
    resp = client.post("/auth/token", data={"username": "analista", "password": "copilot123"})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "redis_active" in body
    assert "llm_active" in body
    assert "rag_enabled" in body


def test_metrics_endpoint_exposes_prometheus(client):
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert "copilot_queries_total" in resp.text or "python_info" in resp.text


def test_customers_requires_auth(client):
    resp = client.get("/customers")
    assert resp.status_code == 401


def test_customers_with_token(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    resp = client.get("/customers", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_auth_rejects_bad_credentials(client):
    resp = client.post("/auth/token", data={"username": "x", "password": "y"})
    assert resp.status_code == 401


def test_auth_second_demo_user(client):
    """O segundo usuário demo autentica e seu username vira o sub do JWT (user_id Langfuse)."""
    resp = client.post("/auth/token", data={"username": "gerente", "password": "copilot123"})
    assert resp.status_code == 200
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    assert client.get("/customers", headers=headers).status_code == 200


def test_copilot_query_end_to_end(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    resp = client.post(
        "/copilot/query",
        headers=headers,
        json={"question": "Quais clientes têm exposição acima de R$ 1 milhão?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == "credit_exposure"
    assert body["answer"]
    assert body["compliance_approved"] is True


def test_copilot_report(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    resp = client.post("/copilot/report", headers=headers, json={"segment": "agro"})
    assert resp.status_code == 200
    assert resp.json()["answer"]


def test_customer_detail_valid(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    resp = client.get("/customers/1", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["name"] == "Agro Vale Cooperativa"


def test_customer_detail_not_found(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    resp = client.get("/customers/999", headers=headers)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Cliente não encontrado"


def test_invalid_token_rejected(client):
    headers = {"Authorization": "Bearer invalidtokenhere"}
    resp = client.get("/customers", headers=headers)
    assert resp.status_code == 401

