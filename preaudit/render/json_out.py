"""Write manifest.json, findings.json, graph.json, transcripts.

Owner: Louay. STUB — writes JSON only (no dashboard yet). Replace (TASKS.md §6.3 step 7).
"""
import json
from pathlib import Path

from preaudit.models import RunResult


def write_outputs(result: RunResult, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(result.manifest.model_dump_json(indent=2), encoding="utf-8")
    payload = {"findings": [f.model_dump() for f in result.findings], "scoreboard": result.scoreboard.model_dump()}
    (out_dir / "findings.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "graph.json").write_text(json.dumps(result.graph, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
