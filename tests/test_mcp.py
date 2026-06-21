"""Testes da integração MCP: fachada in-process, agente, roteamento e servidor."""

from __future__ import annotations

import pytest

from banco_copilot.agents.mcp_agent import McpAgent
from banco_copilot.agents.supervisor_agent import SupervisorAgent
from banco_copilot.domain.enums import Intent
from banco_copilot.graph.nodes.intent import _extract_customer_id, _heuristic_intent
from banco_copilot.tools.mcp_tool import McpTool


@pytest.fixture
def mcp_tool(skill_ctx) -> McpTool:
    return McpTool(skill_ctx.customers, skill_ctx.credit, skill_ctx.risk)


class _DisabledRag:
    enabled = False


# ─── Fachada in-process (espelha as 5 tools do servidor) ──────────────────────────


async def test_get_customer_profile_returns_profile(mcp_tool):
    profile = await mcp_tool.get_customer_profile(1)
    assert profile["name"] == "Agro Vale Cooperativa"
    assert profile["source"] == "mcp:get_customer_profile"


async def test_get_customer_profile_not_found(mcp_tool):
    profile = await mcp_tool.get_customer_profile(999)
    assert profile["error"] == "not_found"
    assert profile["source"] == "mcp:get_customer_profile"


async def test_get_credit_limit_aggregates_balance(mcp_tool):
    limit = await mcp_tool.get_credit_limit(1)
    assert limit["outstanding_balance"] == 1_850_000.0
    assert limit["operations"] == 1
    assert limit["source"] == "mcp:get_credit_limit"


async def test_get_contracts_lists_operations(mcp_tool):
    contracts = await mcp_tool.get_contracts(1)
    assert len(contracts["contracts"]) == 1
    assert contracts["source"] == "mcp:get_contracts"


async def test_get_risk_score_returns_rating(mcp_tool):
    risk = await mcp_tool.get_risk_score(1)
    assert risk["rating"] == "A"
    assert risk["source"] == "mcp:get_risk_score"


async def test_get_risk_score_not_found(mcp_tool):
    risk = await mcp_tool.get_risk_score(999)
    assert risk["error"] == "not_found"


async def test_get_portfolio_summary_unchanged(mcp_tool):
    summary = await mcp_tool.get_portfolio_summary("agro")
    assert summary["source"] == "mcp:get_portfolio_summary"
    assert summary["customers_analyzed"] == 2


# ─── McpAgent: seleção de ferramenta por parâmetros ───────────────────────────────


async def test_mcp_agent_builds_customer_dossier(mcp_tool):
    result = await McpAgent().run("perfil do cliente 1", {"customer_id": 1}, mcp_tool, _DisabledRag())
    dossier = result["customer_dossier"]
    assert set(dossier) == {"profile", "credit_limit", "contracts", "risk_score"}
    assert dossier["profile"]["name"] == "Agro Vale Cooperativa"
    assert "portfolio_summary" not in result


async def test_mcp_agent_falls_back_to_portfolio_summary(mcp_tool):
    result = await McpAgent().run("o que diz a política?", {}, mcp_tool, _DisabledRag())
    assert result["portfolio_summary"]["source"] == "mcp:get_portfolio_summary"
    assert "customer_dossier" not in result


# ─── Roteamento e extração de customer_id ─────────────────────────────────────────


def test_supervisor_routes_customer_profile_to_mcp():
    assert SupervisorAgent().route(Intent.CUSTOMER_PROFILE.value).agent == "mcp"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Mostre o perfil do cliente 12", 12),
        ("dados do cliente nº 7", 7),
        ("cliente id 3", 3),
        ("Quais clientes têm exposição alta?", None),
    ],
)
def test_extract_customer_id(text, expected):
    assert _extract_customer_id(text) == expected


def test_heuristic_intent_detects_customer_profile():
    result = _heuristic_intent("Mostre o perfil do cliente 1")
    assert result["intent"] == Intent.CUSTOMER_PROFILE.value
    assert result["parameters"]["customer_id"] == 1


# ─── Servidor MCP (protocolo) — gated na presença do pacote `mcp` ─────────────────


def test_mcp_server_registers_five_tools():
    pytest.importorskip("mcp")
    from banco_copilot.mcp.server import build_server

    server = build_server()
    tool_names = {t.name for t in server._tool_manager.list_tools()}
    assert tool_names == {
        "get_customer_profile",
        "get_credit_limit",
        "get_contracts",
        "get_risk_score",
        "get_portfolio_summary",
    }
