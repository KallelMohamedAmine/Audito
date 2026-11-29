"""Write manifest.json, findings.json, graph.json and council_transcripts/ (UTF-8, accents kept).

Owner: Louay (TASKS.md §6.3 step 7).
findings.json = {"findings": [Finding], "scoreboard": ScoreBoard, "attack_paths": [AttackPath]} (stable for the benchmark).
graph.json    = nx.node_link_data(g, edges="links") + per-node "color", "worst_finding", "findings".
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import networkx as nx

from preaudit.config import CRITICAL_LEVELS
from preaudit.models import Finding, RunResult

COLOR_RANK = {"green": 0, "amber": 1, "red": 2}


def finding_color(f: Finding) -> str:
    """red = CONFIRMED Critique/Élevée · amber = DOWNGRADED or Moyenne · green = Faible, dismissed or unverified."""
    if not f.verified or f.verdict == "DISMISSED":
        return "green"
    if f.verdict == "CONFIRMED" and f.criticality in CRITICAL_LEVELS:
        return "red"
    if f.verdict == "DOWNGRADED" or f.criticality in ("Moyenne", *CRITICAL_LEVELS):
        return "amber"
    return "green"


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=lambda o: o.model_dump(mode="json") if hasattr(o, "model_dump")
                                 else getattr(o, "value", str(o))))


def graph_json(g: nx.DiGraph, findings: list[Finding]) -> dict[str, Any]:
    """Node-link JSON of the audit graph with a colour per node from its worst finding."""
    data = _jsonable(nx.node_link_data(g, edges="links"))
    by_node: dict[str, list[Finding]] = {}
    for f in findings:
        by_node.setdefault(f.node_id, []).append(f)
    known = {n["id"] for n in data["nodes"]}
    for node_id in by_node:  # a finding on a node the graph doesn't know still gets a clickable node
        if node_id not in known:
            data["nodes"].append({"id": node_id, "type": node_id.split(":")[0], "orphan": True})
    for n in data["nodes"]:
        fs = by_node.get(n["id"], [])
        color, worst = "green", None
        for f in fs:
            c = finding_color(f)
            if COLOR_RANK[c] > COLOR_RANK[color] or (c == color and worst and f.risk_score > worst.risk_score):
                color, worst = c, f
            elif worst is None:
                worst = f
        n["color"] = color
        n["worst_finding"] = worst.finding_id if worst else None
        n["findings"] = [f.finding_id for f in fs]
    return data


def _dump(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def write_json(result: RunResult, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _dump(out_dir / "manifest.json", result.manifest.model_dump(mode="json"))
    _dump(out_dir / "findings.json", {
        "findings": [f.model_dump(mode="json") for f in result.findings],
        "scoreboard": result.scoreboard.model_dump(mode="json"),
        "attack_paths": [p.model_dump(mode="json") for p in result.attack_paths],
    })
    _dump(out_dir / "graph.json", result.graph)
    if result.transcripts:
        tdir = out_dir / "council_transcripts"
        tdir.mkdir(exist_ok=True)
        for cid, rec in result.transcripts.items():
            _dump(tdir / f"{cid}.json", rec)
