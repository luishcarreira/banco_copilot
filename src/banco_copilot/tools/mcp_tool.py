"""Cliente MCP de alto nível usado pelo grafo.

Expõe as capacidades do servidor MCP do Banco Copilot ao restante da aplicação. Para manter o
caminho de request robusto no vertical slice, a implementação computa o resultado
**in-process** a partir dos repositórios, **espelhando exatamente** as ferramentas do servidor
MCP em ``banco_copilot.mcp.server`` (mesmos repositórios e mesmos shapes de retorno).

O servidor MCP real (protocolo) está em ``banco_copilot/mcp/server.py`` e pode ser
consumido por clientes externos; ``banco_copilot/mcp/client.py`` demonstra esse consumo via
protocolo. Trocar esta tool para falar com o servidor por stdio/HTTP é direto graças à
paridade de interface entre os dois.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from banco_copilot.repositories.credit_repository import CreditRepository
from banco_copilot.repositories.customer_repository import CustomerRepository
from banco_copilot.repositories.risk_repository import RiskRepository


class McpTool:
    """Fachada in-process para as ferramentas do servidor MCP do copilot."""

    def __init__(
        self,
        customers: CustomerRepository,
        credit: CreditRepository,
        risk: RiskRepository,
    ) -> None:
        self._customers = customers
        self._credit = credit
        self._risk = risk

    async def get_customer_profile(self, customer_id: int) -> dict[str, Any]:
        """Perfil cadastral de um cliente (espelha ``mcp.server.get_customer_profile``)."""
        customer = await self._customers.get_by_id(customer_id)
        if not customer:
            return {"error": "not_found", "source": "mcp:get_customer_profile"}
        return {**customer.model_dump(mode="json"), "source": "mcp:get_customer_profile"}

    async def get_credit_limit(self, customer_id: int) -> dict[str, Any]:
        """Exposição agregada (saldo devedor) de um cliente."""
        ops = await self._credit.list_operations_by_customer(customer_id)
        total = sum(float(o.outstanding_balance) for o in ops)
        return {
            "customer_id": customer_id,
            "outstanding_balance": total,
            "operations": len(ops),
            "source": "mcp:get_credit_limit",
        }

    async def get_contracts(self, customer_id: int) -> dict[str, Any]:
        """Operações/contratos de crédito de um cliente."""
        ops = await self._credit.list_operations_by_customer(customer_id)
        return {
            "customer_id": customer_id,
            "contracts": [o.model_dump(mode="json") for o in ops],
            "source": "mcp:get_contracts",
        }

    async def get_risk_score(self, customer_id: int) -> dict[str, Any]:
        """Rating e probabilidade de default de um cliente."""
        risk = await self._risk.get_by_customer(customer_id)
        if not risk:
            return {"error": "not_found", "source": "mcp:get_risk_score"}
        return {**risk.model_dump(mode="json"), "source": "mcp:get_risk_score"}

    async def get_portfolio_summary(self, segment: str | None = None) -> dict[str, Any]:
        """Resumo de portfólio: exposição total + nº de clientes analisados por rating."""
        total_exposure = await self._credit.total_portfolio_exposure(segment)
        analyses = await self._risk.list_analyses(segment)
        rating_counts: dict[str, int] = {}
        for a in analyses:
            rating_counts[a.rating.value] = rating_counts.get(a.rating.value, 0) + 1
        return {
            "segment": segment or "todas",
            "total_exposure": float(total_exposure or Decimal(0)),
            "customers_analyzed": len(analyses),
            "rating_distribution": rating_counts,
            "source": "mcp:get_portfolio_summary",
        }
