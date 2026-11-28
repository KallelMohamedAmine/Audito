"""Stage ⑩: every file of preaudit-out/<run-id>/. Owner: Louay.

write_outputs() always writes the JSON files first; the dashboard and the report are written next,
and a rendering error there is reported as a warning instead of losing the run.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from preaudit.models import RunResult
from preaudit.render.json_out import finding_color, graph_json, write_json


def write_outputs(result: RunResult, out_dir: Path, kb: Any = None, warnings: list[str] | None = None) -> list[str]:
    """Write all outputs. `warnings` = stage warnings (e.g. discovery: bad YAML); returns them plus render warnings.

    They are kept in warnings.json (RunManifest has no warnings field) and shown in the dashboard.
    """
    write_json(result, out_dir)
    stage_warnings = list(warnings or [])
    render_warnings: list[str] = []
    from preaudit.render.dashboard import write_dashboard
    from preaudit.render.report import write_reports

    for name, fn in (("dashboard", write_dashboard), ("report", write_reports)):
        try:
            render_warnings += fn(result, out_dir, kb=kb, warnings=stage_warnings) or []
        except Exception as e:  # noqa: BLE001 — never lose a finished audit to a template bug
            render_warnings.append(f"{name} not written: {type(e).__name__}: {e}")
    every = stage_warnings + render_warnings
    (Path(out_dir) / "warnings.json").write_text(json.dumps(every, indent=2, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
    for w in render_warnings:
        print(f"[preaudit] warning: {w}", file=sys.stderr)
    return every


__all__ = ["write_outputs", "graph_json", "finding_color", "write_json"]
