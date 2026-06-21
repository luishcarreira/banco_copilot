"""Skills de geração de relatórios (usam LLM, com fallback determinístico)."""

from __future__ import annotations

import json
from typing import Any

from banco_copilot.prompts import load_prompt
from banco_copilot.services.llm_service import LLMUnavailableError
from banco_copilot.skills.base import Skill, SkillContext


def _format_currency(value: float) -> str:
    """Formata valor em BRL resumido (milhões/milhares)."""
    if value >= 1_000_000:
        return f"R$ {value / 1_000_000:.2f} mi"
    if value >= 1_000:
        return f"R$ {value / 1_000:.1f} mil"
    return f"R$ {value:.2f}"


class GenerateExecutiveSummary(Skill):
    """Gera um resumo executivo a partir de dados estruturados.

    Usa o LLM quando disponível; caso contrário, produz um resumo determinístico (template)
    para que o pipeline continue funcional mesmo sem chave de API.
    """

    name = "GenerateExecutiveSummary"
    description = "Resumo executivo de dados de carteira/exposição/inadimplência."

    async def run(self, ctx: SkillContext, **params: Any) -> str:
        data: dict[str, Any] = params.get("data", {})
        question: str = params.get("question", "")

        try:
            system = load_prompt("executive_reporting")
            user = (
                f"Pergunta do usuário: {question}\n\n"
                f"Dados estruturados (JSON):\n{json.dumps(data, ensure_ascii=False, indent=2)}"
            )
            return ctx.llm.complete(system, user, service_type="report")
        except LLMUnavailableError:
            return self._deterministic_summary(data)

    @staticmethod
    def _deterministic_summary(data: dict[str, Any]) -> str:
        """Fallback sem LLM: monta um resumo simples a partir das chaves conhecidas."""
        parts: list[str] = []
        if "customers" in data and isinstance(data["customers"], list):
            count = data.get("count", len(data["customers"]))
            parts.append(f"{count} cliente(s) atendem ao critério.")
            top = data["customers"][:3]
            for c in top:
                exposure = c.get("total_exposure") or c.get("overdue_amount")
                if exposure is not None:
                    parts.append(f"- {c.get('customer_name')}: {_format_currency(float(exposure))}")
        if "expected_loss" in data:
            parts.append(
                f"Perda esperada da carteira: {_format_currency(float(data['expected_loss']))} "
                f"({float(data.get('expected_loss_ratio', 0)) * 100:.2f}% da exposição)."
            )
        return "\n".join(parts) if parts else "Sem dados suficientes para resumo."


class GenerateBoardReport(Skill):
    """Gera um relatório consolidado (estilo conselho) combinando múltiplas seções."""

    name = "GenerateBoardReport"
    description = "Relatório consolidado da carteira de crédito para o conselho."

    async def run(self, ctx: SkillContext, **params: Any) -> str:
        sections: dict[str, Any] = params.get("sections", {})
        question: str = params.get("question", "Relatório consolidado da carteira de crédito")

        try:
            system = load_prompt("executive_reporting")
            user = (
                "Gere um relatório consolidado da carteira de crédito com base nas seções a "
                f"seguir.\nContexto: {question}\n\n"
                f"Seções (JSON):\n{json.dumps(sections, ensure_ascii=False, indent=2)}"
            )
            return ctx.llm.complete(system, user, service_type="report")
        except LLMUnavailableError:
            lines = ["Relatório consolidado da carteira de crédito:"]
            for name, section in sections.items():
                lines.append(f"\n## {name}")
                lines.append(GenerateExecutiveSummary._deterministic_summary(section))
            return "\n".join(lines)
