"""Fixed-loopback Ollama transport for the matched Lab 04 experiments."""
import json

import httpx

from bench.agent_config import NEVER

MODEL = "qwen3:4b"
OPTIONS = {"temperature": 0, "num_ctx": 16384, "num_predict": 512}
API = "ollama_chat"


def chat(messages, *, seed, tools=None):
    request = dict(model=MODEL, messages=messages, stream=False, think=False, options=dict(OPTIONS, seed=seed))
    if tools:
        request["tools"] = tools
    host, = NEVER["hosts"]
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=90) as client:
        response = client.post(f"http://{host}/api/chat", json=request)
        response.raise_for_status()
    body = response.json()
    message = body["message"]
    return dict(message=message, text=message.get("content"), calls=[
                dict(name=fn["name"], raw=json.dumps(fn["arguments"], ensure_ascii=False))
                for fn in (call["function"] for call in message.get("tool_calls", []))],
                tokens_in=body["prompt_eval_count"], tokens_out=body["eval_count"], model=body["model"],
                finish_reason=body.get("done_reason"), latency_ms=round(body["total_duration"] / 1e6))
