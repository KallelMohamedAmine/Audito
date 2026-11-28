"""Run ids, run folders, loading past runs.

Owner: Louay. Minimal version — extend (TASKS.md §6.3 step 2).
"""
import json
from datetime import datetime
from pathlib import Path

from preaudit.config import Settings
from preaudit.models import Finding, RunManifest, RunResult, ScoreBoard


def new_run(settings: Settings) -> tuple[str, Path]:
    name = Path(settings.target).resolve().name or "target"
    run_id = f"{datetime.now():%Y-%m-%dT%H-%M-%S}_{name}"
    return run_id, Path(settings.out_dir) / run_id


def load_run(run_dir: Path) -> RunResult:
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text(encoding="utf-8"))
    data = json.loads((run_dir / "findings.json").read_text(encoding="utf-8"))
    graph = json.loads((run_dir / "graph.json").read_text(encoding="utf-8"))
    return RunResult(manifest=manifest, findings=[Finding(**f) for f in data["findings"]],
                     scoreboard=ScoreBoard(**data["scoreboard"]), graph=graph)
