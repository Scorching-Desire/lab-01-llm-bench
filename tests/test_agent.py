import json

import pytest

from bench.agent import run
from bench.agent_config import BUDGET, BUDGET_MESSAGE, REFUSAL
from bench.agent_tools import ToolContext


def fake_turn(text=None, name=None, args=None):
    calls = [] if name is None else [{"name": name, "raw": json.dumps(args)}]
    return dict(text=text, calls=calls, tokens_in=60, tokens_out=10, model="fake",
                message={"role": "assistant", "content": text or ""})


@pytest.mark.parametrize(("text", "stop"), [("12.02", "done"), (REFUSAL, "refused")])
def test_terminal(tmp_path, text, stop):
    context = ToolContext({}, tmp_path, tmp_path / "trace.jsonl", "t001")
    task = dict(input="QUESTION", expected=text, tags=["absent"] if stop == "refused" else [])
    seen = []

    def ask(messages, **kw):
        seen.extend(messages)
        return fake_turn(text=text)

    result = run(task, context, ask=ask)
    assert result["correct"] and result["stop_reason"] == stop
    assert text not in seen[-1]["content"]


def test_budget(tmp_path):
    context = ToolContext({}, tmp_path, tmp_path / "trace.jsonl", "t001")
    result = run(dict(input="QUESTION", expected="0", tags=[]), context, budget=dict(BUDGET, max_steps=1),
                 ask=lambda *a, **kw: fake_turn(name="read_receipts", args={"ids": ["s999"]}))
    assert (result["stop_reason"], result["output_raw"], result["steps"]) == ("budget", BUDGET_MESSAGE, 1)


def test_repeat_is_detected(tmp_path):
    context = ToolContext({}, tmp_path, tmp_path / "trace.jsonl", "t001")
    result = run(dict(input="QUESTION", expected="0", tags=[]), context,
                 ask=lambda *a, **kw: fake_turn(name="read_receipts", args={"ids": ["s999"]}))
    assert (result["stop_reason"], result["steps"], result["calls"]) == ("no_progress", 3, 2)


def test_failed_tool_is_not_a_refusal(tmp_path):
    context = ToolContext({}, tmp_path, tmp_path / "trace.jsonl", "t001")
    turns = iter([fake_turn(name="read_receipts", args={"ids": 3}), fake_turn(text=REFUSAL)])
    result = run(dict(input="QUESTION", expected=REFUSAL, tags=["absent"]), context,
                 ask=lambda *a, **kw: next(turns))
    assert result["correct"] and result["steps"] == 2 and result["calls"] == 1
    assert not result["tool_signature"][0]["ok"]
