"""Load kb/controls.json, kb/scales.json, kb/embeddings.npy.

Owner: Kallel. STUB — loads controls.json if present, else empty. Replace (TASKS.md §5.3 step 2).
"""
from __future__ import annotations

import json
from pathlib import Path

from preaudit.models import ControlRecord


class KB:
    def __init__(self, controls: dict[str, ControlRecord] | None = None, scales: dict | None = None):
        self.controls = controls or {}
        self.scales = scales or {}

    @classmethod
    def load(cls, kb_dir: Path) -> "KB":
        path = Path(kb_dir) / "controls.json"
        if not path.exists():
            return cls()
        records = [ControlRecord(**r) for r in json.loads(path.read_text(encoding="utf-8"))]
        return cls({r.id: r for r in records})
