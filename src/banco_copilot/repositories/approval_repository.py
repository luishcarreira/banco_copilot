"""Repositório de aprovações humanas de relatórios (Human-in-the-Loop)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import text

from banco_copilot.domain.enums import ApprovalStatus
from banco_copilot.domain.models import ReportApproval
from banco_copilot.repositories.base import BaseRepository


class ApprovalRepository(BaseRepository):
    """CRUD para a tabela ``report_approvals``."""

    async def create_pending(
        self,
        thread_id: str,
        question: str,
        report: str,
        intent: str,
    ) -> str:
        """Persiste um relatório pendente e retorna o approval_id gerado."""
        approval_id = str(uuid.uuid4())
        stmt = text(
            """
            INSERT INTO report_approvals (id, thread_id, question, report, intent, status, created_at)
            VALUES (:id, :thread_id, :question, :report, :intent, 'pending', :created_at)
            """
        )
        await self._session.execute(
            stmt,
            {
                "id": approval_id,
                "thread_id": thread_id,
                "question": question,
                "report": report,
                "intent": intent,
                "created_at": datetime.now(UTC),
            },
        )
        await self._session.commit()
        return approval_id

    async def get_by_id(self, approval_id: str) -> ReportApproval | None:
        stmt = text(
            """
            SELECT id, thread_id, question, report, intent, status,
                   reviewer, reviewer_notes, created_at, reviewed_at
            FROM report_approvals
            WHERE id = :id
            """
        )
        result = await self._session.execute(stmt, {"id": approval_id})
        row = result.first()
        return ReportApproval.model_validate(row._mapping) if row else None

    async def approve(self, approval_id: str, reviewer: str, notes: str | None = None) -> bool:
        """Marca como aprovado. Retorna True se o registro existia e estava pendente."""
        stmt = text(
            """
            UPDATE report_approvals
            SET status = 'approved', reviewer = :reviewer,
                reviewer_notes = :notes, reviewed_at = :now
            WHERE id = :id AND status = 'pending'
            """
        )
        result = await self._session.execute(
            stmt,
            {"id": approval_id, "reviewer": reviewer, "notes": notes, "now": datetime.now(UTC)},
        )
        await self._session.commit()
        return result.rowcount > 0

    async def reject(self, approval_id: str, reviewer: str, notes: str | None = None) -> bool:
        """Marca como rejeitado. Retorna True se o registro existia e estava pendente."""
        stmt = text(
            """
            UPDATE report_approvals
            SET status = 'rejected', reviewer = :reviewer,
                reviewer_notes = :notes, reviewed_at = :now
            WHERE id = :id AND status = 'pending'
            """
        )
        result = await self._session.execute(
            stmt,
            {"id": approval_id, "reviewer": reviewer, "notes": notes, "now": datetime.now(UTC)},
        )
        await self._session.commit()
        return result.rowcount > 0

    async def list_pending(self) -> list[ReportApproval]:
        stmt = text(
            """
            SELECT id, thread_id, question, report, intent, status,
                   reviewer, reviewer_notes, created_at, reviewed_at
            FROM report_approvals
            WHERE status = 'pending'
            ORDER BY created_at DESC
            """
        )
        result = await self._session.execute(stmt)
        return [ReportApproval.model_validate(row._mapping) for row in result]
