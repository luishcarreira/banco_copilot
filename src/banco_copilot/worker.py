"""Worker assíncrono de background.

No vertical slice, o worker recalcula periodicamente as métricas de risco da carteira e as
emite como log estruturado (simulando um job de monitoramento/observabilidade). Serve de
esqueleto para tarefas assíncronas reais (reprocessamento, alertas, ETL de risco, etc.).

Execução:
    python -m banco_copilot.worker
"""

from __future__ import annotations

import asyncio

from banco_copilot.config import get_settings
from banco_copilot.logging_config import configure_logging, get_logger
from banco_copilot.repositories.database import Database
from banco_copilot.repositories.risk_repository import RiskRepository
from banco_copilot.services.llm_service import LLMService
from banco_copilot.skills.base import SkillContext
from banco_copilot.skills.risk_skill import CalculatePortfolioRisk

POLL_INTERVAL_SECONDS = 60


async def run_once(database: Database, llm: LLMService) -> dict:
    """Executa um ciclo de cálculo de risco da carteira."""
    async for session in database.session():
        ctx = SkillContext(
            customers=None,  # type: ignore[arg-type]
            credit=None,  # type: ignore[arg-type]
            risk=RiskRepository(session),
            overdue=None,  # type: ignore[arg-type]
            llm=llm,
        )
        return await CalculatePortfolioRisk().run(ctx)
    return {}


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger("banco_copilot.worker")
    database = Database(settings)
    llm = LLMService(settings)

    logger.info("worker_started", interval_seconds=POLL_INTERVAL_SECONDS)
    try:
        while True:
            metrics = await run_once(database, llm)
            logger.info("portfolio_risk_snapshot", **metrics)
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
    finally:
        await database.dispose()


if __name__ == "__main__":
    asyncio.run(main())
