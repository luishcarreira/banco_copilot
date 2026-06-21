"""Skills relacionadas a dados de clientes."""

from __future__ import annotations

from typing import Any

from banco_copilot.skills.base import Skill, SkillContext


class GetCustomerData(Skill):
    """Recupera o perfil de um cliente e suas operações de crédito."""

    name = "GetCustomerData"
    description = "Retorna o perfil de um cliente e suas operações de crédito ativas."

    async def run(self, ctx: SkillContext, **params: Any) -> dict[str, Any]:
        customer_id = int(params["customer_id"])
        customer = await ctx.customers.get_by_id(customer_id)
        if customer is None:
            return {"customer": None, "operations": []}
        operations = await ctx.credit.list_operations_by_customer(customer_id)
        return {
            "customer": customer.model_dump(mode="json"),
            "operations": [op.model_dump(mode="json") for op in operations],
        }
