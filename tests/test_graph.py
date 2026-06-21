"""Testes de integração do workflow (LangGraph) ponta a ponta com fakes."""

from __future__ import annotations

import pytest

from banco_copilot.graph.workflow import run_workflow

pytestmark = pytest.mark.asyncio


async def test_workflow_credit_exposure_end_to_end(graph_deps):
    state = await run_workflow(graph_deps, "Quais clientes têm exposição acima de R$ 1 milhão?")

    assert state["intent"] == "credit_exposure"
    assert state["agent"] == "sql"
    assert "GetCreditExposure" in state["selected_skills"]
    assert state["retrieved_data"]["GetCreditExposure"]["count"] == 2
    assert state["final_response"]  # resposta não-vazia
    assert state["compliance_approved"] is True
    # O trace deve registrar todas as etapas do workflow.
    assert any(t.startswith("intent:") for t in state["trace"])
    assert "validate" in state["trace"]


async def test_workflow_portfolio_risk_computes_metrics(graph_deps):
    state = await run_workflow(graph_deps, "Quais operações apresentam maior risco atualmente?")
    assert state["intent"] == "portfolio_risk"
    assert "risk_assessment" in state
    assert state["risk_assessment"]["metrics"]["customers_analyzed"] == 2


async def test_workflow_board_report(graph_deps):
    state = await run_workflow(graph_deps, "Crie um relatório consolidado da carteira de crédito.")
    assert state["intent"] == "board_report"
    assert state["agent"] == "report"
    assert state["final_response"]


async def test_workflow_policy_question_uses_mcp(graph_deps):
    state = await run_workflow(graph_deps, "O que diz o manual de compliance sobre dados?")
    assert state["intent"] == "policy_question"
    assert state["agent"] == "mcp"
    assert "mcp" in state["retrieved_data"]
    assert state["retrieved_data"]["mcp"]["portfolio_summary"]["source"] == "mcp:get_portfolio_summary"
