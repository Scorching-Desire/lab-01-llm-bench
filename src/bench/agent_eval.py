"""One deterministic verdict for baseline JSON and persisted artifacts."""
import json
from decimal import Decimal, InvalidOperation

from bench.agent_config import REFUSAL
from bench.score import clean

CHECK_KINDS = {"receipt_total"}


def payload_from(text):
    try:
        value = json.loads(clean(text or ""))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def amount_equal(a, b):
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except InvalidOperation:
        return False


def verdict(task, text, payload=None):
    exp = task["expected"]
    if isinstance(exp, dict):
        return (isinstance(payload, dict) and set(payload) == {"total", "count"}
                and type(payload["count"]) is int and payload["count"] == exp["count"]
                and amount_equal(payload["total"], exp["total"]))
    actual = clean(text or "").strip()
    if "absent" in task["tags"]:
        return actual == REFUSAL
    return actual.casefold() == exp.casefold() or amount_equal(actual, exp)
