"""Testes para os serviços de LLM e observabilidade do Banco Copilot."""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch

from banco_copilot.config import Settings
from banco_copilot.services.llm_service import LLMService, LLMUnavailableError
from banco_copilot.services.langfuse_service import LangfuseService


def test_llm_service_unavailable():
    """Verifica comportamento do LLMService quando o LLM está inativo/desconfigurado."""
    settings = Settings(openai_api_key=None, llm_enabled=False)
    srv = LLMService(settings)
    assert srv.active is False
    with pytest.raises(LLMUnavailableError):
        srv.complete("sys", "user")


@patch("langchain_openai.ChatOpenAI")
def test_llm_service_success(mock_chat_class):
    """Verifica chamada com sucesso do modelo primário."""
    mock_primary = MagicMock()
    mock_fallback = MagicMock()
    mock_chat_class.side_effect = [mock_primary, mock_fallback]

    settings = Settings(openai_api_key="fake-key", llm_enabled=True)
    srv = LLMService(settings)
    assert srv.active is True

    mock_primary.invoke.return_value = MagicMock(content="Primary response")

    res = srv.complete("sys", "user")
    assert res == "Primary response"
    mock_primary.invoke.assert_called_once()
    mock_fallback.invoke.assert_not_called()


@patch("langchain_openai.ChatOpenAI")
def test_llm_service_fallback(mock_chat_class):
    """Verifica se o serviço realiza as 3 tentativas e faz o fallback ao falhar."""
    mock_primary = MagicMock()
    mock_fallback = MagicMock()
    mock_chat_class.side_effect = [mock_primary, mock_fallback]

    settings = Settings(openai_api_key="fake-key", llm_enabled=True)
    srv = LLMService(settings)

    mock_primary.invoke.side_effect = Exception("Primary error")
    mock_fallback.invoke.return_value = MagicMock(content="Fallback response")

    res = srv.complete("sys", "user")
    assert res == "Fallback response"
    # Tenacity deve tentar 3 vezes antes de subir a exceção e ir para o fallback
    assert mock_primary.invoke.call_count == 3
    mock_fallback.invoke.assert_called_once()


def test_langfuse_service_disabled():
    """Verifica comportamento do LangfuseService quando desabilitado."""
    settings = Settings(
        langfuse_public_key=None,
        langfuse_secret_key=None,
    )
    srv = LangfuseService(settings)
    assert srv.enabled is False
    assert srv.callback_handler() is None
    # start_trace vira no-op (None) e score(None, ...) não deve falhar
    assert srv.start_trace("copilot_query", input={"q": "oi"}, session_id="t1", user_id="u") is None
    srv.score(None, name="latency_seconds", value=1.0, data_type="NUMERIC")
    # flush não deve falhar
    srv.flush()


@patch.object(LangfuseService, "_build_handler", return_value=MagicMock())
@patch("langfuse.Langfuse")
def test_langfuse_service_enabled(mock_langfuse_class, _mock_build_handler):
    """Verifica inicialização do LangfuseService quando ativo (client + handler)."""
    mock_client = MagicMock()
    mock_langfuse_class.return_value = mock_client

    settings = Settings(
        langfuse_public_key="pk",
        langfuse_secret_key="sk",
        langfuse_host="http://localhost:3000",
    )
    srv = LangfuseService(settings)
    assert srv.enabled is True
    assert srv.callback_handler() is not None

    srv.flush()
    mock_client.flush.assert_called_once()


@patch.object(LangfuseService, "_build_handler", side_effect=ImportError("langchain.callbacks gone"))
@patch("langfuse.Langfuse")
def test_langfuse_tracing_survives_handler_failure(mock_langfuse_class, _mock_build_handler):
    """Mesmo que o callback handler não possa ser construído, o tracing (client) segue ativo."""
    mock_client = MagicMock()
    mock_langfuse_class.return_value = mock_client

    settings = Settings(
        langfuse_public_key="pk",
        langfuse_secret_key="sk",
        langfuse_host="http://localhost:3000",
    )
    srv = LangfuseService(settings)
    assert srv.enabled is True  # client vivo → traces funcionam
    assert srv.callback_handler() is None  # handler indisponível, mas não derruba o client

    trace = srv.start_trace("copilot_query", input={"q": "oi"})
    assert trace is not None
    mock_client.trace.assert_called_once()


