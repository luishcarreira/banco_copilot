"""Testes do background worker do Banco Copilot."""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock

from banco_copilot.worker import run_once


@pytest.mark.asyncio
async def test_worker_run_once(db_session):
    """Verifica se o ciclo único do worker calcula e retorna as métricas corretas."""
    # Mock do Database para retornar a sessão SQLite em memória de teste.
    mock_db = MagicMock()

    async def mock_session_gen():
        yield db_session

    mock_db.session = mock_session_gen

    # Mock do serviço de LLM
    mock_llm = MagicMock()
    mock_llm.active = False

    metrics = await run_once(mock_db, mock_llm)
    assert metrics is not None
    assert "customers_analyzed" in metrics
    assert metrics["customers_analyzed"] == 2
    assert "expected_loss" in metrics
