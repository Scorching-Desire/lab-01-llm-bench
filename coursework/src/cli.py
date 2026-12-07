"""Run coursework components and paired evaluations from the repository root."""
import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import ValidationError

from bench import data, score
from bench.index import CHUNKS
from bench.schema_fields import DocFields
from coursework.src import config as c
from coursework.src import rag, triage, vision
from coursework.src.runtime import Failure, Run, append

SUITES = ("vision", "rag", "triage", "pipeline")
VARIANTS = {"vision": ("image", "text"), "rag": ("top3", "top1", "plain"),
            "triage": ("agent", "plain"), "pipeline": ("integrated", "plain")}
DEFAULTS = {"vision": "image", "rag": "top3", "triage": "agent", "pipeline": "integrated"}


def pipeline(run, image, station, *, baseline=False):
    receipt = vision.extract(run, image=Path(image))
    return dict(receipt=receipt.model_dump(mode="json"), decision=triage.decide(run, receipt, station, baseline=baseline))


def guarded(fn, *args, **kwargs):
    try:
        return {"ok": True, "value": fn(*args, **kwargs)}
    except Failure as exc:
        return {"ok": False, "error": exc.code}
    except (OSError, ValidationError, ValueError):
        return {"ok": False, "error": "invalid_input"}


def evaluate(run, suite, item, variant):
    if suite == "vision":
        args = {"text": item["text"]} if variant == "text" else {"image": Path(item["media"])}
        if variant == "image" and data.sha256_file(item["media"]) != item["media_sha256"]:
            raise ValueError("input image hash changed")
        result = guarded(lambda: vision.extract(run, **args).model_dump(mode="json"))
        got = result.get("value", {})
        result["field_matches"] = {key: score.compare_field(key, item["expected"][key], got.get(key)) == "ok"
                                   for key in ("doc_no", "total")}
        result["correct"] = all(result["field_matches"].values())
    elif suite == "rag":
        result = guarded(lambda: asdict(rag.answer(run, item["query"], k=1 if variant == "top1" else c.TOP_K,
                                                   baseline=variant == "plain")))
        got = result.get("value", {})
        result["absent"] = item["absent"]
        result["fact_correct"] = result.get("error") == "no_evidence" if item["absent"] else (
            score.norm(got.get("fact", "")) == score.norm(item["expected"]))
        result["citation_correct"] = bool(got and got["doc_id"] == item["doc_id"] and got["quote"] == item["quote"])
        result["correct"] = result["fact_correct"] and (item["absent"] or variant == "plain" or
                                                         result["citation_correct"])
    else:
        if suite == "pipeline":
            if data.sha256_file(item["media"]) != item["media_sha256"]:
                raise ValueError("pipeline image hash changed")
            result = guarded(pipeline, run, item["media"], item["station"], baseline=variant == "plain")
            got = result.get("value", {}).get("decision", {})
            fields = result.get("value", {}).get("receipt", {})
            result["fields_correct"] = all(score.compare_field(k, item["receipt"][k], fields.get(k)) == "ok"
                                           for k in ("doc_no", "total"))
        else:
            result = guarded(triage.decide, run, DocFields.model_validate(item["receipt"]), item["station"],
                             baseline=variant == "plain")
            got = result.get("value", {})
        result["correct"] = (got.get("status") == item["expected"] and got.get("sector") == item["sector"]
                             and result.get("fields_correct", True))
        result["expected_review"] = item["expected"] == "review"
    return result


def identity():
    try:
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=10) as client:
            version = client.get(c.OLLAMA + "/api/version")
            version.raise_for_status()
            tags = client.get(c.OLLAMA + "/api/tags")
            tags.raise_for_status()
        models = {m["name"]: m["digest"] for m in tags.json()["models"] if m["name"] in {c.TEXT, c.VISION}}
        return dict(ollama=version.json()["version"], model_digests=models)
    except httpx.HTTPError:
        raise SystemExit("Local Ollama is unavailable") from None


def bench(args):
    dataset = args.dataset or c.ROOT / "data" / f"{args.suite}.jsonl"
    rows = data.read_rows(dataset)
    selected = args.ids.split(",") if args.ids else None
    if selected and set(selected) - {r["id"] for r in rows}:
        raise SystemExit("Unknown benchmark ID")
    if not rows:
        raise SystemExit("Empty benchmark dataset")
    variant = args.variant or DEFAULTS[args.suite]
    if variant not in VARIANTS[args.suite]:
        raise SystemExit("Unsupported suite/variant")
    out = args.out or c.RESULTS / f"{args.suite}-{variant}.jsonl"
    previous = data.read_rows(out)
    cond = dict(dataset_sha256=data.sha256_file(dataset), suite=args.suite, variant=variant, seed=c.SEED,
                corpus_sha256=data.sha256_file(CHUNKS), **identity())
    if any(any(r.get(k) != v for k, v in cond.items()) for r in previous):
        raise SystemExit("Use a new output for changed conditions")
    sha = data.git_sha()
    batch = uuid4().hex
    for item in rows:
        if selected and item["id"] not in selected:
            continue
        run = Run(f"{args.suite}:{variant}:{item['id']}")
        start = time.monotonic()
        result = evaluate(run, args.suite, item, variant)
        row = dict(**cond, **result, **run.totals(), run_id=run.id, batch=batch, id=item["id"], git_sha=sha,
                   ts=data.utc_now(), ms=round(1000 * (time.monotonic() - start), 2),
                   attempt=1 + sum(r["id"] == item["id"] for r in previous))
        append(out, row)
        print(item["id"], row["correct"], row["ms"], row.get("error"), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index")
    p = sub.add_parser("vision")
    p.add_argument("image", type=Path)
    p = sub.add_parser("rag")
    p.add_argument("query")
    p = sub.add_parser("triage")
    p.add_argument("station")
    inputs = p.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--receipt", type=Path)
    inputs.add_argument("--image", type=Path)
    p = sub.add_parser("bench")
    p.add_argument("suite", choices=SUITES)
    p.add_argument("--variant")
    p.add_argument("--ids")
    p.add_argument("--dataset", type=Path)
    p.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.command == "index":
        rag.build()
        print("FTS5 ready")
        return 0
    if args.command == "bench":
        bench(args)
        return 0
    run = Run(f"live:{args.command}")
    if args.command == "vision":
        result = guarded(lambda: vision.extract(run, image=args.image).model_dump(mode="json"))
    elif args.command == "rag":
        result = guarded(lambda: asdict(rag.answer(run, args.query)))
    elif args.image:
        result = guarded(pipeline, run, args.image, args.station)
    else:
        result = guarded(lambda: triage.decide(run, DocFields.model_validate_json(
            args.receipt.read_text(encoding="utf-8")), args.station))
    print(json.dumps(dict(**result, **run.totals(), run_id=run.id,
                          ms=round(1000 * (time.monotonic() - run.started), 2)), ensure_ascii=False))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
