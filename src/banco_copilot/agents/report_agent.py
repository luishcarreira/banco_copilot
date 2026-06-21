"""Report Agent — gera relatórios executivos e consolidados.

Reutiliza as skills ``GenerateExecutiveSummary`` e ``GenerateBoardReport``, que por sua vez
usam o LLM (com fallback determinístico).
"""

from __future__ import annotations

from typing import Any

from banco_copilot.skills.base import SkillContext
from banco_copilot.skills.registry import get_skill


class ReportAgent:
    """Produz texto de relatório a partir de dados já recuperados."""

    async def executive_summary(
        self, question: str, data: dict[str, Any], ctx: SkillContext
    ) -> str:
        return await get_skill("GenerateExecutiveSummary").run(ctx, data=data, question=question)

    async def board_report(
        self, question: str, sections: dict[str, Any], ctx: SkillContext
    ) -> str:
        return await get_skill("GenerateBoardReport").run(ctx, sections=sections, question=question)
