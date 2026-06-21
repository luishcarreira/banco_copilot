"""Ferramenta de acesso a PostgreSQL para uso por agentes.

No vertical slice, o SQL Agent **não** executa SQL arbitrário gerado por LLM (decisão de
segurança): ele opera via skills que usam repositórios com consultas parametrizadas. Esta
tool oferece um ponto único e auditável para execução de consultas *read-only* pré-aprovadas,
caso um agente precise de acesso direto controlado.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PostgresTool:
    """Executor de consultas SELECT parametrizadas e pré-aprovadas."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def run_named_query(self, sql: str, params: dict[str, Any] | None = None) -> list[dict]:
        """Executa uma consulta SELECT parametrizada e retorna linhas como dicts.

        :raises ValueError: se a consulta não for um SELECT (proteção contra escrita).
        """
        normalized = sql.strip().lower()
        if not normalized.startswith("select"):
            raise ValueError("PostgresTool só permite consultas SELECT (read-only).")
        result = await self._session.execute(text(sql), params or {})
        return [dict(row._mapping) for row in result]
