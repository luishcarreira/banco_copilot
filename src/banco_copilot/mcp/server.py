"""Servidor MCP próprio do Banco Copilot (Model Context Protocol).

Expõe as capacidades internas do banco como ferramentas MCP, consumíveis por qualquer
cliente compatível (incluindo o próprio copilot e ferramentas externas como IDEs/assistentes).

Ferramentas expostas:
  * ``get_customer_profile`` — perfil de um cliente.
  * ``get_credit_limit``     — exposição/saldo agregado de um cliente.
  * ``get_contracts``        — operações/contratos de um cliente.
  * ``get_risk_score``       — rating e PD de um cliente.
  * ``get_portfolio_summary``— resumo agregado da carteira.

Execução standalone (transporte stdio):
    python -m banco_copilot.mcp.server

O pacote ``mcp`` é importado de forma tardia para não ser obrigatório quando o servidor
não é usado.
"""

from __future__ import annotations

from typing import Any

from banco_copilot.config import get_settings
from banco_copilot.repositories.credit_repository import CreditRepository
from banco_copilot.repositories.customer_repository import CustomerRepository
from banco_copilot.repositories.database import Database
from banco_copilot.repositories.risk_repository import RiskRepository


def build_server() -> Any:
    """Constrói e configura a instância do servidor MCP (FastMCP)."""
    from mcp.server.fastmcp import FastMCP

    settings = get_settings()
    database = Database(settings)
    mcp = FastMCP("banco-copilot")

    @mcp.tool()
    async def get_customer_profile(customer_id: int) -> dict[str, Any]:
        """Retorna o perfil cadastral de um cliente."""
        async for session in database.session():
            customer = await CustomerRepository(session).get_by_id(customer_id)
            return customer.model_dump(mode="json") if customer else {"error": "not_found"}

    @mcp.tool()
    async def get_credit_limit(customer_id: int) -> dict[str, Any]:
        """Retorna a exposição agregada (saldo devedor) de um cliente."""
        async for session in database.session():
            ops = await CreditRepository(session).list_operations_by_customer(customer_id)
            total = sum(float(o.outstanding_balance) for o in ops)
            return {
                "customer_id": customer_id,
                "outstanding_balance": total,
                "operations": len(ops),
            }

    @mcp.tool()
    async def get_contracts(customer_id: int) -> list[dict[str, Any]]:
        """Lista as operações/contratos de crédito de um cliente."""
        async for session in database.session():
            ops = await CreditRepository(session).list_operations_by_customer(customer_id)
            return [o.model_dump(mode="json") for o in ops]

    @mcp.tool()
    async def get_risk_score(customer_id: int) -> dict[str, Any]:
        """Retorna o rating e a probabilidade de default de um cliente."""
        async for session in database.session():
            risk = await RiskRepository(session).get_by_customer(customer_id)
            return risk.model_dump(mode="json") if risk else {"error": "not_found"}

    @mcp.tool()
    async def get_portfolio_summary(segment: str | None = None) -> dict[str, Any]:
        """Resumo agregado da carteira (exposição total + clientes analisados)."""
        async for session in database.session():
            total = await CreditRepository(session).total_portfolio_exposure(segment)
            analyses = await RiskRepository(session).list_analyses(segment)
            return {
                "segment": segment or "todas",
                "total_exposure": float(total or 0),
                "customers_analyzed": len(analyses),
            }

    return mcp


def main() -> None:
    """Ponto de entrada: roda o servidor MCP via transporte stdio."""
    server = build_server()
    server.run()


if __name__ == "__main__":
    main()
