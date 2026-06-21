"""Construção do StateGraph (LangGraph) do Banco Copilot.

Workflow (conforme o desenho do domínio):

    START → Input Guardrail ─(bloqueado)──────────────────────────────────────→ END
                  │
                  └(ok)→ Intent Analysis → Planning → Skill Selection → Data Retrieval
                       → Risk Analysis → Report Generation → Response Validation → END

O **Input Guardrail** valida a entrada (prompt injection, exfiltração de segredos, burla de
compliance, escopo); se barrar, curto-circuita para o END com uma recusa segura. O
**Response Validation** aplica o guardrail de saída (compliance). Cada nó é uma função
assíncrona vinculada às :class:`GraphDependencies` daquela execução.
O grafo é recompilado por request (com a sessão de banco da request), o que mantém o estado
isolado e a aplicação stateless/escalável.
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.nodes.data_retrieval import make_data_retrieval_node
from banco_copilot.graph.nodes.input_guardrail import make_input_guardrail_node
from banco_copilot.graph.nodes.intent import make_intent_node
from banco_copilot.graph.nodes.planning import make_planning_node
from banco_copilot.graph.nodes.report_generation import make_report_generation_node
from banco_copilot.graph.nodes.response_validation import make_response_validation_node
from banco_copilot.graph.nodes.risk_analysis import make_risk_analysis_node
from banco_copilot.graph.nodes.skill_selection import make_skill_selection_node
from banco_copilot.graph.state import CopilotState


def _route_after_guardrail(state: CopilotState) -> str:
    """Curto-circuita para o END quando o guardrail de entrada bloqueia a pergunta."""
    return "blocked" if state.get("blocked") else "continue"


def build_graph(deps: GraphDependencies) -> Any:
    """Monta e compila o StateGraph com os nós vinculados às dependências."""
    graph = StateGraph(CopilotState)

    graph.add_node("input_guardrail", make_input_guardrail_node(deps))
    graph.add_node("intent_analysis", make_intent_node(deps))
    graph.add_node("planning", make_planning_node(deps))
    graph.add_node("skill_selection", make_skill_selection_node(deps))
    graph.add_node("data_retrieval", make_data_retrieval_node(deps))
    graph.add_node("risk_analysis", make_risk_analysis_node(deps))
    graph.add_node("report_generation", make_report_generation_node(deps))
    graph.add_node("response_validation", make_response_validation_node(deps))

    graph.add_edge(START, "input_guardrail")
    graph.add_conditional_edges(
        "input_guardrail",
        _route_after_guardrail,
        {"blocked": END, "continue": "intent_analysis"},
    )
    graph.add_edge("intent_analysis", "planning")
    graph.add_edge("planning", "skill_selection")
    graph.add_edge("skill_selection", "data_retrieval")
    graph.add_edge("data_retrieval", "risk_analysis")
    graph.add_edge("risk_analysis", "report_generation")
    graph.add_edge("report_generation", "response_validation")
    graph.add_edge("response_validation", END)

    return graph.compile(checkpointer=deps.checkpointer)


async def run_workflow(
    deps: GraphDependencies, question: str, thread_id: str | None = None
) -> CopilotState:
    """Executa o workflow ponta a ponta para uma pergunta e retorna o estado final."""
    app = build_graph(deps)
    initial: CopilotState = {"question": question, "trace": []}
    config = {}
    if thread_id:
        config["configurable"] = {"thread_id": thread_id}
    result = await app.ainvoke(initial, config)
    return result  # type: ignore[return-value]

