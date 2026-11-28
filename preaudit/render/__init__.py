"""Stage ⑩: every file of preaudit-out/<run-id>/. Owner: Louay.

write_outputs() always writes the JSON files first; the dashboard and the report are written next,
and a rendering error there is reported as a warning instead of losing the run.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from preaudit.models import RunResult
from preaudit.render.json_out import finding_color, graph_json, write_json


def write_outputs(result: RunResult, out_dir: Path, kb: Any = None) -> list[str]:
    """Write all outputs; return the list of warnings (also printed to stderr)."""
    write_json(result, out_dir)
    warnings: list[str] = []
    from preaudit.render.dashboard import write_dashboard
    from preaudit.render.report import write_reports

    for name, fn in (("dashboard", write_dashboard), ("report", write_reports)):
        try:
            warnings += fn(result, out_dir, kb=kb) or []
        except Exception as e:  # noqa: BLE001 — never lose a finished audit to a template bug
            warnings.append(f"{name} not written: {type(e).__name__}: {e}")
    for w in warnings:
        print(f"[preaudit] warning: {w}", file=sys.stderr)
    return warnings


__all__ = ["write_outputs", "graph_json", "finding_color", "write_json"]
