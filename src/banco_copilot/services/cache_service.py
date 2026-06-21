"""Cache distribuído via Redis.

Wrapper fino sobre ``redis.asyncio`` com graceful degradation: se o Redis estiver
indisponível ou desabilitado, todos os métodos retornam silenciosamente ``None`` e a
aplicação continua funcionando via banco de dados.
"""

from __future__ import annotations

import logging

import redis.asyncio as aioredis

from banco_copilot.config import Settings

logger = logging.getLogger(__name__)


class CacheService:
    """Cliente Redis assíncrono com fallback transparente."""

    def __init__(self, settings: Settings) -> None:
        self._enabled = settings.redis_active
        self._client: aioredis.Redis | None = None
        if self._enabled:
            self._client = aioredis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )

    async def get(self, key: str) -> str | None:
        if not self._client:
            return None
        try:
            return await self._client.get(key)
        except Exception as exc:
            logger.debug("cache.get failed key=%s err=%s", key, exc)
            return None

    async def set(self, key: str, value: str, ttl: int) -> None:
        if not self._client:
            return
        try:
            await self._client.setex(key, ttl, value)
        except Exception as exc:
            logger.debug("cache.set failed key=%s err=%s", key, exc)

    async def delete(self, key: str) -> None:
        if not self._client:
            return
        try:
            await self._client.delete(key)
        except Exception as exc:
            logger.debug("cache.delete failed key=%s err=%s", key, exc)

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
