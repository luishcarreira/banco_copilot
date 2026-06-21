"""Engine e sessões assíncronas do SQLAlchemy.

Centraliza a criação do engine async e a factory de sessões. A sessão é injetada nas
rotas/repos via Dependency Injection (ver ``api/deps.py``).
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from banco_copilot.config import Settings


class Database:
    """Encapsula o engine async e a factory de sessões para um dado ``Settings``."""

    def __init__(self, settings: Settings) -> None:
        self._engine: AsyncEngine = create_async_engine(
            settings.database_url,
            echo=False,
            pool_pre_ping=True,
            future=True,
        )
        self._session_factory = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    @property
    def engine(self) -> AsyncEngine:
        return self._engine

    async def session(self) -> AsyncIterator[AsyncSession]:
        """Context manager assíncrono que entrega uma sessão e garante o fechamento."""
        async with self._session_factory() as session:
            yield session

    async def dispose(self) -> None:
        """Libera o pool de conexões (chamar no shutdown da aplicação)."""
        await self._engine.dispose()
