"""Repositório de análise de risco."""

from __future__ import annotations

import json

from sqlalchemy import String, bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from banco_copilot.config import Settings
from banco_copilot.domain.models import RiskAnalysis
from banco_copilot.repositories.base import BaseRepository


class RiskRepository(BaseRepository):
    """Acesso a dados de ``risk_analysis``."""

    def __init__(
        self,
        session: AsyncSession,
        cache: object | None = None,
        settings: Settings | None = None,
    ) -> None:
        super().__init__(session)
        self._cache = cache
        self._settings = settings

    async def list_analyses(self, segment: str | None = None) -> list[RiskAnalysis]:
        """Análises de risco vigentes, opcionalmente filtradas por segmento da carteira."""
        seg_key = segment or "all"
        key = f"bc:risk:all:{seg_key}"
        if self._cache:
            raw = await self._cache.get(key)
            if raw:
                return [RiskAnalysis.model_validate(r) for r in json.loads(raw)]

        stmt = text(
            """
            SELECT ra.id, ra.customer_id, ra.rating, ra.probability_of_default,
                   ra.exposure_at_default, ra.loss_given_default, ra.analysis_date
            FROM risk_analysis ra
            JOIN customers c ON c.id = ra.customer_id
            WHERE (:segment IS NULL OR c.segment = :segment)
            ORDER BY ra.probability_of_default DESC
            """
        ).bindparams(bindparam("segment", type_=String))
        result = await self._session.execute(stmt, {"segment": segment})
        analyses = [RiskAnalysis.model_validate(row._mapping) for row in result]

        if self._cache and self._settings and analyses:
            await self._cache.set(
                key,
                json.dumps([a.model_dump(mode="json") for a in analyses]),
                ttl=self._settings.redis_ttl_risk,
            )
        return analyses

    async def get_by_customer(self, customer_id: int) -> RiskAnalysis | None:
        key = f"bc:risk:{customer_id}"
        if self._cache:
            raw = await self._cache.get(key)
            if raw:
                return RiskAnalysis.model_validate_json(raw)

        stmt = text(
            """
            SELECT id, customer_id, rating, probability_of_default,
                   exposure_at_default, loss_given_default, analysis_date
            FROM risk_analysis
            WHERE customer_id = :customer_id
            ORDER BY analysis_date DESC
            LIMIT 1
            """
        )
        result = await self._session.execute(stmt, {"customer_id": customer_id})
        row = result.first()
        analysis = RiskAnalysis.model_validate(row._mapping) if row else None

        if analysis and self._cache and self._settings:
            await self._cache.set(
                key, analysis.model_dump_json(), ttl=self._settings.redis_ttl_risk
            )
        return analysis
