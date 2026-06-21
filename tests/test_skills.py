"""Testes das skills reutilizáveis."""

from __future__ import annotations

import pytest

from banco_copilot.skills.credit_skill import GetCreditExposure, GetOverdueCustomers
from banco_copilot.skills.customer_skill import GetCustomerData
from banco_copilot.skills.report_skill import GenerateExecutiveSummary
from banco_copilot.skills.risk_skill import CalculatePortfolioRisk

pytestmark = pytest.mark.asyncio


async def test_get_credit_exposure_filters_by_threshold(skill_ctx):
    result = await GetCreditExposure().run(skill_ctx, threshold=3_000_000)
    assert result["count"] == 1
    assert result["customers"][0]["customer_name"] == "Frigorífico Sul S.A."


async def test_get_credit_exposure_returns_all_above_one_million(skill_ctx):
    result = await GetCreditExposure().run(skill_ctx, threshold=1_000_000)
    assert result["count"] == 2


async def test_get_overdue_customers_min_days(skill_ctx):
    result = await GetOverdueCustomers().run(skill_ctx, min_days=90)
    assert result["count"] == 1
    assert result["customers"][0]["max_days_overdue"] >= 90


async def test_calculate_portfolio_risk_expected_loss(skill_ctx):
    result = await CalculatePortfolioRisk().run(skill_ctx)
    # EL = 0.015*0.40*2.75M + 0.008*0.35*6.3M = 16.500 + 17.640 = 34.140
    assert result["customers_analyzed"] == 2
    # model_dump(mode="json") serializa Decimal como string — convertemos para comparar.
    assert float(result["expected_loss"]) == pytest.approx(34140.0, rel=1e-3)
    assert result["rating_distribution"] == {"A": 1, "AA": 1}


async def test_executive_summary_deterministic_fallback(skill_ctx):
    """Sem LLM ativo, a skill deve produzir um resumo determinístico não-vazio."""
    data = {"count": 2, "customers": [
        {"customer_name": "Frigorífico Sul S.A.", "total_exposure": 6300000},
        {"customer_name": "Agro Vale Cooperativa", "total_exposure": 2750000},
    ]}
    summary = await GenerateExecutiveSummary().run(skill_ctx, data=data, question="exposição")
    assert "cliente(s)" in summary
    assert "Frigorífico" in summary


async def test_get_customer_data_success(skill_ctx):
    result = await GetCustomerData().run(skill_ctx, customer_id=1)
    assert result["customer"] is not None
    assert result["customer"]["name"] == "Agro Vale Cooperativa"
    assert len(result["operations"]) == 1
    assert result["operations"][0]["product"] == "Custeio Agrícola"


async def test_get_customer_data_not_found(skill_ctx):
    result = await GetCustomerData().run(skill_ctx, customer_id=999)
    assert result["customer"] is None
    assert result["operations"] == []

