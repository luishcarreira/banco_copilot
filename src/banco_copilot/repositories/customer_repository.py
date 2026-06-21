"""Repositório de clientes."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from banco_copilot.config import Settings
from banco_copilot.domain.models import Customer
from banco_copilot.repositories.base import BaseRepository


class CustomerRepository(BaseRepository):
    """Acesso a dados da tabela ``customers``."""

    def __init__(
        self,
        session: AsyncSession,
        cache: object | None = None,
        settings: Settings | None = None,
    ) -> None:
        super().__init__(session)
        self._cache = cache
        self._settings = settings

    async def list_customers(self, limit: int = 50, offset: int = 0) -> list[Customer]:
        key = f"bc:customers:{limit}:{offset}"
        if self._cache:
            raw = await self._cache.get(key)
            if raw:
                import json
                return [Customer.model_validate(c) for c in json.loads(raw)]

        stmt = text(
            """
            SELECT id, document, name, segment, relationship_manager,
                   city, state, annual_revenue
            FROM customers
            ORDER BY name
            LIMIT :limit OFFSET :offset
            """
        )
        result = await self._session.execute(stmt, {"limit": limit, "offset": offset})
        customers = [Customer.model_validate(row._mapping) for row in result]

        if self._cache and self._settings and customers:
            import json
            await self._cache.set(
                key,
                json.dumps([c.model_dump(mode="json") for c in customers]),
                ttl=self._settings.redis_ttl_customer,
            )
        return customers

    async def get_by_id(self, customer_id: int) -> Customer | None:
        key = f"bc:customer:{customer_id}"
        if self._cache:
            raw = await self._cache.get(key)
            if raw:
                return Customer.model_validate_json(raw)

        stmt = text(
            """
            SELECT id, document, name, segment, relationship_manager,
                   city, state, annual_revenue
            FROM customers
            WHERE id = :customer_id
            """
        )
        result = await self._session.execute(stmt, {"customer_id": customer_id})
        row = result.first()
        customer = Customer.model_validate(row._mapping) if row else None

        if customer and self._cache and self._settings:
            await self._cache.set(
                key, customer.model_dump_json(), ttl=self._settings.redis_ttl_customer
            )
        return customer
