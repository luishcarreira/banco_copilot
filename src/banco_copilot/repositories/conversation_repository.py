"""Repositório de histórico de conversas."""

from __future__ import annotations

from sqlalchemy import text

from banco_copilot.repositories.base import BaseRepository


class ConversationRepository(BaseRepository):
    """Audit log de interações em ``interaction_history``."""

    async def save_interaction(
        self,
        thread_id: str,
        question: str,
        answer: str,
        intent: str,
        customer_id: int | None = None,
    ) -> None:
        stmt = text(
            """
            INSERT INTO interaction_history (thread_id, channel, question, answer, intent, customer_id)
            VALUES (:thread_id, 'api', :question, :answer, :intent, :customer_id)
            """
        )
        await self._session.execute(
            stmt,
            {
                "thread_id": thread_id,
                "question": question,
                "answer": answer,
                "intent": intent,
                "customer_id": customer_id,
            },
        )
        await self._session.commit()
