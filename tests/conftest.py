"""Fixtures de teste: repositórios fake (in-memory), contexto de skills e TestClient.

Os testes rodam **sem banco e sem LLM reais**: usamos repositórios fake que devolvem
modelos de domínio e um ``LLMService`` inativo (sem chave) — assim as skills/nós exercitam o
caminho determinístico de fallback. Isso mantém a suíte rápida, isolada e determinística.
"""

from __future__ import annotations

# ── Mock do checkpointer postgres ANTES de qualquer import de banco_copilot.main ──
# Permite que test_api.py importe create_app() sem precisar do pacote
# langgraph-checkpoint-postgres instalado no ambiente de testes.
import sys
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

if "langgraph.checkpoint.postgres.aio" not in sys.modules:
    _mock_checkpointer = MagicMock()
    _mock_checkpointer.setup = AsyncMock(return_value=None)

    @asynccontextmanager
    async def _fake_postgres_conn(url: str):
        yield _mock_checkpointer

    _mock_postgres_aio = MagicMock()
    _mock_postgres_aio.AsyncPostgresSaver.from_conn_string = _fake_postgres_conn
    sys.modules.setdefault("langgraph.checkpoint.postgres", MagicMock())
    sys.modules["langgraph.checkpoint.postgres.aio"] = _mock_postgres_aio

from datetime import date
from decimal import Decimal

import pytest

from banco_copilot.agents.compliance_agent import ComplianceAgent
from banco_copilot.agents.mcp_agent import McpAgent
from banco_copilot.agents.report_agent import ReportAgent
from banco_copilot.agents.risk_agent import RiskAgent
from banco_copilot.agents.sql_agent import SQLAgent
from banco_copilot.agents.supervisor_agent import SupervisorAgent
from banco_copilot.config import Settings
from banco_copilot.domain.enums import OperationStatus, RiskRating, Segment
from banco_copilot.domain.models import (
    CreditOperation,
    Customer,
    CustomerExposure,
    OverdueCustomer,
    RiskAnalysis,
)
from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.services.llm_service import LLMService
from banco_copilot.skills.base import SkillContext
from banco_copilot.tools.mcp_tool import McpTool
from banco_copilot.tools.rag_tool import RagTool

# ─── Repositórios fake ──────────────────────────────────────────────────────────


class FakeCustomerRepository:
    def __init__(self) -> None:
        self._customers = {
            1: Customer(
                id=1, document="12.***.***/0001-90", name="Agro Vale Cooperativa",
                segment=Segment.AGRO, relationship_manager="Carla", city="Rio Verde",
                state="GO", annual_revenue=Decimal("85000000"),
            ),
            2: Customer(
                id=2, document="23.***.***/0001-11", name="Frigorífico Sul S.A.",
                segment=Segment.CORPORATE, relationship_manager="Bruno", city="Chapecó",
                state="SC", annual_revenue=Decimal("240000000"),
            ),
        }

    async def list_customers(self, limit: int = 50, offset: int = 0) -> list[Customer]:
        return list(self._customers.values())[offset : offset + limit]

    async def get_by_id(self, customer_id: int) -> Customer | None:
        return self._customers.get(customer_id)


class FakeCreditRepository:
    async def list_operations_by_customer(self, customer_id: int) -> list[CreditOperation]:
        return [
            CreditOperation(
                id=1, customer_id=customer_id, product="Custeio Agrícola",
                contracted_amount=Decimal("2500000"), outstanding_balance=Decimal("1850000"),
                interest_rate=Decimal("9.5"), status=OperationStatus.ACTIVE,
                disbursement_date=date(2024, 3, 15), maturity_date=date(2026, 3, 15),
            )
        ]

    async def exposure_above(self, threshold: Decimal, segment: str | None = None) -> list[CustomerExposure]:
        rows = [
            CustomerExposure(customer_id=2, customer_name="Frigorífico Sul S.A.",
                             segment=Segment.CORPORATE, total_exposure=Decimal("6300000"),
                             operations_count=2),
            CustomerExposure(customer_id=1, customer_name="Agro Vale Cooperativa",
                             segment=Segment.AGRO, total_exposure=Decimal("2750000"),
                             operations_count=2),
        ]
        return [r for r in rows if r.total_exposure > threshold]

    async def total_portfolio_exposure(self, segment: str | None = None) -> Decimal:
        return Decimal("9050000")


class FakeRiskRepository:
    def __init__(self) -> None:
        self._analyses = [
            RiskAnalysis(id=1, customer_id=1, rating=RiskRating.A,
                         probability_of_default=Decimal("0.015"), exposure_at_default=Decimal("2750000"),
                         loss_given_default=Decimal("0.40"), analysis_date=date(2025, 5, 31)),
            RiskAnalysis(id=2, customer_id=2, rating=RiskRating.AA,
                         probability_of_default=Decimal("0.008"), exposure_at_default=Decimal("6300000"),
                         loss_given_default=Decimal("0.35"), analysis_date=date(2025, 5, 31)),
        ]

    async def list_analyses(self, segment: str | None = None) -> list[RiskAnalysis]:
        return list(self._analyses)

    async def get_by_customer(self, customer_id: int) -> RiskAnalysis | None:
        return next((a for a in self._analyses if a.customer_id == customer_id), None)


