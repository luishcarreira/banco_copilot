"""Ponto de entrada da aplicação FastAPI do Banco Copilot.

Configura logging, lifespan (inicialização/dispose dos singletons), rate limiting, e monta
as rotas. OpenAPI/Swagger são gerados automaticamente pelo FastAPI em ``/docs``.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from banco_copilot.api.routes import auth, copilot, customers, health
from banco_copilot.api.security import limiter
from banco_copilot.config import get_settings
from banco_copilot.logging_config import configure_logging, get_logger
from banco_copilot.repositories.database import Database
from banco_copilot.services.cache_service import CacheService
from banco_copilot.services.langfuse_service import LangfuseService
from banco_copilot.services.llm_service import LLMService
from banco_copilot.tools.rag_tool import RagTool


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Cria os singletons de processo no startup e os libera no shutdown."""
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger("banco_copilot")

    langfuse = LangfuseService(settings)
    app.state.database = Database(settings)
    app.state.langfuse = langfuse
    app.state.llm_service = LLMService(settings, langfuse)
    app.state.rag_tool = RagTool(settings)
    app.state.cache_service = CacheService(settings)

    async with AsyncPostgresSaver.from_conn_string(settings.sync_database_url) as checkpointer:
        await checkpointer.setup()
        app.state.checkpointer = checkpointer

        logger.info(
            "startup",
            environment=settings.environment,
            llm_active=settings.llm_active,
            langfuse_active=settings.langfuse_active,
            rag_enabled=settings.rag_enabled,
            redis_active=settings.redis_active,
        )
        try:
            yield
        finally:
            langfuse.flush()
            await app.state.cache_service.close()
            await app.state.database.dispose()
            logger.info("shutdown")


def create_app() -> FastAPI:
    """Application factory."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Assistente corporativo interno para instituições financeiras. "
            "Multi-agente (LangGraph) + MCP + RAG + observabilidade."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS — permite que o chat.html (file://) e frontends locais acessem a API.
    # Em produção, restrinja via CORS_ORIGINS no .env.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=r"null",  # cobre Origin: null do file://
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Rate limiting (slowapi).
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # Rotas.
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(customers.router)
    app.include_router(copilot.router)

    return app


app = create_app()
