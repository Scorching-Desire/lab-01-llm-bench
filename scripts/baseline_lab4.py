"""Measure one tool-free model call per task on the frozen dataset."""
import argparse
import platform
from importlib.metadata import version
from uuid import uuid4

from bench import clients, data, models
from bench.agent_config import ALIAS, BASELINE_SYSTEM, REFUSAL, SEED, TASKS
from bench.agent_eval import payload_from, verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", default=TASKS)
    parser.add_argument("--split", choices=("dev", "test"), default="test")
    parser.add_argument("--out")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    out = args.out or f"results/lab4/00-baseline-{args.split}.jsonl"
    previous = data.read_rows(out)
    spec = models.get(ALIAS)
    params = dict(spec.params, seed=args.seed, num_ctx=spec.num_ctx, timeout=90)
    conditions = dict(dataset_sha256=data.sha256_file(args.tasks), model_requested=spec.model,
                      params=params, seed=args.seed, mode="baseline")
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
                           python=platform.python_version(), openai=version("openai"),
                           steps=1, calls=0, usd=0.0)
        try:
            turn = clients.chat(ALIAS, [{"role": "system", "content": BASELINE_SYSTEM},
                                        {"role": "user", "content": task["input"]}], **params)
            row.update(correct=verdict(task, turn.text, payload_from(turn.text)), output_raw=turn.text,
                       stop_reason="refused" if (turn.text or "").strip() == REFUSAL else "done",
                       tokens_in=turn.usage.input, tokens_out=turn.usage.output,
                       latency_ms=turn.latency_ms, model_reported=turn.model_reported)
        except Exception as exc:
            row.update(error_type=type(exc).__name__, error=str(exc), stop_reason="refused", correct=False)
        data.append_row(out, row)
        print(task["id"], row["correct"], row.get("latency_ms"), row["error_type"], flush=True)


if __name__ == "__main__":
    main()
