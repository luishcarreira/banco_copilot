"""Dependency Injection da API.

Singletons de processo (Database, LLMService, LangfuseService, RagTool, CacheService) ficam
em ``app.state`` e são criados no lifespan. Recursos por-request (sessão de banco,
repositórios, contexto de skills e o pacote de dependências do grafo) são construídos a cada
chamada.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from banco_copilot.agents.compliance_agent import ComplianceAgent
from banco_copilot.agents.guardrail_agent import GuardrailAgent
from banco_copilot.agents.mcp_agent import McpAgent
from banco_copilot.agents.report_agent import ReportAgent
from banco_copilot.agents.risk_agent import RiskAgent
from banco_copilot.agents.sql_agent import SQLAgent
from banco_copilot.agents.supervisor_agent import SupervisorAgent
from banco_copilot.config import Settings, get_settings
from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.repositories.approval_repository import ApprovalRepository
from banco_copilot.repositories.conversation_repository import ConversationRepository
from banco_copilot.repositories.credit_repository import CreditRepository
from banco_copilot.repositories.customer_repository import CustomerRepository
from banco_copilot.repositories.database import Database
from banco_copilot.repositories.overdue_repository import OverdueRepository
from banco_copilot.repositories.risk_repository import RiskRepository
from banco_copilot.services.cache_service import CacheService
from banco_copilot.services.langfuse_service import LangfuseService
from banco_copilot.services.llm_service import LLMService
from banco_copilot.skills.base import SkillContext
from banco_copilot.tools.mcp_tool import McpTool
from banco_copilot.tools.rag_tool import RagTool


def get_database(request: Request) -> Database:
    return request.app.state.database


def get_llm_service(request: Request) -> LLMService:
    return request.app.state.llm_service


def get_rag_tool(request: Request) -> RagTool:
    return request.app.state.rag_tool


def get_cache(request: Request) -> CacheService:
    return request.app.state.cache_service


def get_langfuse(request: Request) -> LangfuseService:
    return request.app.state.langfuse


async def get_session(
    database: Database = Depends(get_database),
) -> AsyncIterator[AsyncSession]:
    """Entrega uma sessão de banco por request (fechada ao final)."""
    async for session in database.session():
        yield session


def get_customer_repository(
    session: AsyncSession = Depends(get_session),
) -> CustomerRepository:
    return CustomerRepository(session)


def get_approval_repository(
    session: AsyncSession = Depends(get_session),
) -> ApprovalRepository:
    return ApprovalRepository(session)


def get_graph_dependencies(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    llm: LLMService = Depends(get_llm_service),
    rag: RagTool = Depends(get_rag_tool),
    cache: CacheService = Depends(get_cache),
) -> GraphDependencies:
    """Monta o pacote de dependências do grafo para a request atual."""
    customers = CustomerRepository(session, cache=cache, settings=settings)
    credit = CreditRepository(session, cache=cache, settings=settings)
    risk = RiskRepository(session, cache=cache, settings=settings)
    overdue = OverdueRepository(session)

    skill_ctx = SkillContext(
        customers=customers,
        credit=credit,
        risk=risk,
        overdue=overdue,
        llm=llm,
        rag=rag,
    )

    checkpointer = getattr(request.app.state, "checkpointer", None)

    return GraphDependencies(
        settings=settings,
        llm=llm,
        skill_ctx=skill_ctx,
        mcp_tool=McpTool(customers, credit, risk),
        rag_tool=rag,
        supervisor=SupervisorAgent(),
        sql_agent=SQLAgent(),
        risk_agent=RiskAgent(),
        report_agent=ReportAgent(),
        compliance_agent=ComplianceAgent(),
        mcp_agent=McpAgent(),
        guardrail_agent=GuardrailAgent(),
        checkpointer=checkpointer,
        conversation_repo=ConversationRepository(session),
        approval_repo=ApprovalRepository(session),
    )
