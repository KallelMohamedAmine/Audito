"""sha256-keyed cache of LLM responses in ~/.preaudit-cache/llm/.

Owner: Kallel (TASKS.md §5.3 step 4).
Legitimate because every call uses temperature 0 + a fixed seed: the same prompt to the
same model gives the same answer, so re-runs and `preaudit compare` reuse verdicts instantly.
Disable with PREAUDIT_NO_CACHE=1.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from preaudit.config import CACHE_DIR


def cache_dir() -> Path:
    return Path(os.environ.get("PREAUDIT_CACHE_DIR", CACHE_DIR)) / "llm"


def cache_key(model: str, messages: list[dict], schema: dict, options: dict, think: bool | None = None) -> str:
    payload = json.dumps(
        {"model": model, "messages": messages, "schema": schema, "options": options, "think": think},
        sort_keys=True, ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def enabled() -> bool:
    return os.environ.get("PREAUDIT_NO_CACHE", "") not in ("1", "true", "yes")


def get(key: str) -> str | None:
    if not enabled():
        return None
    p = cache_dir() / f"{key}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))["content"]
    except (OSError, ValueError, KeyError):
        return None


def put(key: str, content: str, meta: dict | None = None) -> None:
    if not enabled():
        return
    d = cache_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{key}.json").write_text(
        json.dumps({"content": content, "meta": meta or {}}, ensure_ascii=False), encoding="utf-8"
    )