@patch("langfuse.Langfuse")
def test_langfuse_callback_handler_builds_with_langchain_v1(mock_langfuse_class):
    """O CallbackHandler v2 deve carregar sob LangChain 1.x via o shim de compatibilidade.

    Sem mockar ``_build_handler``: exercita o import real do handler do Langfuse, que importa
    de ``langchain.callbacks``/``langchain.schema`` (removidos no LangChain 1.x).
    """
    from langchain_core.callbacks.base import BaseCallbackHandler

    mock_langfuse_class.return_value = MagicMock()
    settings = Settings(
        langfuse_public_key="pk",
        langfuse_secret_key="sk",
        langfuse_host="http://localhost:3000",
    )
    srv = LangfuseService(settings)
    handler = srv.callback_handler()
    assert handler is not None
    assert isinstance(handler, BaseCallbackHandler)


@patch.object(LangfuseService, "_build_handler", return_value=MagicMock())
@patch("langfuse.Langfuse")
def test_langfuse_start_trace_enriches_session_and_scores(mock_langfuse_class, _mock_build_handler):
    """start_trace repassa session_id/user_id/tags e score() atacha o score à trace."""
    mock_client = MagicMock()
    mock_trace = MagicMock()
    mock_client.trace.return_value = mock_trace
    mock_langfuse_class.return_value = mock_client

    settings = Settings(
        langfuse_public_key="pk",
        langfuse_secret_key="sk",
        langfuse_host="http://localhost:3000",
    )
    srv = LangfuseService(settings)

    trace = srv.start_trace(
        "copilot_query",
        input={"q": "oi"},
        session_id="thread-42",
        user_id="analista",
        tags=["copilot_query", "local"],
    )
    assert trace is mock_trace
    _, kwargs = mock_client.trace.call_args
    assert kwargs["session_id"] == "thread-42"
    assert kwargs["user_id"] == "analista"
    assert kwargs["tags"] == ["copilot_query", "local"]

    srv.score(trace, name="intent", value="credit", data_type="CATEGORICAL")
    mock_trace.score.assert_called_once_with(
        name="intent", value="credit", data_type="CATEGORICAL", comment=None
    )


@patch("langchain_ollama.ChatOllama")
@patch("langchain_openai.ChatOpenAI")
def test_llm_service_ollama_success(mock_openai_class, mock_ollama_class):
    """Verifica se o serviço roteia com sucesso para o Ollama local quando a chave é 'intent'."""
    mock_openai = MagicMock()
    mock_openai_class.return_value = mock_openai
    mock_ollama = MagicMock()
    mock_ollama_class.return_value = mock_ollama

    settings = Settings(
        openai_api_key="fake-key",
        llm_enabled=True,
        ollama_enabled=True,
        llm_routing_intent="ollama",
    )
    srv = LLMService(settings)
    assert srv.active is True

    mock_ollama.invoke.return_value = MagicMock(content="Ollama intent response")

    res = srv.complete("sys", "user", service_type="intent")
    assert res == "Ollama intent response"
    mock_ollama.invoke.assert_called_once()
    mock_openai.invoke.assert_not_called()


@patch("langchain_ollama.ChatOllama")
@patch("langchain_openai.ChatOpenAI")
def test_llm_service_ollama_fails_fallback_to_openai(mock_openai_class, mock_ollama_class):
    """Verifica se o serviço cai para a OpenAI caso o Ollama falhe com erro (ex: fora do ar)."""
    mock_openai = MagicMock()
    mock_openai_class.side_effect = [mock_openai, MagicMock()]
    mock_openai_class.return_value = mock_openai
    mock_ollama = MagicMock()
    mock_ollama_class.return_value = mock_ollama

    settings = Settings(
        openai_api_key="fake-key",
        llm_enabled=True,
        ollama_enabled=True,
        llm_routing_intent="ollama",
    )
    srv = LLMService(settings)

    # Simula erro de conexão local no Ollama
    mock_ollama.invoke.side_effect = Exception("Ollama is not running")
    mock_openai.invoke.return_value = MagicMock(content="OpenAI fallback response")

    res = srv.complete("sys", "user", service_type="intent")
    assert res == "OpenAI fallback response"
    # Tenacity deve tentar 3 vezes no Ollama antes de disparar o except interno
    assert mock_ollama.invoke.call_count == 3
    mock_openai.invoke.assert_called_once()

