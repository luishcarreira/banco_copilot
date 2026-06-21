"""Repositório de operações de crédito e exposição."""

from __future__ import annotations

import json
from decimal import Decimal

from sqlalchemy import String, bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from banco_copilot.config import Settings
from banco_copilot.domain.models import CreditOperation, CustomerExposure
from banco_copilot.repositories.base import BaseRepository


class CreditRepository(BaseRepository):
    """Acesso a dados de ``credit_operations`` e agregações de exposição."""

    def __init__(
        self,
        session: AsyncSession,
        cache: object | None = None,
        settings: Settings | None = None,
    ) -> None:
        super().__init__(session)
        self._cache = cache
        self._settings = settings

    async def list_operations_by_customer(self, customer_id: int) -> list[CreditOperation]:
        key = f"bc:credit:{customer_id}"
        if self._cache:
            raw = await self._cache.get(key)
            if raw:
                return [CreditOperation.model_validate(op) for op in json.loads(raw)]

        stmt = text(
            """
            SELECT id, customer_id, product, contracted_amount, outstanding_balance,
                   interest_rate, status, disbursement_date, maturity_date
            FROM credit_operations
            WHERE customer_id = :customer_id
            ORDER BY disbursement_date DESC
            """
        )
        result = await self._session.execute(stmt, {"customer_id": customer_id})
        ops = [CreditOperation.model_validate(row._mapping) for row in result]

        if self._cache and self._settings and ops:
            await self._cache.set(
                key,
                json.dumps([op.model_dump(mode="json") for op in ops]),
                ttl=self._settings.redis_ttl_credit,
            )
        return ops

    async def exposure_above(
        self, threshold: Decimal, segment: str | None = None
    ) -> list[CustomerExposure]:
        """Clientes cuja exposição (Σ saldo devedor) supera ``threshold``.

        Filtro opcional por ``segment``. Tudo parametrizado (sem interpolação).
        """
        seg_key = segment or "all"
        key = f"bc:exposure:{seg_key}:{threshold}"
        if self._cache:
            raw = await self._cache.get(key)
            if raw:
                return [CustomerExposure.model_validate(e) for e in json.loads(raw)]

        stmt = text(
            """
            SELECT c.id AS customer_id,
                   c.name AS customer_name,
                   c.segment AS segment,
                   SUM(o.outstanding_balance) AS total_exposure,
                   COUNT(o.id) AS operations_count
            FROM customers c
            JOIN credit_operations o ON o.customer_id = c.id
            WHERE (:segment IS NULL OR c.segment = :segment)
            GROUP BY c.id, c.name, c.segment
            HAVING SUM(o.outstanding_balance) > :threshold
            ORDER BY total_exposure DESC
            """
        ).bindparams(bindparam("segment", type_=String))
        result = await self._session.execute(
            stmt, {"threshold": threshold, "segment": segment}
        )
        exposures = [CustomerExposure.model_validate(row._mapping) for row in result]

        if self._cache and self._settings:
            await self._cache.set(
                key,
                json.dumps([e.model_dump(mode="json") for e in exposures]),
                ttl=self._settings.redis_ttl_exposure,
            )
        return exposures

    async def total_portfolio_exposure(self, segment: str | None = None) -> Decimal:
        seg_key = segment or "all"
        key = f"bc:portfolio:{seg_key}"
        if self._cache:
            raw = await self._cache.get(key)
            if raw:
                return Decimal(raw)

        stmt = text(
            """
            SELECT COALESCE(SUM(o.outstanding_balance), 0) AS total
            FROM credit_operations o
            JOIN customers c ON c.id = o.customer_id
            WHERE (:segment IS NULL OR c.segment = :segment)
            """
        ).bindparams(bindparam("segment", type_=String))
        result = await self._session.execute(stmt, {"segment": segment})
        total = Decimal(result.scalar_one())

        if self._cache and self._settings:
            await self._cache.set(
                key, str(total), ttl=self._settings.redis_ttl_exposure
            )
        return total
