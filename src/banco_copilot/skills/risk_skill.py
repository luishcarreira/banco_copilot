"""Skill de cálculo de risco da carteira."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any

from banco_copilot.domain.models import PortfolioRisk
from banco_copilot.skills.base import Skill, SkillContext


class CalculatePortfolioRisk(Skill):
    """Calcula métricas de risco agregadas de uma carteira.

    Perda esperada (Expected Loss) segue a fórmula regulatória clássica:
        EL = Σ (PD · LGD · EAD)
    onde PD = probabilidade de default, LGD = perda dado o default, EAD = exposição.
    O cálculo é determinístico (não usa LLM) — o LLM apenas interpreta o resultado depois.
    """

    name = "CalculatePortfolioRisk"
    description = "Calcula perda esperada e distribuição de ratings de uma carteira."

    async def run(self, ctx: SkillContext, **params: Any) -> dict[str, Any]:
        segment = params.get("segment")
        analyses = await ctx.risk.list_analyses(segment)

        total_exposure = Decimal(0)
        expected_loss = Decimal(0)
        ratings: Counter[str] = Counter()

        for a in analyses:
            total_exposure += a.exposure_at_default
            expected_loss += (
                a.probability_of_default * a.loss_given_default * a.exposure_at_default
            )
            ratings[a.rating.value] += 1

        ratio = (expected_loss / total_exposure) if total_exposure else Decimal(0)

        result = PortfolioRisk(
            total_exposure=total_exposure.quantize(Decimal("0.01")),
            expected_loss=expected_loss.quantize(Decimal("0.01")),
            expected_loss_ratio=ratio.quantize(Decimal("0.0001")),
            customers_analyzed=len(analyses),
            rating_distribution=dict(ratings),
        )
        return result.model_dump(mode="json")
