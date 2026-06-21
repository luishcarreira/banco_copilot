"""Rotas de health check e métricas (observabilidade)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from banco_copilot.api.schemas import HealthResponse
from banco_copilot.config import Settings, get_settings

router = APIRouter(tags=["observabilidade"])


@router.get("/health", response_model=HealthResponse)
async def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Liveness/readiness + flags de recursos ativos."""
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        environment=settings.environment,
        llm_active=settings.llm_active,
        langfuse_active=settings.langfuse_active,
        rag_enabled=settings.rag_enabled,
        redis_active=settings.redis_active,
    )


@router.get("/metrics")
async def metrics() -> Response:
    """Exposição de métricas no formato Prometheus."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
