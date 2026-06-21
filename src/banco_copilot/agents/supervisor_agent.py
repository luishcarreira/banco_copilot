"""Supervisor Agent — decide qual agente/skills executar para uma dada intenção.

É o cérebro de roteamento do sistema multi-agente: a partir da intenção detectada, escolhe
o agente especializado responsável e as skills reutilizáveis a aplicar. O mapeamento é
determinístico e auditável (não depende do LLM), o que torna o roteamento testável e estável.
"""

from __future__ import annotations

from dataclasses import dataclass

from banco_copilot.domain.enums import Intent


@dataclass(frozen=True)
class Route:
    """Resultado do roteamento: agente alvo + skills a executar."""

    agent: str
    skills: tuple[str, ...]


# Mapa intenção → rota. Centraliza a política de orquestração do supervisor.
_ROUTING: dict[Intent, Route] = {
    Intent.CREDIT_EXPOSURE: Route("sql", ("GetCreditExposure",)),
    Intent.OVERDUE_CUSTOMERS: Route("sql", ("GetOverdueCustomers",)),
    Intent.PORTFOLIO_RISK: Route("risk", ("CalculatePortfolioRisk",)),
    # Perfil/dossiê de cliente é servido pelas ferramentas do servidor MCP (in-process).
    Intent.CUSTOMER_PROFILE: Route("mcp", ()),
    Intent.EXECUTIVE_SUMMARY: Route("report", ("GetCreditExposure", "GenerateExecutiveSummary")),
    Intent.BOARD_REPORT: Route(
        "report",
        (
            "GetCreditExposure",
            "GetOverdueCustomers",
            "CalculatePortfolioRisk",
            "GenerateBoardReport",
        ),
    ),
    Intent.POLICY_QUESTION: Route("mcp", ()),
    Intent.UNKNOWN: Route("sql", ()),
}


class SupervisorAgent:
    """Decide o roteamento a partir da intenção."""

    def route(self, intent: str) -> Route:
        """Retorna a :class:`Route` para a intenção (com fallback para UNKNOWN)."""
        try:
            key = Intent(intent)
        except ValueError:
            key = Intent.UNKNOWN
        return _ROUTING.get(key, _ROUTING[Intent.UNKNOWN])
