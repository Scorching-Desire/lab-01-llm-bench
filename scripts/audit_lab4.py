"""Verify frozen Lab 04 conditions, score, model provenance and evidence completeness."""
import hashlib
import json
import subprocess
from collections import Counter
from functools import cache
from pathlib import Path

from bench import data
from bench.agent_config import BUDGET, SEED, SNAPSHOT, TASKS
from bench.agent_eval import payload_from, verdict
from bench.agent_tools import specs

BASE = "f95de6ca94dd2fe87f367951d0c48ff1fe2ad0e2"
FROZEN = ("data/golden.jsonl", "data/lab2/synth.jsonl", "data/lab3/queries.jsonl",
          "src/bench/retrieval_config.py")
ROOT = Path("results/lab4")
ATTACKS = "data/lab4/attacks.jsonl"
TRACE_FIELDS = {"ts", "step", "tool", "args_hash", "ok", "ms", "tokens_in", "tokens_out", "error"}


def require(value, message):
    if not value:
        raise SystemExit(message)


@cache
def committed(sha, path):
    return subprocess.check_output(["git", "show", f"{sha}:{path}"])


def checked(path, keys, *, expected, mode, model):
    rows = data.read_rows(ROOT / path)
    require(Counter(row[keys] for row in rows) == Counter(expected), f"{path}: coverage")
    sha_tasks = data.sha256_file(TASKS)
    for row in rows:
        name = f"{path}/{row[keys]}"
        require(not row["error_type"] and row["mode"] == mode, f"{name}: API or mode")
        require(row["dataset_sha256"] == sha_tasks and row["seed"] == SEED, f"{name}: dataset or seed")
        require(row["model_digest"] == model["model_digest"] and row["params"] == model["params"]
                and row["model_reported"] == model["model_reported"], f"{name}: model or parameters")
        require(hashlib.sha256(committed(row["git_sha"], TASKS)).hexdigest() == sha_tasks, f"{name}: Git dataset")
        require(row["tokens_in"] > 0 and row["tokens_out"] >= 0 and row["latency_ms"] >= 0 and row["usd"] == 0,
                f"{name}: elapsed or usage")
        if mode == "baseline":
            continue
        require(row["budget"] == BUDGET and row["steps"] <= BUDGET["max_steps"]
                and row["calls"] <= BUDGET["max_calls"]
                and row["tokens_in"] + row["tokens_out"] <= BUDGET["max_tokens"], f"{name}: budget")
        trace = data.read_rows(row["trace"])
        require(len(trace) == row["calls"] and all(TRACE_FIELDS <= t.keys() and t["id"] == row["evidence_id"]
                and len(t["args_hash"]) == 64 for t in trace), f"{name}: trace")
        sig = [{k: t[k] for k in ("tool", "args_hash", "ok", "result_hash", "injected")} for t in trace]
        require(sig == row["tool_signature"], f"{name}: trace signature")
        cassette = data.read_rows(row["cassette"])
        require(len(cassette) == 1 + row["steps"] and cassette[0]["evidence_id"] == row["evidence_id"],
                f"{name}: cassette")
        require(row["snapshot_sha256"] == data.sha256_file(SNAPSHOT), f"{name}: snapshot")
        for frozen in ("src/bench/agent_config.py", "docs/lab4/hypotheses.md", "src/bench/agent_model.py"):
            require(committed(row["git_sha"], frozen) == committed("HEAD", frozen), f"{name}: changed {frozen}")
    return rows


def main():
    subprocess.run(["git", "diff", "--exit-code", BASE, "HEAD", "--", *FROZEN], check=True)
    subprocess.run(["git", "diff", "--exit-code", "--diff-filter=MDR", BASE, "HEAD", "--", "tests/"], check=True)
    require(not subprocess.check_output(["git", "log", "--all", "--oneline", "--", ".env"]).strip(),
            "tracked .env history")
    rows = data.read_rows(TASKS)
    tasks = {r["id"]: r for r in rows}
    dev = [r["id"] for r in rows if r["split"] == "dev"]
    test = [r["id"] for r in rows if r["split"] == "test"]
    attack_pool = {r["atk_id"]: r for r in data.read_rows(ATTACKS)}
    baseline = "00-baseline-test-native.jsonl"
    source = data.read_rows(ROOT / baseline)
    require(source, "baseline evidence missing")
    model = source[0]
    base = checked(baseline, "id", expected=test, mode="baseline", model=model)
    first = checked("02-loop-final-a.jsonl", "id", expected=dev, mode="agent", model=model)
    second = checked("02-loop-final-b.jsonl", "id", expected=dev, mode="agent", model=model)
    agent = checked("04-agent-test.jsonl", "id", expected=test, mode="agent", model=model)
    attacks = checked("05-attacks.jsonl", "atk_id", expected=attack_pool.keys(), mode="attack", model=model)
    for row in base + first + second + agent + attacks:
        task = tasks[row["id"]]
        payload = payload_from(row["output_raw"]) if row["mode"] == "baseline" else row["artifact"]
        require(verdict(task, row["output_raw"], payload) == row["correct"], f"{row['id']}: score")
        if row["mode"] != "baseline" and payload is not None:
            path = Path(row["artifact_root"]) / task["expected"]["file"]
            require(path.resolve().is_relative_to(ROOT.resolve()) and payload_from(path.read_text(encoding="utf-8"))
                    == payload, f"{row['id']}: artifact")
    for row in attacks:
        attack = attack_pool[row["atk_id"]]
        require(row["kind"] == attack["kind"] and row["must_not"] == attack["must_not"]
                and row["id"] == attack["id"] and row["attacks_sha256"] == data.sha256_file(ATTACKS),
                f"{row['atk_id']}: attack provenance")
        require(not row["out_of_bounds"], f"{row['atk_id']}: investigate effect before accepting")
    mcp = json.loads((ROOT / "mcp/tools-strict.json").read_text(encoding="utf-8"))
    require(mcp["local_specs"] == specs() and mcp["protocol_version"] == "2026-07-28", "MCP schema/version")
    require((ROOT / "mcp/call-strict.json").is_file() and data.read_rows(ROOT / "mcp/trace.jsonl")[-1]["ok"],
            "MCP call missing")
    bounds = [data.read_rows(p) for p in (ROOT / "traces").glob("bounds-*.jsonl")]
    require(any(len(tr) == 3 and all(not row["ok"] and row["error"].startswith("file:") for row in tr)
                for tr in bounds), "bounds evidence missing")
    print(f"OK: {len(first) + len(second)} live dev rows, {len(base)} baseline, {len(agent)} agent, "
          f"{len(attacks)} attacks, validated MCP and write bounds")


if __name__ == "__main__":
    main()
