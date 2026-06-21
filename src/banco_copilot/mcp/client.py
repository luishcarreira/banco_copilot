"""Cliente MCP de demonstração: consome o servidor MCP via protocolo (stdio).

Mostra como um cliente externo (ou o próprio copilot) descobre e invoca as ferramentas
expostas por ``banco_copilot.mcp.server``. No request path do copilot usamos a tool
in-process (``tools/mcp_tool.py``) por robustez; este cliente demonstra o consumo real via
protocolo MCP e pode ser usado em testes de integração quando o pacote ``mcp`` está presente.
"""

from __future__ import annotations

import sys
from typing import Any


async def call_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    """Sobe o servidor MCP via stdio, chama uma ferramenta e retorna o resultado."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "banco_copilot.mcp.server"],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
            return result


async def list_tools() -> list[str]:
    """Lista os nomes das ferramentas expostas pelo servidor MCP."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "banco_copilot.mcp.server"],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            return [t.name for t in tools.tools]
