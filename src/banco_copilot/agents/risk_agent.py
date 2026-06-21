"""Risk Agent — analisa riscos financeiros da carteira.

Calcula métricas de risco (via skill determinística) e, quando o LLM está disponível,
gera uma interpretação textual técnica do resultado.
"""

from __future__ import annotations

import json
from typing import Any

from banco_copilot.prompts import load_prompt
from banco_copilot.services.llm_service import LLMUnavailableError
from banco_copilot.skills.base import SkillContext
from banco_copilot.skills.registry import get_skill


class RiskAgent:
    """Produz métricas de risco + interpretação."""

    async def assess(self, parameters: dict[str, Any], ctx: SkillContext) -> dict[str, Any]:
        metrics = await get_skill("CalculatePortfolioRisk").run(ctx, **parameters)

        interpretation = ""
        try:
            system = load_prompt("risk_analysis")
            user = f"Métricas de risco (JSON):\n{json.dumps(metrics, ensure_ascii=False, indent=2)}"
            interpretation = ctx.llm.complete(system, user, service_type="risk")
        except LLMUnavailableError:
            ratio = float(metrics.get("expected_loss_ratio", 0)) * 100
            interpretation = (
                f"Perda esperada de {ratio:.2f}% sobre a exposição total; "
                f"{metrics.get('customers_analyzed', 0)} clientes analisados."
            )

        return {"metrics": metrics, "interpretation": interpretation}
