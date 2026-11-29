"""Self-contained dashboard.html: run data + the built UI (React + Astryx + Cytoscape.js) inlined, works offline.

The UI source lives in dashboard-ui/ and is built with `npm run build` into render/vendor/dashboard.{js,css};
the Python side only needs those two built files, never Node. Owner: Louay (TASKS.md §6.3 step 8).
"""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from preaudit.config import ALL_CONTROL_IDS, MVP_CONTROLS, PRODUCT_NAME, WATERMARK_EN, WATERMARK_FR
from preaudit.models import RunResult
from preaudit.verify.guardrails import domain_of

REPORT_FILES = {
    "fr": {"pdf": "rapport_audito_ANCS.fr.pdf", "html": "rapport_audito_ANCS.fr.html", "md": "rapport_audito_ANCS.fr.md"},
    "en": {"pdf": "audito_report.en.pdf", "html": "audito_report.en.html", "md": "audito_report.en.md"},
}

HERE = Path(__file__).parent
APP_JS = HERE / "vendor" / "dashboard.js"      # built from dashboard-ui/ (npm run build)
APP_CSS = HERE / "vendor" / "dashboard.css"
LOGO_SVG = HERE / "assets" / "logo.svg"         # the Audito mark; swap the file to change it (square)
WORDMARK_SVG = HERE / "assets" / "wordmark.svg"  # the AUDITO wordmark

# Official ANCS sources, linked from the dashboard so every control can be read at its source.
ANCS_SOURCES = {
    "site": "https://www.ancs.tn",
    "referentiel": "https://www.ancs.tn/sites/default/files/2024-04/Referentiel_Audit%203.1.pdf",
    "modele": "https://www.ancs.tn/sites/default/files/2024-04/Modele%20rapport%202.1.pdf",
    "decree": "https://www.ancs.tn/sites/default/files/D%C3%A9cret-loi2023_17-fr.pdf",
}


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
        "control_pages": {cid: (controls[cid].source_pages or [None])[0] for cid in ids if cid in controls},
        "ancs": ANCS_SOURCES,
        "reports": REPORT_FILES,
        "mvp_controls": MVP_CONTROLS,
        "domains": sorted({domain_of(c, kb) for c in ids}),
        "warnings": list(warnings or []),
    }


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def render_dashboard(result: RunResult, kb: Any = None, warnings: list[str] | None = None) -> str:
    logo = _read(LOGO_SVG)
    target = (result.manifest.target_root or "").replace("\\", "/").rstrip("/").split("/")[-1] or "repository"
    return env().get_template("dashboard.html.j2").render(
        data=build_data(result, kb, warnings), app_js=_read(APP_JS), app_css=_read(APP_CSS),
        logo_svg=logo, wordmark_svg=_read(WORDMARK_SVG), favicon=base64.b64encode(logo.encode("utf-8")).decode("ascii"),
        product=PRODUCT_NAME, target=target, run_id=result.manifest.run_id)


def write_dashboard(result: RunResult, out_dir: Path, kb: Any = None, warnings: list[str] | None = None) -> list[str]:
    out = [] if APP_JS.is_file() else ["dashboard UI not built (render/vendor/dashboard.js missing): run npm run build in dashboard-ui/"]
    (Path(out_dir) / "dashboard.html").write_text(render_dashboard(result, kb, warnings), encoding="utf-8")
    return out