class FakeOverdueRepository:
    async def overdue_customers(self, min_days: int = 0) -> list[OverdueCustomer]:
        rows = [
            OverdueCustomer(customer_id=3, customer_name="Sementes Boa Terra Ltda",
                            segment=Segment.AGRO, overdue_amount=Decimal("550000"),
                            max_days_overdue=122, installments_count=3),
        ]
        return [r for r in rows if r.max_days_overdue >= min_days]


class FakeCacheService:
    """Cache em memória para testes (substitui Redis)."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self._store.get(key)

    async def set(self, key: str, value: str, ttl: int) -> None:
        self._store[key] = value

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    async def close(self) -> None:
        pass


class FakeApprovalRepository:
    """Repositório de aprovações em memória para testes."""

    def __init__(self) -> None:
        self._store: dict[str, dict] = {}

    async def create_pending(self, thread_id: str, question: str, report: str, intent: str) -> str:
        import uuid
        approval_id = str(uuid.uuid4())
        self._store[approval_id] = {
            "id": approval_id, "thread_id": thread_id, "question": question,
            "report": report, "intent": intent, "status": "pending",
            "reviewer": None, "reviewer_notes": None,
        }
        return approval_id

    async def get_by_id(self, approval_id: str):
        data = self._store.get(approval_id)
        if not data:
            return None
        from datetime import datetime, UTC
        from banco_copilot.domain.models import ReportApproval
        return ReportApproval(
            id=data["id"], thread_id=data["thread_id"], question=data["question"],
            report=data["report"], intent=data["intent"], status=data["status"],
            reviewer=data["reviewer"], reviewer_notes=data["reviewer_notes"],
            created_at=datetime.now(UTC), reviewed_at=None,
        )

    async def approve(self, approval_id: str, reviewer: str, notes: str | None = None) -> bool:
        if approval_id not in self._store or self._store[approval_id]["status"] != "pending":
            return False
        self._store[approval_id].update({"status": "approved", "reviewer": reviewer, "reviewer_notes": notes})
        return True

    async def reject(self, approval_id: str, reviewer: str, notes: str | None = None) -> bool:
        if approval_id not in self._store or self._store[approval_id]["status"] != "pending":
            return False
        self._store[approval_id].update({"status": "rejected", "reviewer": reviewer, "reviewer_notes": notes})
        return True

    async def list_pending(self):
        from datetime import datetime, UTC
        from banco_copilot.domain.models import ReportApproval
        return [
            ReportApproval(
                id=d["id"], thread_id=d["thread_id"], question=d["question"],
                report=d["report"], intent=d["intent"], status=d["status"],
                reviewer=d["reviewer"], reviewer_notes=d["reviewer_notes"],
                created_at=datetime.now(UTC), reviewed_at=None,
            )
            for d in self._store.values() if d["status"] == "pending"
        ]


class FakeConversationRepository:
    def __init__(self) -> None:
        self.saved: list[dict] = []

    async def save_interaction(
        self, thread_id: str, question: str, answer: str, intent: str,
        customer_id: int | None = None,
    ) -> None:
        self.saved.append({
            "thread_id": thread_id, "question": question,
            "answer": answer, "intent": intent,
        })


# ─── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture
def settings() -> Settings:
    """Settings de teste: LLM e RAG desligados (caminho determinístico)."""
    return Settings(
        llm_enabled=False, openai_api_key=None, rag_enabled=False,
        ollama_enabled=False,
        langfuse_public_key=None, langfuse_secret_key=None,
        demo_username="analista", demo_password="copilot123",
        jwt_secret_key="test-secret",
    )


@pytest.fixture
def llm_service(settings: Settings) -> LLMService:
    return LLMService(settings)


@pytest.fixture
def skill_ctx(llm_service: LLMService) -> SkillContext:
    return SkillContext(
        customers=FakeCustomerRepository(),
        credit=FakeCreditRepository(),
        risk=FakeRiskRepository(),
        overdue=FakeOverdueRepository(),
        llm=llm_service,
        rag=None,
    )


@pytest.fixture
def graph_deps(settings: Settings, llm_service: LLMService, skill_ctx: SkillContext) -> GraphDependencies:
    return GraphDependencies(
        settings=settings,
        llm=llm_service,
        skill_ctx=skill_ctx,
        mcp_tool=McpTool(skill_ctx.customers, skill_ctx.credit, skill_ctx.risk),
        rag_tool=RagTool(settings),
        supervisor=SupervisorAgent(),
        sql_agent=SQLAgent(),
        risk_agent=RiskAgent(),
        report_agent=ReportAgent(),
        compliance_agent=ComplianceAgent(),
        mcp_agent=McpAgent(),
        conversation_repo=FakeConversationRepository(),
        approval_repo=FakeApprovalRepository(),
    )


import sqlite3
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

# Registra adaptador para que o sqlite possa lidar com o tipo Decimal do Python.
sqlite3.register_adapter(Decimal, lambda d: float(d))

SCHEMA = """
CREATE TABLE IF NOT EXISTS report_approvals (
    id             TEXT PRIMARY KEY,
    thread_id      TEXT,
    question       TEXT NOT NULL,
    report         TEXT NOT NULL,
    intent         TEXT,
    status         TEXT NOT NULL DEFAULT 'pending',
    reviewer       TEXT,
    reviewer_notes TEXT,
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at    TIMESTAMP
);

