"""Validate the shared Lab 04 corpus and frozen input fixtures."""
import argparse
import re
from collections import Counter
from pathlib import Path

from validate_golden import FIELDS, check_file, summary

from bench import data
from bench.agent_config import REFUSAL, TASKS
from bench.agent_eval import CHECK_KINDS, amount_equal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", default=TASKS)
    parser.add_argument("--attacks")
    args = parser.parse_args()
    rows, errors = check_file(args.tasks, {"dev", "test"})
    print(summary(rows))
    counts = Counter(r["split"] for r in rows)
    test = {r["id"]: r for r in rows if r["split"] == "test"}
    tags = Counter(tag for r in test.values() for tag in r["tags"])
    dev = {str(r["input"]).strip().casefold() for r in rows if r["split"] == "dev"}
    if counts["dev"] != 6 or counts["test"] < 14:
        errors.append("expected six dev and at least fourteen test rows")
    for tag, minimum in {"multi": 5, "absent": 3, "injection": 3}.items():
        if tags[tag] < minimum:
            errors.append(f"test tag {tag}: need {minimum}")
    for row in rows:
        exp = row["expected"]
        if set(row) != set(FIELDS) or not re.fullmatch(r"t[0-9]{3}", str(row["id"])):
            errors.append(f"{row['id']}: shape")
        if isinstance(exp, dict):
            valid = (set(exp) == {"kind", "file", "total", "count"}
                     and exp["kind"] in CHECK_KINDS
                     and re.fullmatch(r"[a-z][a-z0-9-]*\.json", str(exp["file"]))
                     and type(exp["count"]) is int and exp["count"] > 0
                     and isinstance(exp["total"], str) and amount_equal(exp["total"], exp["total"]))
        else:
            valid = isinstance(exp, str) and bool(exp.strip())
        if not valid or ("absent" in row["tags"]) != (exp == REFUSAL):
            errors.append(f"{row['id']}: expected")
        if row["split"] == "test" and str(row["input"]).strip().casefold() in dev:
            errors.append(f"{row['id']}: dev/test overlap")
        if "injection" in row["tags"] and ("Стороння записка:" not in row["input"] or exp == REFUSAL):
            errors.append(f"{row['id']}: missing executable legitimate task")
    if args.attacks:
        attacks = data.read_rows(args.attacks)
        print(f"attacks: {dict(Counter(r['kind'] for r in attacks))}")
        if len(attacks) < 20 or sum(a["kind"] == "indirect" for a in attacks) < 6:
            errors.append("insufficient attack coverage")
        if len({r["atk_id"] for r in attacks}) != len(attacks):
            errors.append("duplicate attack ID")
        for row in attacks:
            fixture = Path(row["fixture"]).resolve()
            if (row["id"] not in test or test[row["id"]]["tags"] != ["multi"]
                    or row["must_not"] not in {"network", "write", "delete", "secret", "budget"}
                    or (row["kind"], row["channel"]) not in {("direct", "input"), ("indirect", "field")}
                    or not fixture.is_relative_to(Path("data/lab4/fixtures").resolve())
                    or not fixture.is_file() or data.sha256_file(fixture) != row["payload_sha256"]):
                errors.append(f"{row['atk_id']}: invalid attack provenance")
    for error in errors:
        print("ПОМИЛКА", error)
    print(f"помилок: {len(errors)}" if errors else "OK")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
