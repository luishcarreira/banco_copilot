"""Infra-estrutura das skills reutilizáveis.

Uma **skill** é uma unidade de capacidade autocontida e reutilizável por múltiplos agentes.
Recebe um :class:`SkillContext` (com repositórios, LLM e tools) e expõe um ``run`` assíncrono.
Esse desenho desacopla a capacidade (ex.: "calcular risco da carteira") de quem a invoca
(supervisor, sql agent, report agent, etc.).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from banco_copilot.repositories.credit_repository import CreditRepository
from banco_copilot.repositories.customer_repository import CustomerRepository
from banco_copilot.repositories.overdue_repository import OverdueRepository
from banco_copilot.repositories.risk_repository import RiskRepository
from banco_copilot.services.llm_service import LLMService


@dataclass
class SkillContext:
    """Dependências compartilhadas que as skills usam para executar."""

    customers: CustomerRepository
    credit: CreditRepository
    risk: RiskRepository
    overdue: OverdueRepository
    llm: LLMService
    rag: Any | None = None  # tools.rag_tool.RagTool (opcional / gated)


class Skill(ABC):
    """Contrato base de uma skill reutilizável."""

    #: Nome único da skill (referenciado pelo supervisor na seleção).
    name: str = "skill"
    #: Descrição legível (usada em documentação/seleção).
    description: str = ""

    @abstractmethod
    async def run(self, ctx: SkillContext, **params: Any) -> Any:
        """Executa a skill com os parâmetros fornecidos."""
        raise NotImplementedError
