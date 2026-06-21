"""SQL Agent — responsável por consultar o PostgreSQL via skills de dados.

Não gera SQL livre: executa skills reutilizáveis (que usam repositórios com consultas
parametrizadas). Combina os resultados das skills selecionadas pelo supervisor em um único
``retrieved_data``.
"""

from __future__ import annotations

from typing import Any

from banco_copilot.skills.base import SkillContext
from banco_copilot.skills.registry import get_skill

# Skills que produzem dados (recuperação). Skills de relatório são tratadas pelo ReportAgent.
_DATA_SKILLS = {
    "GetCreditExposure",
    "GetOverdueCustomers",
    "GetCustomerData",
    "CalculatePortfolioRisk",
}


class SQLAgent:
    """Executa skills de recuperação de dados e agrega os resultados."""

    async def retrieve(
        self, selected_skills: list[str], parameters: dict[str, Any], ctx: SkillContext
    ) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for skill_name in selected_skills:
            if skill_name not in _DATA_SKILLS:
                continue
            skill = get_skill(skill_name)
            data[skill_name] = await skill.run(ctx, **parameters)
        return data
