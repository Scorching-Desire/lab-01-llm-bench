"""Measure one tool-free model call per task on the frozen dataset."""
import argparse
import platform
from importlib.metadata import version
from uuid import uuid4

from bench import agent_model, data
from bench.agent_config import BASELINE_SYSTEM, REFUSAL, SEED, TASKS
from bench.agent_eval import payload_from, verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", default=TASKS)
    parser.add_argument("--split", choices=("dev", "test"), default="test")
    parser.add_argument("--out")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    out = args.out or f"results/lab4/00-baseline-{args.split}-native.jsonl"
    previous = data.read_rows(out)
    params = dict(agent_model.OPTIONS, seed=args.seed, think=False)
    conditions = dict(dataset_sha256=data.sha256_file(args.tasks), model_requested=agent_model.MODEL, api=agent_model.API,
                      params=params, seed=args.seed, mode="baseline", **agent_model.identity())
    if any(any(row.get(k) != v for k, v in conditions.items()) for row in previous):
        parser.error("existing results have different conditions")
    run_id = uuid4().hex
    sha = data.git_sha()
    for task in data.read_rows(args.tasks):
        if task["split"] != args.split:
            continue
        row = data.new_row(**conditions, run_id=run_id, ts=data.utc_now(), git_sha=sha,
                           id=task["id"], tags=task["tags"], split=task["split"],
                           attempt=1 + sum(r["id"] == task["id"] for r in previous),
                           python=platform.python_version(), httpx=version("httpx"),
                           steps=1, calls=0, usd=0.0)
        try:
            turn = agent_model.chat([{"role": "system", "content": BASELINE_SYSTEM},
                                     {"role": "user", "content": task["input"]}], seed=args.seed)
            result = turn["text"]
            row.update(correct=verdict(task, result, payload_from(result)), output_raw=result,
                       stop_reason="refused" if (result or "").strip() == REFUSAL else "done",
                       tokens_in=turn["tokens_in"], tokens_out=turn["tokens_out"],
                       latency_ms=turn["latency_ms"], model_reported=turn["model"],
                       finish_reason=turn["finish_reason"])
        except Exception as exc:
            row.update(error_type=type(exc).__name__, error=str(exc), stop_reason="refused", correct=False)
        data.append_row(out, row)
        print(task["id"], row["correct"], row.get("latency_ms"), row["error_type"], flush=True)


if __name__ == "__main__":
    main()
