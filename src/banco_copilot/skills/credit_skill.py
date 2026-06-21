"""Skills relacionadas a crédito/exposição e inadimplência."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from banco_copilot.skills.base import Skill, SkillContext


class GetCreditExposure(Skill):
    """Lista clientes com exposição (saldo devedor agregado) acima de um limite."""

    name = "GetCreditExposure"
    description = "Clientes com exposição acima de um limite (opcionalmente por segmento)."

    async def run(self, ctx: SkillContext, **params: Any) -> dict[str, Any]:
        threshold = Decimal(str(params.get("threshold") or 0))
        segment = params.get("segment")
        rows = await ctx.credit.exposure_above(threshold, segment)
        return {
            "threshold": float(threshold),
            "segment": segment,
            "customers": [r.model_dump(mode="json") for r in rows],
            "count": len(rows),
        }


class GetOverdueCustomers(Skill):
    """Lista clientes inadimplentes com atraso mínimo configurável (dias)."""

    name = "GetOverdueCustomers"
    description = "Clientes inadimplentes há pelo menos N dias (default 0)."

    async def run(self, ctx: SkillContext, **params: Any) -> dict[str, Any]:
        min_days = int(params.get("min_days") or 0)
        rows = await ctx.overdue.overdue_customers(min_days)
        return {
            "min_days": min_days,
            "customers": [r.model_dump(mode="json") for r in rows],
            "count": len(rows),
        }
