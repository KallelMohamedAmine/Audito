"""Load the ANCS knowledge base built by scripts/build_kb.py.

Owner: Kallel (TASKS.md §5.3 step 2).

    kb = KB.load(KB_DIR)
    kb.controls["8.22"].title      -> "Cloisonnement des réseaux"
    kb.vectors                     -> (93, 1024) float32, row i = kb.ids[i]
    kb.scales["maturity"]["0"]     -> "Pratique inexistante"
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from preaudit.models import ControlRecord


class KB:
    def __init__(self, controls: dict[str, ControlRecord] | None = None, scales: dict | None = None,
                 vectors: np.ndarray | None = None, ids: list[str] | None = None, manifest: dict | None = None):
        self.controls: dict[str, ControlRecord] = controls or {}
        self.scales: dict = scales or {}
        self.ids: list[str] = ids if ids is not None else list(self.controls)
        self.vectors: np.ndarray | None = vectors
        self.manifest: dict = manifest or {}

    @property
    def version(self) -> str:
        """Short hash of controls.json, recorded in every RunManifest."""
        return self.manifest.get("controls_sha256", "")[:12]

    def get(self, control_id: str) -> ControlRecord | None:
        return self.controls.get(control_id)

    def __contains__(self, control_id: str) -> bool:
        return control_id in self.controls

    def __len__(self) -> int:
        return len(self.controls)

    @classmethod
    def load(cls, kb_dir: Path | str) -> "KB":
        return _load_cached(str(Path(kb_dir).resolve()))


@lru_cache(maxsize=4)
def _load_cached(kb_dir: str) -> KB:
    root = Path(kb_dir)
    controls_path = root / "controls.json"
    if not controls_path.exists():
        return KB()
    records = [ControlRecord(**r) for r in json.loads(controls_path.read_text(encoding="utf-8"))]
    controls = {r.id: r for r in records}
    ids = [r.id for r in records]

    def read_json(name: str) -> dict:
        p = root / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    vectors = None
    emb = root / "embeddings.npy"
    if emb.exists():
        vectors = np.load(emb).astype("float32")
        if vectors.shape[0] != len(ids):
            vectors = None  # stale embeddings: ignore rather than mis-align
    return KB(controls, read_json("scales.json"), vectors, ids, read_json("manifest.json"))
