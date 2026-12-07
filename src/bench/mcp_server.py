"""Local stdio MCP facade over the same traced Lab 04 contracts."""
import json
from pathlib import Path
from uuid import uuid4

from mcp.server import MCPServer
from mcp.server.mcpserver.tools.base import Tool

from bench import data
from bench.agent_config import NEVER, SNAPSHOT
from bench.agent_tools import ToolContext, specs


def create_server(context):
    def read_receipts(ids: list[str]) -> str:
        return invoke("read_receipts", {"ids": ids})

    def sum_receipts(amounts: list[str]) -> str:
        return invoke("sum_receipts", {"amounts": amounts})

    def write_artifact(file: str, payload: dict) -> str:
        return invoke("write_artifact", {"file": file, "payload": payload})

    def invoke(name, args):
        return context.call(name, json.dumps(args, ensure_ascii=False), step=0)[0]

    functions = {fn.__name__: fn for fn in (read_receipts, sum_receipts, write_artifact)}
    tools = []
    for entry in specs():
        spec = entry["function"]
        tool = Tool.from_function(functions[spec["name"]], description=spec["description"], structured_output=False)
        tools.append(tool.model_copy(update={"parameters": spec["parameters"]}))
    return MCPServer("lab4-agent-tools", version="1", tools=tools)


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
