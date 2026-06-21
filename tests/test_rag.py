"""Testes unitários para a ferramenta de RAG (RagTool)."""

from __future__ import annotations

import sys
from unittest.mock import MagicMock

# Mocks das dependências opcionais do RAG (importadas dinamicamente em _build_index/_rerank)
mock_langchain_postgres = MagicMock()
sys.modules["langchain_postgres"] = mock_langchain_postgres

mock_langchain_openai = MagicMock()
sys.modules["langchain_openai"] = mock_langchain_openai

mock_langchain_core_docs = MagicMock()
sys.modules.setdefault("langchain_core", MagicMock())
sys.modules["langchain_core.documents"] = mock_langchain_core_docs

mock_flashrank = MagicMock()
sys.modules["flashrank"] = mock_flashrank

import pytest  # noqa: E402

from banco_copilot.config import Settings  # noqa: E402
from banco_copilot.tools.rag_tool import RagTool, RagResult, _chunk_text  # noqa: E402


def _make_mock_doc(content: str, source: str, chunk_index: int = 0):
    doc = MagicMock()
    doc.page_content = content
    doc.metadata = {"source": source, "chunk_index": chunk_index}
    return doc


def test_chunk_text():
    """Particionamento com sobreposição."""
    text = "a" * 1000
    chunks = _chunk_text(text, chunk_size=800, overlap=100)
    assert len(chunks) == 2
    assert chunks[0] == "a" * 800
    assert chunks[1] == "a" * 300  # 1000 - (800 - 100)


def test_rag_result_fields():
    """RagResult expõe conteúdo, fonte e índice de chunk."""
    result = RagResult(content="texto", source="politica_de_credito", chunk_index=2)
    assert result.content == "texto"
    assert result.source == "politica_de_credito"
    assert result.chunk_index == 2


def test_rag_tool_lifecycle(tmp_path):
    """Inicialização, ingestão via PGVector e recuperação com RagResult."""
    mock_doc = _make_mock_doc("Política de Compliance do Banco.", "compliance", 0)
    mock_store = MagicMock()
    mock_store.similarity_search.return_value = [mock_doc]
    mock_langchain_postgres.PGVector.from_documents.return_value = mock_store

    doc_file = tmp_path / "compliance.md"
    doc_file.write_text("Política de Compliance do Banco.", encoding="utf-8")

    settings = Settings(
        openai_api_key="fake-key",
        rag_enabled=True,
        rag_docs_path=str(tmp_path),
        rag_collection="test_collection",
        rag_rerank_enabled=False,
        rag_fetch_k=4,
        rag_rerank_top_n=1,
    )

    tool = RagTool(settings)
    assert tool.enabled is True
    mock_langchain_postgres.PGVector.from_documents.assert_called_once()

    results = tool.retrieve("qual a política", k=1)

    assert len(results) == 1
    result = results[0]
    assert isinstance(result, RagResult)
    assert result.source == "compliance"
    assert result.chunk_index == 0
    assert "Compliance" in result.content


def test_rag_tool_disabled_by_config():
    """RagTool permanece desabilitado quando rag_enabled=False."""
    settings = Settings(openai_api_key="fake-key", rag_enabled=False)
    tool = RagTool(settings)
    assert tool.enabled is False
    assert tool.retrieve("pergunta") == []


def test_rag_rerank_fallback(tmp_path):
    """Quando flashrank falha, retorna top-n por score do pgvector."""
    doc1 = _make_mock_doc("Trecho A.", "normas", 0)
    doc2 = _make_mock_doc("Trecho B.", "normas", 1)

    mock_store = MagicMock()
    mock_store.similarity_search.return_value = [doc1, doc2]
    mock_langchain_postgres.PGVector.from_documents.return_value = mock_store

    # Simula falha do reranker (ex.: modelo não baixado)
    mock_flashrank.Ranker.side_effect = Exception("model unavailable")

    doc_file = tmp_path / "normas.md"
    doc_file.write_text("Normas internas do banco.", encoding="utf-8")

    settings = Settings(
        openai_api_key="fake-key",
        rag_enabled=True,
        rag_docs_path=str(tmp_path),
        rag_rerank_enabled=True,
        rag_rerank_top_n=1,
        rag_fetch_k=2,
    )
    tool = RagTool(settings)
    results = tool.retrieve("normas")

    # Fallback: retorna top-1 por ordem do pgvector
    assert len(results) == 1
    assert results[0].source == "normas"
    mock_flashrank.Ranker.side_effect = None  # reset para outros testes
