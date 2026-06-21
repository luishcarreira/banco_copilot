"""Classe-base do Repository Pattern.

Todos os repositórios recebem uma ``AsyncSession`` e executam **apenas consultas
parametrizadas** (``sqlalchemy.text`` com binds nomeados). Nenhuma string de SQL é
construída por concatenação/interpolação — isso elimina SQL injection mesmo que parte
do pipeline seja influenciada por entrada de usuário/LLM.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession


class BaseRepository:
    """Base para repositórios: guarda a sessão async injetada."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
