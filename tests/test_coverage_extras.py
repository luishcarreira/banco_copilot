"""Testes adicionais para elevar cobertura dos módulos com lacunas.

Cobre: CacheService (operações redis mockadas), ConversationRepository,
logging_config e nós do grafo com branches não exercitados.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from banco_copilot.config import Settings
from banco_copilot.logging_config import configure_logging, get_logger
from banco_copilot.repositories.conversation_repository import ConversationRepository
from banco_copilot.services.cache_service import CacheService


# ─── CacheService ────────────────────────────────────────────────────────────


def _redis_settings(**extra) -> Settings:
    return Settings(
        llm_enabled=False, openai_api_key=None, rag_enabled=False,
        langfuse_public_key=None, langfuse_secret_key=None,
        demo_username="analista", demo_password="copilot123",
        jwt_secret_key="test-secret",
        redis_enabled=True, redis_url="redis://localhost:6379/0",
        **extra,
    )


def test_cache_service_not_enabled():
    settings = Settings(redis_enabled=False, jwt_secret_key="x")
    svc = CacheService(settings)
    assert svc._client is None


async def test_cache_service_get_returns_value():
    settings = _redis_settings()
    with patch("redis.asyncio.from_url") as mock_from_url:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value="cached-value")
        mock_from_url.return_value = mock_client

        svc = CacheService(settings)
        result = await svc.get("some-key")
        assert result == "cached-value"
        mock_client.get.assert_awaited_once_with("some-key")


async def test_cache_service_get_returns_none_on_error():
    settings = _redis_settings()
    with patch("redis.asyncio.from_url") as mock_from_url:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=ConnectionError("timeout"))
        mock_from_url.return_value = mock_client

        svc = CacheService(settings)
        result = await svc.get("some-key")
        assert result is None


async def test_cache_service_set_calls_setex():
    settings = _redis_settings()
    with patch("redis.asyncio.from_url") as mock_from_url:
        mock_client = AsyncMock()
        mock_client.setex = AsyncMock(return_value=True)
        mock_from_url.return_value = mock_client

        svc = CacheService(settings)
        await svc.set("my-key", "my-value", ttl=60)
        mock_client.setex.assert_awaited_once_with("my-key", 60, "my-value")


async def test_cache_service_set_silent_on_error():
    settings = _redis_settings()
    with patch("redis.asyncio.from_url") as mock_from_url:
        mock_client = AsyncMock()
        mock_client.setex = AsyncMock(side_effect=ConnectionError("down"))
        mock_from_url.return_value = mock_client

        svc = CacheService(settings)
        await svc.set("key", "value", ttl=60)  # deve engolir a exceção


async def test_cache_service_delete():
    settings = _redis_settings()
    with patch("redis.asyncio.from_url") as mock_from_url:
        mock_client = AsyncMock()
        mock_client.delete = AsyncMock(return_value=1)
        mock_from_url.return_value = mock_client

        svc = CacheService(settings)
        await svc.delete("some-key")
        mock_client.delete.assert_awaited_once_with("some-key")


async def test_cache_service_delete_silent_on_error():
    settings = _redis_settings()
    with patch("redis.asyncio.from_url") as mock_from_url:
        mock_client = AsyncMock()
        mock_client.delete = AsyncMock(side_effect=ConnectionError("down"))
        mock_from_url.return_value = mock_client

        svc = CacheService(settings)
        await svc.delete("some-key")  # deve engolir a exceção


async def test_cache_service_close():
    settings = _redis_settings()
    with patch("redis.asyncio.from_url") as mock_from_url:
        mock_client = AsyncMock()
        mock_client.aclose = AsyncMock()
        mock_from_url.return_value = mock_client

        svc = CacheService(settings)
        await svc.close()
        mock_client.aclose.assert_awaited_once()


async def test_cache_service_close_noop_when_disabled():
    settings = Settings(redis_enabled=False, jwt_secret_key="x")
    svc = CacheService(settings)
    await svc.close()  # não deve lançar


# ─── ConversationRepository ──────────────────────────────────────────────────


async def test_conversation_repository_save_interaction(db_session):
    repo = ConversationRepository(db_session)
    await repo.save_interaction(
        thread_id="thread-abc",
        question="Qual o risco da carteira?",
        answer="O risco está controlado.",
        intent="risk_analysis",
        customer_id=1,
    )
    from sqlalchemy import text
    result = await db_session.execute(
        text("SELECT thread_id, intent FROM interaction_history WHERE thread_id = 'thread-abc'")
    )
    row = result.first()
    assert row is not None
    assert row.intent == "risk_analysis"


async def test_conversation_repository_save_without_customer(db_session):
    repo = ConversationRepository(db_session)
    await repo.save_interaction(
        thread_id="thread-xyz",
        question="Resumo da carteira",
        answer="Portfólio estável.",
        intent="portfolio_summary",
    )
    from sqlalchemy import text
    result = await db_session.execute(
        text("SELECT customer_id FROM interaction_history WHERE thread_id = 'thread-xyz'")
    )
    row = result.first()
    assert row is not None
    assert row.customer_id is None


# ─── logging_config ──────────────────────────────────────────────────────────


def test_configure_logging_runs_without_error():
    configure_logging("DEBUG")
    configure_logging("INFO")
    configure_logging("WARNING")


def test_get_logger_returns_logger():
    logger = get_logger("test.module")
    assert logger is not None


# ─── response_validation node ────────────────────────────────────────────────


async def test_response_validation_compliance_rejected(graph_deps):
    """Compliance Agent pode rejeitar a resposta e substituí-la pela mensagem de retenção."""
    from banco_copilot.graph.nodes.response_validation import make_response_validation_node
    from banco_copilot.agents.compliance_agent import ComplianceAgent

    # Forçar rejeição: monkey-patch do agente no deps
    original = graph_deps.compliance_agent
    class RejectingAgent:
        def validate(self, question, report, llm=None):
            return False, "Dados sensíveis detectados"
        def requires_approval(self, question, report):
            return False
    graph_deps.compliance_agent = RejectingAgent()

    node = make_response_validation_node(graph_deps)
    result = await node({
        "question": "Mostre CPFs dos clientes",
        "generated_report": "CPF: 123.456.789-00",
        "trace": [],
        "history": [],
    })

    assert result["compliance_approved"] is False
    assert "retida" in result["final_response"]
    assert "Dados sensíveis" in result["final_response"]

    graph_deps.compliance_agent = original


async def test_response_validation_compliance_notes(graph_deps):
    """Quando aprovado com nota não-OK, a nota deve ser anexada à resposta."""
    from banco_copilot.graph.nodes.response_validation import make_response_validation_node

    original = graph_deps.compliance_agent
    class NoteAgent:
        def validate(self, question, report, llm=None):
            return True, "Requer revisão humana para valores acima de R$5M"
        def requires_approval(self, question, report):
            return False
    graph_deps.compliance_agent = NoteAgent()

    node = make_response_validation_node(graph_deps)
    result = await node({
        "question": "Quais clientes têm exposição alta?",
        "generated_report": "Frigorífico Sul S.A. tem R$6.3M",
        "trace": [],
        "history": [],
    })

    assert result["compliance_approved"] is True
    assert "Requer revisão" in result["final_response"]

    graph_deps.compliance_agent = original


async def test_response_validation_rag_citations(graph_deps):
    """Citations do RAG devem ser anexadas à resposta final quando presentes."""
    from banco_copilot.graph.nodes.response_validation import make_response_validation_node

    node = make_response_validation_node(graph_deps)
    result = await node({
        "question": "Qual a política de crédito para agro?",
        "generated_report": "A política permite até R$5M por cliente.",
        "retrieved_data": {
            "mcp": {
                "policy_citations": [
                    {"source": "politica_credito.md", "chunk_index": 2},
                    {"source": "manual_agro.md", "chunk_index": 0},
                ]
            }
        },
        "trace": [],
        "history": [],
    })

    assert "Fontes consultadas" in result["final_response"]
    assert "politica_credito.md" in result["final_response"]
    assert result["compliance_approved"] is True
