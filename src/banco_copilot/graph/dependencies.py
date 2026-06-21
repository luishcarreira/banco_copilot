"""Contêiner de dependências injetadas no grafo.

Agrupa tudo que os nós/agentes precisam para uma execução: o contexto de skills (repos +
LLM + RAG), a tool MCP, a tool RAG, o serviço de LLM e as instâncias dos agentes. É montado
por request (com a sessão de banco daquela request) e passado ao ``build_graph``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing import Any

from banco_copilot.agents.compliance_agent import ComplianceAgent
from banco_copilot.agents.guardrail_agent import GuardrailAgent
from banco_copilot.agents.mcp_agent import McpAgent
from banco_copilot.agents.report_agent import ReportAgent
from banco_copilot.agents.risk_agent import RiskAgent
from banco_copilot.agents.sql_agent import SQLAgent
from banco_copilot.agents.supervisor_agent import SupervisorAgent
from banco_copilot.config import Settings
from banco_copilot.repositories.approval_repository import ApprovalRepository
from banco_copilot.repositories.conversation_repository import ConversationRepository
from banco_copilot.services.llm_service import LLMService
from banco_copilot.skills.base import SkillContext
from banco_copilot.tools.mcp_tool import McpTool
from banco_copilot.tools.rag_tool import RagTool


@dataclass
class GraphDependencies:
    """Dependências de uma execução do grafo."""

    settings: Settings
    llm: LLMService
    skill_ctx: SkillContext
    mcp_tool: McpTool
    rag_tool: RagTool

    supervisor: SupervisorAgent
    sql_agent: SQLAgent
    risk_agent: RiskAgent
    report_agent: ReportAgent
    compliance_agent: ComplianceAgent
    mcp_agent: McpAgent
    guardrail_agent: GuardrailAgent = field(default_factory=GuardrailAgent)
    checkpointer: Any = None
    conversation_repo: ConversationRepository | None = None
    approval_repo: ApprovalRepository | None = None

