"""Testes de integração para a memória conversacional persistente (thread_id)."""

from __future__ import annotations

import pytest
from langgraph.checkpoint.memory import MemorySaver

from banco_copilot.graph.workflow import run_workflow


@pytest.mark.asyncio
async def test_workflow_memory_saver(graph_deps):
    """Verifica se o histórico de conversas é mantido no mesmo thread e isolado entre threads."""
    # Injeta o checkpointer de memória de teste
    graph_deps.checkpointer = MemorySaver()

    # Primeira pergunta no thread A
    state1 = await run_workflow(graph_deps, "Qual a exposição da carteira agro?", thread_id="thread-a")
    assert "history" in state1
    assert len(state1["history"]) == 2
    assert state1["history"][0]["role"] == "user"
    assert state1["history"][0]["content"] == "Qual a exposição da carteira agro?"
    assert state1["history"][1]["role"] == "assistant"
    # O trace deve ter passado pelo intent e nodes corretos
    assert "validate" in state1["trace"]

    # Segunda pergunta no mesmo thread A
    state2 = await run_workflow(graph_deps, "E quais estão inadimplentes?", thread_id="thread-a")
    # O histórico deve conter a primeira interação (user + assistant) e a segunda (user + assistant)
    assert "history" in state2
    assert len(state2["history"]) == 4
    assert state2["history"][2]["role"] == "user"
    assert state2["history"][2]["content"] == "E quais estão inadimplentes?"

    # Pergunta em um thread B diferente
    state3 = await run_workflow(graph_deps, "Exposição acima de 1 milhão?", thread_id="thread-b")
    # O thread B deve ter histórico novo (apenas 2 mensagens)
    assert "history" in state3
    assert len(state3["history"]) == 2
    assert state3["history"][0]["content"] == "Exposição acima de 1 milhão?"
