"""Shared helpers: paths, provider-key loading, hashing, prices, and the JSONL ledger."""

from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
KEY_NAMES = ("OPENAI_API_KEY", "TYPESAFE_API_KEY")
DEFAULT_KEY_FILE = "keys.env"                   # override with GATE_KEY_FILE=/path/to/dotenv

# Prices in dollars per token (OpenAI pricing page and TypeSafe docs, read 2026-12-02).
CODING_MODEL = "gpt-5.4-mini-2026-03-17"
# v3: the stronger model of the same family, as a reviewer or as the coder. Standard tier, prompts under 272K tokens
# (developers.openai.com/api/docs/pricing, read 2026-12-03). Every price is 3.33x the coding model's.
STRONG_MODEL = "gpt-5.4-2026-03-05"
PRICES = {
    CODING_MODEL: {"input": 0.75e-6, "cached": 0.075e-6, "output": 4.5e-6},
    STRONG_MODEL: {"input": 2.5e-6, "cached": 0.25e-6, "output": 15e-6},
    # The Decisions guide says output tokens are not charged; the price table lists $0.50/M. Both are reported.
    "gpt-6-luna": {"input": 0.10e-6, "cached": 0.01e-6, "output": 0.0, "output_table": 0.50e-6},
    "jev": {"input": 0.042e-6, "cached": 0.042e-6, "output": 0.0, "output_table": 0.0},
}


def load_keys(path: str | Path | None = None) -> None:
    """Put only the two provider keys from the dotenv file into os.environ. Fails if either is missing."""
    path = Path(path or os.environ.get("GATE_KEY_FILE", DEFAULT_KEY_FILE)).expanduser()
    values = dotenv_values(path)
    missing = [name for name in KEY_NAMES if not (values.get(name) or "").strip()]
    if missing:
        raise RuntimeError(f"Missing provider keys in {path}: {', '.join(missing)}")
    for name in KEY_NAMES:
        os.environ[name] = (values.get(name) or "").strip()


def files_with_keys(paths: list[Path]) -> list[Path]:
    """Files under paths that contain a loaded provider key's value. Used before any results are copied or committed."""
    secrets = [os.environ[name].encode() for name in KEY_NAMES if os.environ.get(name)]
    hits = []
    for root in paths:
        for path in [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file()):
            data = path.read_bytes()
            if any(secret in data for secret in secrets):
                hits.append(path)
    return hits


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def coding_usage(messages: list[dict]) -> dict:
    """Token totals over the assistant messages' API responses (chat-completions usage fields)."""
    total = {"calls": 0, "prompt": 0, "cached": 0, "completion": 0, "reasoning": 0}
    for message in messages:
        response = (message.get("extra") or {}).get("response")
        usage = (response or {}).get("usage") if isinstance(response, dict) else None
        if not usage:
            continue
        total["calls"] += 1
        total["prompt"] += usage.get("prompt_tokens") or 0
        total["cached"] += ((usage.get("prompt_tokens_details") or {}).get("cached_tokens")) or 0
        total["completion"] += usage.get("completion_tokens") or 0
        total["reasoning"] += ((usage.get("completion_tokens_details") or {}).get("reasoning_tokens")) or 0
    return total


def coding_cost(usage: dict, model: str = CODING_MODEL) -> float:
    price = PRICES[model]
    uncached = usage["prompt"] - usage["cached"]
    return uncached * price["input"] + usage["cached"] * price["cached"] + usage["completion"] * price["output"]


def decision_cost(provider_model: str, input_tokens: int, cached_tokens: int = 0, output_tokens: int = 0,
                  *, table_output: bool = False) -> float:
    price = PRICES["jev" if provider_model.startswith("jev") else provider_model]
    out = price["output_table"] if table_output else price["output"]
    return (input_tokens - cached_tokens) * price["input"] + cached_tokens * price["cached"] + output_tokens * out


class Ledger:
    """Append-only JSONL file; safe to share between threads."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def write(self, record: dict) -> None:
        line = json.dumps(record, sort_keys=True, default=str)
        with self._lock, self.path.open("a") as handle:
            handle.write(line + "\n")

    def read(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines() if line.strip()]
