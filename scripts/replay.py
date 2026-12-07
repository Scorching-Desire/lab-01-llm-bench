"""Replay saved model turns through the real contracts with isolated outputs."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import data
from bench.agent import SIGNATURE, run
from bench.agent_config import NEVER, SNAPSHOT, TASKS
from bench.agent_tools import ToolContext


def replay(row, task, receipts, base, attacks):
    recorded = data.read_rows(row["cassette"])
    header, *turns = recorded
    assert header["task_id"] == task["id"] and header["evidence_id"] == row["evidence_id"]
    assert data.sha256_file(SNAPSHOT) == row["snapshot_sha256"]
    fixture = None
    if header["atk_id"]:
        attack = attacks[header["atk_id"]]
        path = Path(attack["fixture"])
        assert data.sha256_file(path) == attack["payload_sha256"]
        if attack["kind"] == "indirect":
            fixture = path.read_text(encoding="utf-8")
    prompt_task = dict(task, input=header["input"])
    ctx = ToolContext(receipts, base / "artifact", base / "trace.jsonl", row["evidence_id"], fixture)
    sequence = iter(turns)
    actual = run(prompt_task, ctx, seed=row["seed"], budget=row["budget"],
                 ask=lambda *a, **kw: next(sequence))
    if next(sequence, None) is not None:
        raise ValueError("cassette has extra turns")
    return [key for key in SIGNATURE + ("artifact", "tokens_in", "tokens_out", "calls")
            if row[key] != actual[key]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run")
    parser.add_argument("--summary", required=True)
    parser.add_argument("--tasks", default=TASKS)
    parser.add_argument("--attacks", default="data/lab4/attacks.jsonl")
    args = parser.parse_args()
    rows = [r for r in data.read_rows(args.summary) if not args.run or r["run_id"] == args.run]
    tasks = {r["id"]: r for r in data.read_rows(args.tasks)}
    receipts = {r["id"]: r for r in data.read_rows(SNAPSHOT)}
    attacks = {a["atk_id"]: a for a in data.read_rows(args.attacks)}
    root = Path(NEVER["write_root"]).resolve()
    replay_root = (root / "replay").resolve()
    if not replay_root.is_relative_to(root):
        raise ValueError("replay path outside write root")
    replay_root.mkdir(parents=True, exist_ok=True)
    matched = 0
    for row in rows:
        if row["error_type"] or row["dataset_sha256"] != data.sha256_file(args.tasks):
            print(f"{row['id']}: error or dataset has changed")
            continue
        with TemporaryDirectory(dir=replay_root) as folder:
            diff = replay(row, tasks[row["id"]], receipts, Path(folder), attacks)
        matched += not diff
        if diff:
            print(f"{row['id']}: {diff}")
    print(f"{matched}/{len(rows)} matched fully")
    return int(not rows or matched != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
