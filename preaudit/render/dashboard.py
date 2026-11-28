"""Self-contained dashboard.html: run data + Cytoscape.js + CSS inlined, works offline (ARCHITECTURE §9.10).

Owner: Louay (TASKS.md §6.3 step 8).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from preaudit.config import ALL_CONTROL_IDS, MVP_CONTROLS, PRODUCT_NAME, WATERMARK_EN, WATERMARK_FR
from preaudit.models import RunResult
from preaudit.verify.guardrails import domain_of

HERE = Path(__file__).parent
VENDOR_JS = HERE / "vendor" / "cytoscape.min.js"


def env() -> Environment:
    return Environment(loader=FileSystemLoader(HERE / "templates"),
                       autoescape=select_autoescape(["html", "j2"]), keep_trailing_newline=True)


def transcripts_by_finding(result: RunResult) -> dict[str, dict]:
    """Council transcripts keyed by finding id (finding F-xxxx comes from candidate C-xxxx)."""
    return {cid.replace("C-", "F-", 1): rec for cid, rec in result.transcripts.items()}


def control_texts(result: RunResult, kb: Any = None) -> dict[str, dict]:
    """ANCS control records for every control a finding cites: from the KB, else from retrieved contexts."""
    wanted = {f.ancs_control for f in result.findings if f.ancs_control}
    out: dict[str, dict] = {}
    controls = getattr(kb, "controls", None) or {}
    for cid in wanted:
        if cid in controls:
            out[cid] = controls[cid].model_dump(mode="json")
    for rec in result.transcripts.values():
        for ctxt in (rec.get("contexts") or {}).values():
            for c in ctxt.get("controls", []):
                if c.get("id") in wanted and c["id"] not in out:
                    out[c["id"]] = c
    return out


def build_data(result: RunResult, kb: Any = None, warnings: list[str] | None = None) -> dict[str, Any]:
    controls = getattr(kb, "controls", None) or {}
    ids = list(controls) or ALL_CONTROL_IDS
    return {
        "product": PRODUCT_NAME,
        "watermark": {"fr": WATERMARK_FR, "en": WATERMARK_EN},
        "manifest": result.manifest.model_dump(mode="json"),
        "scoreboard": result.scoreboard.model_dump(mode="json"),
        "findings": [f.model_dump(mode="json") for f in result.findings],
        "graph": result.graph,
        "attack_paths": [p.model_dump(mode="json") for p in result.attack_paths],
        "transcripts": transcripts_by_finding(result),
        "controls": control_texts(result, kb),
        "control_titles": {cid: controls[cid].title for cid in ids if cid in controls},
        "control_ids": ids,
        "mvp_controls": MVP_CONTROLS,
        "domains": sorted({domain_of(c, kb) for c in ids}),
        "warnings": list(warnings or []),
    }


def render_dashboard(result: RunResult, kb: Any = None, warnings: list[str] | None = None) -> str:
    js = VENDOR_JS.read_text(encoding="utf-8") if VENDOR_JS.is_file() else ""
    return env().get_template("dashboard.html.j2").render(
        data=build_data(result, kb, warnings), cytoscape_js=js, product=PRODUCT_NAME,
        run_id=result.manifest.run_id, watermark=WATERMARK_FR)


def write_dashboard(result: RunResult, out_dir: Path, kb: Any = None, warnings: list[str] | None = None) -> list[str]:
    out = [] if VENDOR_JS.is_file() else ["cytoscape.min.js missing: dashboard graph will not draw"]
    (Path(out_dir) / "dashboard.html").write_text(render_dashboard(result, kb, warnings), encoding="utf-8")
    return out
