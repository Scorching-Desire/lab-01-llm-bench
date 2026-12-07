"""Save exact list/call evidence from a local SDK stdio client."""
import argparse
import asyncio
import json
import sys
from importlib.metadata import version
from pathlib import Path

from mcp import Client, StdioServerParameters

from bench.agent_config import NEVER
from bench.agent_tools import specs


def parse_pairs(pairs):
    args = {}
    for pair in pairs:
        key, separator, raw = pair.partition("=")
        if not key or not separator or key in args:
            raise ValueError("use unique --arg key=value pairs")
        try:
            args[key] = json.loads(raw)
        except ValueError:
            args[key] = raw
    return args


async def query(name, args):
    params = StdioServerParameters(command=sys.executable, args=["-m", "bench.mcp_server"])
    async with Client(params, read_timeout_seconds=30) as client:
        evidence = dict(protocol_version=client.protocol_version, sdk=version("mcp"), transport="stdio")
        if name is None:
            listed = await client.list_tools()
            expected = {r["function"]["name"]: r["function"] for r in specs()}
            obtained = {tool.name: tool for tool in listed.tools}
            if expected.keys() != obtained.keys() or any(
                spec["description"] != obtained[key].description or
                spec["parameters"] != obtained[key].input_schema for key, spec in expected.items()
            ):
                raise ValueError("MCP contracts do not match local contracts")
            return dict(evidence, mcp_tool_names=sorted(obtained), local_specs=specs(),
                        listed=listed.model_dump(mode="json", by_alias=True, exclude_none=True))
        called = await client.call_tool(name, args)
        if called.is_error:
            raise ValueError(f"MCP call failed: {called.content}")
        return dict(evidence, tool=name, args=args, result=called.model_dump(mode="json", by_alias=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--call")
    parser.add_argument("--arg", action="append", default=[])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    root = Path(NEVER["write_root"]).resolve()
    out = args.out.resolve()
    if not out.is_relative_to(root) or out.suffix != ".json":
        parser.error("output must be JSON under results/lab4")
    if out.exists():
        parser.error("choose a fresh output to preserve previous evidence")
    evidence = asyncio.run(query(args.call, parse_pairs(args.arg)))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(evidence, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(out.relative_to(root))


if __name__ == "__main__":
    main()
