"""Run ids, run folders, and loading past runs (for `view` and `compare`).

Owner: Louay (TASKS.md §6.3 step 2).

The run folder `<out_dir>/<run_id>/` is the ONLY thing the tool ever creates:
it never writes anywhere else in the audited repository (ARCHITECTURE NFR-02).
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from preaudit.config import Settings
from preaudit.models import AttackPath, Finding, RunManifest, RunResult, ScoreBoard

DEFAULT_OUT = Path("preaudit-out")
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


class RunNotFoundError(FileNotFoundError):
    """Raised when a run id, path or 'last' does not resolve to a run folder."""


def _target_name(target: Path) -> str:
    name = Path(target).resolve().name or "target"
    return _SAFE.sub("-", name).strip("-") or "target"


def new_run(settings: Settings, now: datetime | None = None) -> tuple[str, Path]:
    """Create a fresh run folder and return (run_id, folder).

    run_id = "<YYYY-MM-DDTHH-MM-SS>_<target name>". Two runs in the same second get "-2", "-3"…
    """
    base = f"{(now or datetime.now()):%Y-%m-%dT%H-%M-%S}_{_target_name(settings.target)}"
    out_root = Path(settings.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    run_id, n = base, 1
    while True:
        try:
            (out_root / run_id).mkdir()
            return run_id, out_root / run_id
        except FileExistsError:
            n += 1
            run_id = f"{base}-{n}"


def list_runs(out_dir: Path = DEFAULT_OUT) -> list[str]:
    """Run ids found in out_dir, oldest first (ids start with a sortable timestamp)."""
    out_dir = Path(out_dir)
    if not out_dir.is_dir():
        return []
    return sorted(p.name for p in out_dir.iterdir() if (p / "manifest.json").is_file())


def resolve_run(ref: str | Path = "last", out_dir: Path = DEFAULT_OUT) -> Path:
    """Turn 'last', a run id, or a path to a run folder into the run folder path."""
    out_dir = Path(out_dir)
    if str(ref) == "last":
        runs = list_runs(out_dir)
        if not runs:
            raise RunNotFoundError(f"No runs found in {out_dir}. Run `preaudit run <target>` first.")
        return out_dir / runs[-1]
    for candidate in (Path(ref), out_dir / str(ref)):
        if (candidate / "manifest.json").is_file():
            return candidate
    raise RunNotFoundError(f"Run '{ref}' not found (looked in {out_dir}). Known runs: {list_runs(out_dir)}")


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_run(ref: str | Path = "last", out_dir: Path = DEFAULT_OUT) -> RunResult:
    """Load a past run from manifest.json + findings.json + graph.json (+ transcripts if present)."""
    run_dir = resolve_run(ref, out_dir)
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text(encoding="utf-8"))
    data = _read_json(run_dir / "findings.json")
    graph_file = run_dir / "graph.json"
    graph = _read_json(graph_file) if graph_file.is_file() else {}
    transcripts: dict[str, dict] = {}
    tdir = run_dir / "council_transcripts"
    if tdir.is_dir():
        transcripts = {p.stem: _read_json(p) for p in sorted(tdir.glob("*.json"))}
    return RunResult(
        manifest=manifest,
        findings=[Finding(**f) for f in data.get("findings", [])],
        scoreboard=ScoreBoard(**data.get("scoreboard", {})),
        graph=graph,
        attack_paths=[AttackPath(**p) for p in data.get("attack_paths", [])],
        transcripts=transcripts,
    )
