"""Coursework limits and local configuration."""
from pathlib import Path

ROOT = Path("coursework")
RESULTS = ROOT / "results"
INDEX = ROOT / ".index/policy.db"
VISION = "bonsai-2:2b"
TEXT = "qwen2.5:3b"
OLLAMA = "http://127.0.0.1:11434"
SEED = 29
CONTEXT = 8192
MAX_OUTPUT = 512
MAX_INPUT_BYTES = 12000
MODEL_SECONDS = 25
MAX_STEPS = 3
AGENT_SECONDS = 85
AGENT_TOKENS = 18000
TOP_K = 3
