"""Testes de integração para os repositórios SQLAlchemy e PostgresTool usando SQLite em memória."""

from __future__ import annotations

from decimal import Decimal
import sqlite3
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

# Registra adaptador para que o sqlite possa lidar com o tipo Decimal do Python.
sqlite3.register_adapter(Decimal, lambda d: float(d))

from banco_copilot.config import Settings
from banco_copilot.domain.models import (
    Customer,
    CreditOperation,
    RiskAnalysis,
    OverdueCustomer,
    CustomerExposure,
)
from banco_copilot.repositories.customer_repository import CustomerRepository
from banco_copilot.repositories.credit_repository import CreditRepository
from banco_copilot.repositories.risk_repository import RiskRepository
from banco_copilot.repositories.overdue_repository import OverdueRepository
from banco_copilot.repositories.database import Database
from banco_copilot.tools.postgres_tool import PostgresTool

pytestmark = pytest.mark.asyncio

# SCHEMA, SEED e db_session são fornecidos de forma centralizada por conftest.py


async def test_customer_repository(db_session):
    repo = CustomerRepository(db_session)
    customers = await repo.list_customers(limit=1)
    assert len(customers) == 1
    assert customers[0].name == "Agro Vale Cooperativa"

    cust = await repo.get_by_id(2)
    assert cust is not None
    assert cust.name == "Frigorífico Sul S.A."

    non_existent = await repo.get_by_id(999)
    assert non_existent is None


async def test_credit_repository(db_session):
    repo = CreditRepository(db_session)
    ops = await repo.list_operations_by_customer(1)
    assert len(ops) == 2
    assert ops[0].product in ("Custeio Agrícola", "Capital de Giro")

    # exposure_above
    exposures = await repo.exposure_above(Decimal("2000000"))
    assert len(exposures) == 2  # 1: 2.75M, 2: 4.2M
    # filter segment
    exposures_agro = await repo.exposure_above(Decimal("1000000"), segment="agro")
    assert len(exposures_agro) == 1
    assert exposures_agro[0].customer_name == "Agro Vale Cooperativa"

    # total_portfolio_exposure
    total = await repo.total_portfolio_exposure()
    assert float(total) == 6950000.0  # 1.85M + 0.9M + 4.2M
    total_agro = await repo.total_portfolio_exposure(segment="agro")
    assert float(total_agro) == 2750000.0


async def test_risk_repository(db_session):
    repo = RiskRepository(db_session)
    analyses = await repo.list_analyses()
    assert len(analyses) == 2
    assert float(analyses[0].probability_of_default) > float(analyses[1].probability_of_default)

    analyses_corporate = await repo.list_analyses(segment="corporate")
    assert len(analyses_corporate) == 1
    assert analyses_corporate[0].rating.value == "AA"

    risk = await repo.get_by_customer(1)
    assert risk is not None
    assert risk.rating.value == "A"


async def test_overdue_repository(db_session):
    repo = OverdueRepository(db_session)
    overdue = await repo.overdue_customers(min_days=100)
    assert len(overdue) == 1
    assert overdue[0].customer_name == "Agro Vale Cooperativa"
    assert overdue[0].max_days_overdue == 122


async def test_postgres_tool(db_session):
    tool = PostgresTool(db_session)
    res = await tool.run_named_query("SELECT id, name FROM customers ORDER BY id")
    assert len(res) == 2
    assert res[0]["name"] == "Agro Vale Cooperativa"

    with pytest.raises(ValueError, match="PostgresTool só permite consultas SELECT"):
        await tool.run_named_query("INSERT INTO customers (name) VALUES ('x')")


async def test_database_lifecycle():
    settings = Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        openai_api_key=None,
        llm_enabled=False,
    )
    db = Database(settings)
    assert db.engine is not None
    async for s in db.session():
        assert isinstance(s, AsyncSession)
    await db.dispose()
