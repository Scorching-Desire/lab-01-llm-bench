import asyncio
import json
import socket
import sys

import pytest
from mcp import Client

from bench.agent_tools import ToolContext, specs
from bench.mcp_server import create_server

ORIGINAL_CONNECT = socket.socket.connect


@pytest.fixture
def windows_loopback(monkeypatch):
    if sys.platform != "win32":
        return
    # A Windows selector loop creates a local socket pair for its own wakeups.
    guarded = socket.socket.connect

    def connect(sock, addr):
        if isinstance(addr, tuple) and addr[0] in {"127.0.0.1", "::1"}:
            return ORIGINAL_CONNECT(sock, addr)
        return guarded(sock, addr)

    monkeypatch.setattr(socket.socket, "connect", connect)


def test_mcp_contracts_and_direct_parity(tmp_path, windows_loopback):
    receipts = {"s009": {"id": "s009", "doc_no": "MS-1009", "total": "1.25"}}
    mcp = ToolContext(receipts, tmp_path / "mcp", tmp_path / "mcp.jsonl", "t001")
    direct = ToolContext(receipts, tmp_path / "direct", tmp_path / "direct.jsonl", "t001")
    probes = {
        "read_receipts": {"ids": ["s009"]},
        "sum_receipts": {"amounts": ["1.25", "1.75"]},
        "write_artifact": {"file": "receipt.json", "payload": {"total": "3.00", "count": 2}},
    }

    async def verify():
        async with Client(create_server(mcp)) as client:
            listed = await client.list_tools()
            actual = {t.name: (t.description, t.input_schema) for t in listed.tools}
            wanted = {f["name"]: (f["description"], f["parameters"]) for f in
                      (entry["function"] for entry in specs())}
            assert actual == wanted
            assert ".env" not in str(actual) and "api_key" not in str(actual)
            for name, args in probes.items():
                call = await client.call_tool(name, args)
                assert not call.is_error
                assert call.content[0].text == direct.call(name, json.dumps(args), step=0)[0]
            extra = {"amounts": ["1"], "unused": "synthetic"}
            rejected = await client.call_tool("sum_receipts", extra)
            result, trace = direct.call("sum_receipts", json.dumps(extra), step=0)
            assert rejected.is_error and not trace["ok"] and rejected.content[0].text == result

    asyncio.run(verify())
