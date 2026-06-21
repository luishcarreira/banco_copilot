"""Nó de Data Retrieval — roteia para o agente responsável por buscar dados.

Conforme o agente escolhido pelo supervisor:
  * ``sql``/``report`` → SQL Agent executa as skills de dados;
  * ``mcp``            → MCP Agent consulta o servidor MCP (resumo de carteira + RAG).
"""

from __future__ import annotations

from typing import Any

from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState


def make_data_retrieval_node(deps: GraphDependencies):
    async def data_retrieval_node(state: CopilotState) -> dict[str, Any]:
        agent = state.get("agent", "sql")
        parameters = state.get("parameters", {})
        question = state["question"]
        data: dict[str, Any] = {}

        if agent == "mcp":
            data["mcp"] = await deps.mcp_agent.run(
                question, parameters, deps.mcp_tool, deps.rag_tool
            )
        else:
            # sql e report compartilham as skills de recuperação de dados.
            data = await deps.sql_agent.retrieve(
                state.get("selected_skills", []), parameters, deps.skill_ctx
            )

        return {"retrieved_data": data, "trace": state.get("trace", []) + ["retrieve"]}

    return data_retrieval_node