CREATE TABLE IF NOT EXISTS interaction_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id   VARCHAR(120),
    customer_id INTEGER,
    channel     VARCHAR(40) NOT NULL,
    question    TEXT NOT NULL,
    answer      TEXT,
    intent      VARCHAR(40),
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS customers (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    document             VARCHAR(20)  NOT NULL,
    name                 VARCHAR(160) NOT NULL,
    segment              VARCHAR(20)  NOT NULL CHECK (segment IN ('agro','corporate','pme','varejo')),
    relationship_manager VARCHAR(120) NOT NULL,
    city                 VARCHAR(120) NOT NULL,
    state                CHAR(2)      NOT NULL,
    annual_revenue       NUMERIC(16,2) NOT NULL DEFAULT 0,
    created_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS credit_operations (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id        INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    product            VARCHAR(120) NOT NULL,
    contracted_amount  NUMERIC(16,2) NOT NULL,
    outstanding_balance NUMERIC(16,2) NOT NULL,
    interest_rate      NUMERIC(6,2)  NOT NULL,
    status             VARCHAR(20)   NOT NULL CHECK (status IN ('ativa','liquidada','inadimplente','renegociada')),
    disbursement_date  DATE NOT NULL,
    maturity_date      DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_analysis (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id            INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    rating                 VARCHAR(2) NOT NULL CHECK (rating IN ('AA','A','B','C','D','E')),
    probability_of_default NUMERIC(6,4) NOT NULL,
    exposure_at_default    NUMERIC(16,2) NOT NULL,
    loss_given_default     NUMERIC(6,4) NOT NULL,
    analysis_date          DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS overdue_installments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    operation_id INTEGER NOT NULL REFERENCES credit_operations(id) ON DELETE CASCADE,
    customer_id  INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    due_date     DATE NOT NULL,
    amount       NUMERIC(16,2) NOT NULL,
    days_overdue INTEGER NOT NULL
);
"""

SEED = """
INSERT INTO customers (id, document, name, segment, relationship_manager, city, state, annual_revenue) VALUES
 (1,  '12.***.***/0001-90', 'Agro Vale Cooperativa',        'agro',      'Carla Menezes', 'Rio Verde',      'GO', 85000000.00),
 (2,  '23.***.***/0001-11', 'Frigorífico Sul S.A.',         'corporate', 'Bruno Tavares', 'Chapecó',        'SC', 240000000.00);

INSERT INTO credit_operations (id, customer_id, product, contracted_amount, outstanding_balance, interest_rate, status, disbursement_date, maturity_date) VALUES
 (1,  1,  'Custeio Agrícola',        2500000.00, 1850000.00, 9.50,  'ativa',         '2024-03-15', '2026-03-15'),
 (2,  1,  'Capital de Giro',         1200000.00,  900000.00, 14.20, 'ativa',         '2024-09-01', '2025-09-01'),
 (3,  2,  'Financiamento Industrial',6000000.00, 4200000.00, 11.80, 'ativa',         '2023-11-20', '2028-11-20');

INSERT INTO risk_analysis (id, customer_id, rating, probability_of_default, exposure_at_default, loss_given_default, analysis_date) VALUES
 (1,  1,  'A',  0.0150, 2750000.00, 0.40, '2025-05-31'),
 (2,  2,  'AA', 0.0080, 6300000.00, 0.35, '2025-05-31');

INSERT INTO overdue_installments (id, operation_id, customer_id, due_date, amount, days_overdue) VALUES
 (1, 1,  1, '2025-02-15', 220000.00, 122),
 (2, 3,  2, '2025-03-15', 180000.00, 93);
"""


@pytest.fixture
async def db_session():
    """Cria banco SQLite em memória, aplica schema/seed e entrega uma sessão."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async_session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        for stmt in SCHEMA.split(";"):
            if stmt.strip():
                await conn.execute(text(stmt))
        for stmt in SEED.split(";"):
            if stmt.strip():
                await conn.execute(text(stmt))

    async with async_session() as session:
        yield session

    await engine.dispose()

