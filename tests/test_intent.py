"""Testes da heurística de detecção de intenção (fallback sem LLM)."""

from __future__ import annotations

import pytest

from banco_copilot.domain.enums import Intent
from banco_copilot.graph.nodes.intent import _extract_amount, _heuristic_intent


@pytest.mark.parametrize(
    "question,expected",
    [
        ("Quais clientes possuem exposição acima de R$ 1 milhão?", Intent.CREDIT_EXPOSURE),
        ("Liste os clientes inadimplentes há mais de 90 dias.", Intent.OVERDUE_CUSTOMERS),
        ("Quais operações apresentam maior risco atualmente?", Intent.PORTFOLIO_RISK),
        ("Crie um relatório consolidado da carteira de crédito.", Intent.BOARD_REPORT),
        ("Monte um resumo executivo da carteira agro.", Intent.EXECUTIVE_SUMMARY),
        ("O que diz a política de crédito sobre garantias?", Intent.POLICY_QUESTION),
    ],
)
def test_heuristic_intent_classification(question, expected):
    result = _heuristic_intent(question)
    assert result["intent"] == expected.value


def test_extract_amount_handles_millions():
    assert _extract_amount("acima de R$ 1 milhão") == 1_000_000
    assert _extract_amount("2,5 milhões") == 2_500_000


def test_extract_segment_detected():
    result = _heuristic_intent("resumo executivo da carteira agro")
    assert result["parameters"]["segment"] == "agro"
