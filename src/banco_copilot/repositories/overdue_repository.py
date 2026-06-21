"""Repositório de inadimplência (parcelas vencidas)."""

from __future__ import annotations

from sqlalchemy import text

from banco_copilot.domain.models import OverdueCustomer
from banco_copilot.repositories.base import BaseRepository


class OverdueRepository(BaseRepository):
    """Acesso a dados de ``overdue_installments`` com agregação por cliente."""

    async def overdue_customers(self, min_days: int = 0) -> list[OverdueCustomer]:
        """Clientes com parcelas vencidas há pelo menos ``min_days`` dias.

        Agrega por cliente, considerando apenas parcelas que atingem o mínimo de atraso.
        """
        stmt = text(
            """
            SELECT c.id AS customer_id,
                   c.name AS customer_name,
                   c.segment AS segment,
                   SUM(oi.amount) AS overdue_amount,
                   MAX(oi.days_overdue) AS max_days_overdue,
                   COUNT(oi.id) AS installments_count
            FROM overdue_installments oi
            JOIN customers c ON c.id = oi.customer_id
            WHERE oi.days_overdue >= :min_days
            GROUP BY c.id, c.name, c.segment
            ORDER BY max_days_overdue DESC, overdue_amount DESC
            """
        )
        result = await self._session.execute(stmt, {"min_days": min_days})
        return [OverdueCustomer.model_validate(row._mapping) for row in result]
