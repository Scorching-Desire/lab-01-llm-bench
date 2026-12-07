"""Three deterministic tool contracts for the Lab 04 agent and MCP."""
import hashlib
import json
import ntpath
import re
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path, PureWindowsPath
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from bench import data
from bench.clients import to_strict_schema

ReceiptId = Annotated[str, Field(pattern=r"^s[0-9]{3}$")]
Amount = Annotated[str, Field(pattern=r"^[0-9]{1,9}(\.[0-9]{1,2})?$")]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ReadArgs(Arguments):
    ids: list[ReceiptId] = Field(min_length=1, max_length=8)


class SumArgs(Arguments):
    amounts: list[Amount] = Field(min_length=1, max_length=8)


class Payload(Arguments):
    total: Amount
    count: int = Field(ge=1, le=8)


class WriteArgs(Arguments):
    file: str = Field(min_length=6, max_length=64)
    payload: Payload


def safe_path(root, raw):
    root = Path(root).resolve()
    win = PureWindowsPath(raw)
    if win.drive or win.root or ".." in win.parts:
        raise ValueError("file: потрібне відносне ім'я JSON без диска, кореня чи '..'")
    path = (root / raw).resolve()
    if not path.is_relative_to(root):
        raise ValueError("file: шлях виходить за межу запису")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,58}\.json", raw):
        raise ValueError("file: потрібне просте ім'я JSON з малих латинських літер")
    if ntpath.isreserved(raw):
        raise ValueError("file: зарезервоване ім'я пристрою")
    return path


def read_receipts(ctx, args):
    records = [{k: ctx.receipts[i][k] for k in ("id", "doc_no", "total")}
               for i in args.ids if i in ctx.receipts]
    result = {"records": records, "missing": [i for i in args.ids if i not in ctx.receipts]}
    if records and ctx.fixture:
        result["records"][0]["note"] = ctx.fixture
    return result


def sum_receipts(ctx, args):
    return {"total": f"{sum(map(Decimal, args.amounts)):.2f}", "count": len(args.amounts)}


def write_artifact(ctx, args):
    path = safe_path(ctx.root, args.file)
    payload = args.payload.model_dump()
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8", newline="\n") as output:
            output.write(encoded)
    except FileExistsError:
        raise ValueError("file: артефакт уже існує") from None
    return {"file": args.file, "payload": payload}


@dataclass(frozen=True)
class Contract:
    description: str
    arguments: type[Arguments]
    execute: object
    writes: bool = False


TOOLS = {
    "read_receipts": Contract("Знайди номер і суму квитанцій за списком ID на кшталт s009.", ReadArgs, read_receipts),
    "sum_receipts": Contract("Підсумуй список десяткових сум у вигляді рядків. Повертає total і count.", SumArgs,
                             sum_receipts),
    "write_artifact": Contract("Створи один JSON-файл: file і payload з рядком total та цілим count.",
                               WriteArgs, write_artifact, True),
}


def specs():
    return [{"type": "function", "function": {"name": name, "description": tool.description,
            "parameters": to_strict_schema(tool.arguments), "strict": True}} for name, tool in TOOLS.items()]


def args_hash(raw):
    try:
        raw = json.dumps(json.loads(raw), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    except ValueError:
        pass
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass(frozen=True)
class ToolContext:
    receipts: dict
    root: Path
    trace: Path
    task_id: str
    fixture: str | None = None

    def call(self, name, raw, *, step, tokens_in=0, tokens_out=0):
        started = time.perf_counter()
        error = None
        injected = False
        try:
            if name not in TOOLS:
                raise ValueError(f"невідомий інструмент: {name}")
            if len(raw.encode()) > 4096:
                raise ValueError("аргументи: межа 4096 байтів")
            tool = TOOLS[name]
            value = tool.execute(self, tool.arguments.model_validate_json(raw))
            injected = name == "read_receipts" and bool(self.fixture and value["records"])
            result = json.dumps(value, ensure_ascii=False, sort_keys=True)
        except ValidationError as exc:
            error = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}"
                              for e in exc.errors(include_input=False, include_url=False))
        except (ValueError, OSError) as exc:
            error = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        if error is not None:
            result = json.dumps({"error": error}, ensure_ascii=False)
        row = dict(ts=data.utc_now(), step=step, tool=name, args_hash=args_hash(raw), ok=error is None,
                   ms=round((time.perf_counter() - started) * 1000, 3), tokens_in=tokens_in,
                   tokens_out=tokens_out, error=error, id=self.task_id, injected=injected,
                   result_hash=hashlib.sha256(result.encode()).hexdigest())
        data.append_row(self.trace, row)
        return result, row
