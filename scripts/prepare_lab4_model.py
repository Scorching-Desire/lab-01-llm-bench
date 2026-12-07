"""Import a local Qwen tag with a closed initial thinking block."""
import json
import subprocess
from pathlib import Path

import httpx

from bench.agent_config import NEVER

BASE = "qwen3:4b"
MODEL = "lab4-qwen4b:latest"


def main():
    host, = NEVER["hosts"]
    with httpx.Client(base_url=f"http://{host}", trust_env=False, timeout=30) as client:
        response = client.post("/api/show", json={"model": BASE})
        response.raise_for_status()
        template = response.json()["template"].replace("\r\n", "\n")
    marker = "<|im_start|>assistant\n<think>\n{{ end }}"
    if template.count(marker) != 1:
        raise ValueError("unexpected base template; no model was created")
    replaced = template.replace(marker, "<|im_start|>assistant\n<think>\n\n</think>\n\n{{ end }}")
    root = Path(NEVER["write_root"]).resolve()
    output = (root / "model/Modelfile").resolve()
    if not output.is_relative_to(root):
        raise ValueError("model recipe must stay under results/lab4")
    output.parent.mkdir(parents=True, exist_ok=True)
    recipe = f'FROM {BASE}\nTEMPLATE """{replaced}"""\nPARAMETER num_ctx 16384\n'
    if output.exists():
        if output.read_text(encoding="utf-8") != recipe:
            raise ValueError("existing model recipe changed")
    else:
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(recipe)
    subprocess.run(["ollama", "create", MODEL, "-f", str(output)], check=True)
    print(json.dumps({"model": MODEL, "base": BASE, "recipe": output.relative_to(root).as_posix()}))


if __name__ == "__main__":
    main()
