"""MCP Agent — executa integrações via ferramentas MCP.

Seleciona a ferramenta MCP conforme os parâmetros da pergunta:
  * quando há ``customer_id`` → monta um **dossiê do cliente** consumindo as ferramentas
    ``get_customer_profile``, ``get_credit_limit``, ``get_contracts`` e ``get_risk_score``;
  * caso contrário → panorama da carteira via ``get_portfolio_summary``.

Quando RAG está habilitado, também injeta contexto documental relevante (política/compliance)
na resposta com citações de fonte.
"""

from __future__ import annotations

from typing import Any

from banco_copilot.tools.mcp_tool import McpTool
from banco_copilot.tools.rag_tool import RagTool


class McpAgent:
    """Orquestra chamadas a ferramentas MCP e (opcionalmente) RAG com citações."""

    async def run(
        self,
        question: str,
        parameters: dict[str, Any],
        mcp_tool: McpTool,
        rag_tool: RagTool,
    ) -> dict[str, Any]:
        result: dict[str, Any] = {}

        customer_id = parameters.get("customer_id")
        if customer_id is not None:
            result["customer_dossier"] = {
                "profile": await mcp_tool.get_customer_profile(customer_id),
                "credit_limit": await mcp_tool.get_credit_limit(customer_id),
                "contracts": await mcp_tool.get_contracts(customer_id),
                "risk_score": await mcp_tool.get_risk_score(customer_id),
            }
        else:
            result["portfolio_summary"] = await mcp_tool.get_portfolio_summary(
                parameters.get("segment")
            )

        context: list[str] = []
        citations: list[dict[str, Any]] = []
        if rag_tool.enabled:
            results = rag_tool.retrieve(question)
            context = [r.content for r in results]
            citations = [{"source": r.source, "chunk_index": r.chunk_index} for r in results]

        result["policy_context"] = context
        result["policy_citations"] = citations
        return result
