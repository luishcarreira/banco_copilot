"""Registro central de skills disponíveis.

Permite que o supervisor descubra e selecione skills por nome, sem acoplamento direto às
classes concretas. Novas skills entram aqui e ficam imediatamente reutilizáveis por todos
os agentes.
"""

from __future__ import annotations

from banco_copilot.skills.base import Skill
from banco_copilot.skills.credit_skill import GetCreditExposure, GetOverdueCustomers
from banco_copilot.skills.customer_skill import GetCustomerData
from banco_copilot.skills.report_skill import GenerateBoardReport, GenerateExecutiveSummary
from banco_copilot.skills.risk_skill import CalculatePortfolioRisk

_SKILLS: dict[str, Skill] = {
    skill.name: skill
    for skill in (
        GetCustomerData(),
        GetCreditExposure(),
        GetOverdueCustomers(),
        CalculatePortfolioRisk(),
        GenerateExecutiveSummary(),
        GenerateBoardReport(),
    )
}


def get_skill(name: str) -> Skill:
    """Retorna a skill registrada pelo nome."""
    if name not in _SKILLS:
        raise KeyError(f"Skill não registrada: {name}")
    return _SKILLS[name]


def all_skills() -> dict[str, Skill]:
    """Retorna o dicionário completo de skills (nome -> instância)."""
    return dict(_SKILLS)
