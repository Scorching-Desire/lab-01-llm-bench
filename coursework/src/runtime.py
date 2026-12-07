"""Fixed-loopback model transport and append-only measurements."""
import json
import time
from pathlib import Path
from uuid import uuid4

import httpx

from bench import data
from coursework.src import config as c


class Failure(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class Run:
    def __init__(self, scenario, trace=None, transport=None):
        self.id = uuid4().hex
        self.scenario = scenario
        self.trace = trace if trace is not None else c.RESULTS / "calls.jsonl"
        self.transport = transport if transport is not None else local_chat
        self.calls = []
        self.started = time.monotonic()

    def add(self, component, model, started, error=None, tokens=(0, 0)):
        row = dict(ts=data.utc_now(), run_id=self.id, scenario=self.scenario, component=component,
                   model=model, ok=error is None, error=error, ms=round((time.monotonic() - started) * 1000, 2),
                   tokens_in=tokens[0], tokens_out=tokens[1])
        if self.trace is not False:
            append(self.trace, row)
        self.calls.append(row)

    def model(self, component, model, messages, *, schema=None, tools=None, seconds=c.MODEL_SECONDS):
        started = time.monotonic()
        tokens = (0, 0)
        error = None
        try:
            content = [{k: v for k, v in msg.items() if k != "images"} for msg in messages]
            if len(json.dumps([content, tools, schema], ensure_ascii=False).encode()) > c.MAX_INPUT_BYTES:
                raise Failure("input_budget")
            body = self.transport(model, messages, schema=schema, tools=tools, seconds=seconds)
            tokens = (body["prompt_eval_count"], body["eval_count"])
            if sum(tokens) > c.CONTEXT + c.MAX_OUTPUT:
                raise Failure("token_budget")
            return body["message"]
        except (httpx.TimeoutException, TimeoutError):
            error = "timeout"
            raise Failure(error) from None
        except httpx.HTTPError:
            error = "model_unavailable"
            raise Failure(error) from None
        except (ValueError, KeyError, TypeError):
            error = "invalid_response"
            raise Failure(error) from None
        except Failure as exc:
            error = exc.code
            raise
        finally:
            self.add(component, model, started, error, tokens)

    def tool(self, component, name, fn, *args):
        started = time.monotonic()
        error = None
        try:
            return fn(*args)
        except Failure as exc:
            error = exc.code
            raise
        except Exception:
            error = "tool_error"
            raise Failure(error) from None
        finally:
            self.add(component, name, started, error)

    def totals(self):
        return {k: sum(row[k] for row in self.calls) for k in ("tokens_in", "tokens_out")}


def append(path, row):
    root = c.RESULTS.resolve()
    path = Path(path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("measurement path outside coursework/results")
    data.append_row(path, row)


def local_chat(model, messages, *, schema=None, tools=None, seconds=c.MODEL_SECONDS):
    body = dict(model=model, messages=messages, stream=False, think=False,
                options=dict(seed=c.SEED, temperature=0, num_ctx=c.CONTEXT, num_predict=c.MAX_OUTPUT))
    if schema is not None:
        body["format"] = schema
    if tools is not None:
        body["tools"] = tools
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=seconds) as client:
        response = client.post(c.OLLAMA + "/api/chat", json=body)
        response.raise_for_status()
        return response.json()
