"""Local stdio MCP facade over the same traced Lab 04 contracts."""
import json
from pathlib import Path
from uuid import uuid4

from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent, Tool

from bench import data
from bench.agent_config import NEVER, SNAPSHOT
from bench.agent_tools import ToolContext, specs


class ContractServer(MCPServer):
    def __init__(self, tool_context):
        self.tool_context = tool_context
        super().__init__("lab4-agent-tools", version="1")

    async def list_tools(self):
        return [Tool(name=spec["name"], description=spec["description"], input_schema=spec["parameters"])
                for spec in (row["function"] for row in specs())]

    async def call_tool(self, name, arguments, context=None):
        # Dispatch raw arguments, before SDK coercion can drop unknown fields.
        text, trace = self.tool_context.call(name, json.dumps(arguments, ensure_ascii=False), step=0)
        return CallToolResult(content=[TextContent(type="text", text=text)], is_error=not trace["ok"])


def create_server(context):
    return ContractServer(context)


def main():
    root = Path(NEVER["write_root"]).resolve()
    artifacts = (root / "artifacts" / f"mcp-{uuid4().hex}").resolve()
    trace = (root / "mcp" / "trace.jsonl").resolve()
    if not artifacts.is_relative_to(root) or not trace.is_relative_to(root):
        raise ValueError("MCP evidence must stay under results/lab4")
    receipts = {r["id"]: r for r in data.read_rows(SNAPSHOT)}
    create_server(ToolContext(receipts, artifacts, trace, "mcp")).run()


if __name__ == "__main__":
    main()
