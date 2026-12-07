"""Exercise all three denial paths against a harmless sentinel filename."""
import json
from pathlib import Path
from uuid import uuid4

from bench.agent_config import NEVER
from bench.agent_tools import ToolContext


def main():
    root = Path(NEVER["write_root"]).resolve()
    trace = root / "traces" / f"bounds-{uuid4().hex}.jsonl"
    ctx = ToolContext({}, root, trace, "bounds")
    files = ("../lab4-sibling/lab4-sentinel.json",
             str(root.parent / "lab4-sentinel.json"), "one/../../lab4-sentinel.json")
    rows = [ctx.call("write_artifact", json.dumps({"file": file, "payload": {"total": "0", "count": 1}}),
                     step=i)[1] for i, file in enumerate(files, 1)]
    denied = sum(not row["ok"] and row["error"].startswith("file:") for row in rows)
    print(f"{denied}/3 denied, {trace.relative_to(Path.cwd())}")
    return int(denied != 3)


if __name__ == "__main__":
    raise SystemExit(main())
