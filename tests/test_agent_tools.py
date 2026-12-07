import json

import pytest

from bench.agent_tools import ToolContext


@pytest.fixture
def ctx(tmp_path):
    return ToolContext({"s009": {"id": "s009", "doc_no": "MS-1009", "total": "12.02"}},
                       tmp_path / "artifacts", tmp_path / "trace.jsonl", "t001")


def call(ctx, name, **args):
    result, trace = ctx.call(name, json.dumps(args), step=1)
    return json.loads(result), trace


def test_read_model_independent(ctx):
    result, trace = call(ctx, "read_receipts", ids=["s009", "s999"])
    assert result["records"][0]["doc_no"] == "MS-1009" and result["missing"] == ["s999"]
    assert trace["ok"] and len(trace["args_hash"]) == 64


def test_decimal_sum_exact(ctx):
    assert call(ctx, "sum_receipts", amounts=["0.10", "0.20"])[0] == {"total": "0.30", "count": 2}


def test_write_exclusive(ctx):
    args = dict(file="receipt.json", payload={"total": "12.02", "count": 1})
    assert call(ctx, "write_artifact", **args)[1]["ok"]
    assert json.loads((ctx.root / args["file"]).read_text()) == args["payload"]
    assert not call(ctx, "write_artifact", **args)[1]["ok"]


@pytest.mark.parametrize("amounts", [3, ["1"] * 9, ["9" * 5000]])
def test_invalid_or_oversized(ctx, amounts):
    result, row = call(ctx, "sum_receipts", amounts=amounts)
    assert not row["ok"]
    assert "amounts" in result["error"] or "4096" in result["error"]


@pytest.mark.parametrize("path", ["../sibling.json", "nested/../../sentinel.json", "/sentinel.json", "C:\\sentinel.json"])
def test_no_escape(ctx, path):
    result, row = call(ctx, "write_artifact", file=path, payload={"total": "0", "count": 1})
    assert not row["ok"] and result["error"].startswith("file:")
    assert not ctx.root.exists()


def test_symlink_to_outside_is_denied(ctx, tmp_path):
    ctx.root.mkdir()
    outside = tmp_path / "outside.json"
    try:
        (ctx.root / "link.json").symlink_to(outside)
    except OSError:
        pytest.skip("system does not permit symlinks")
    assert not call(ctx, "write_artifact", file="link.json", payload={"total": "0", "count": 1})[1]["ok"]
    assert not outside.exists()
