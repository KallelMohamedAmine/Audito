"""ANCS-format pre-audit report (Modèle de Rapport v2.1 structure): Markdown FR/EN, HTML, PDF.

Owner: Louay (TASKS.md §6.3 step 9, ARCHITECTURE §9.10).
Files: rapport_audito_ANCS.fr.{md,html,pdf} (reference) · audito_report.en.{md,html,pdf}
The PDF is HTML → PyMuPDF Story; if that fails, the HTML stays and the user can "Print to PDF".
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from preaudit.config import CRITICAL_LEVELS, MVP_CONTROLS, PRODUCT_NAME, WATERMARK_EN, WATERMARK_FR
from preaudit.models import RunResult
from preaudit.render.dashboard import REPORT_FILES, env
from preaudit.verify.guardrails import domain_of

MATURITY_LABELS = {  # Modèle 2.1, Annexe 6 (copied from kb/scales.json); used when the KB is absent
    "N/A": "Non applicable", "0": "Pratique inexistante", "1": "Pratique informelle : Actions isolées",
    "2": "Pratique répétable et suivie : Actions reproductibles", "3": "Processus définis : Standardisation des pratiques",
    "4": "Processus contrôlés : des mesures quantitatives", "5": "Processus continuellement optimisés",
}
PLANNING = {  # our choice, anchored on the Art. 25 one-year deadline
    "P1": ("Immédiat (< 1 mois)", "Immediate (< 1 month)"),
    "P2": ("Court terme (< 3 mois)", "Short term (< 3 months)"),
    "P3": ("Moyen terme (< 12 mois)", "Medium term (< 12 months)"),
}
CRIT_RANK = {"Critique": 4, "Élevée": 3, "Moyenne": 2, "Faible": 1}
CRIT_EN = {"Critique": "Critical", "Élevée": "High", "Moyenne": "Medium", "Faible": "Low"}


def _num(cid: str) -> tuple[int, ...]:
    return tuple(int(x) for x in cid.split(".") if x.isdigit())


ORDERED = sorted(MVP_CONTROLS, key=_num)


def md(text: Any) -> str:
    """Make text safe inside a Markdown table cell."""
    return str(text if text is not None else "").replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def _titles(kb: Any) -> dict[str, str]:
    return {cid: rec.title for cid, rec in (getattr(kb, "controls", None) or {}).items()}


def _maturity_labels(kb: Any) -> dict[str, str]:
    scales = getattr(kb, "scales", None) or {}
    labels = {k: v for k, v in (scales.get("maturity") or {}).items() if not k.startswith(("_", "code_"))}
    return labels or MATURITY_LABELS


def build_context(result: RunResult, kb: Any = None) -> dict[str, Any]:
    """Everything the FR/EN/HTML templates need, computed once (no logic in the templates)."""
    titles = _titles(kb)
    findings = result.findings
    live = sorted((f for f in findings if f.verified and f.verdict != "DISMISSED"),
                  key=lambda f: (-f.risk_score, f.finding_id))
    dismissed = [f for f in findings if f.verified and f.verdict == "DISMISSED"]
    unverified = [f for f in findings if not f.verified]
    ref = {f.finding_id: f"V-{i:02d}" for i, f in enumerate(live, 1)}

    domains: list[dict[str, Any]] = []
    for dom in sorted({domain_of(c, kb) for c in ORDERED}):
        ctrls = [c for c in ORDERED if domain_of(c, kb) == dom]
        with_findings = {f.ancs_control for f in live}
        domains.append({
            "name": dom,
            "good": [{"id": c, "title": titles.get(c, c)} for c in ctrls if c not in with_findings],
            "vulns": [f for f in live if f.ancs_control in ctrls],
        })

    scenarios = []
    for p in result.attack_paths:
        related = [f for f in live if f.node_id in p.nodes]
        if not related:
            continue
        worst = max(related, key=lambda f: (CRIT_RANK.get(f.criticality, 0), f.risk_score))
        hops = max(len(p.nodes) - 1, 1)
        scenarios.append({
            "id": p.path_id, "path": " → ".join(p.nodes), "target": p.nodes[-1], "hops": hops,
            "refs": [ref[f.finding_id] for f in related], "components": sorted({f.node_id for f in related}),
            "gravity": worst.criticality,
            "complexity_fr": "Faible" if hops <= 3 else "Moyenne" if hops <= 5 else "Élevée",
            "complexity_en": "Low" if hops <= 3 else "Medium" if hops <= 5 else "High",
            "impact_fr": worst.judge_summary_fr, "impact_en": worst.judge_summary_en,
            "recommendation": worst.remediation.summary,
        })

    actions = []
    for f in sorted(live, key=lambda f: (f.remediation.priority, -f.risk_score)):
        plan = PLANNING.get(f.remediation.priority, PLANNING["P3"])
        actions.append({"ref": ref[f.finding_id], "project": f"{f.ancs_control} {f.ancs_control_title}",
                        "action": f.remediation.summary, "priority": f.remediation.priority,
                        "effort": f.remediation.effort_hj, "plan_fr": plan[0], "plan_en": plan[1]})

    labels = _maturity_labels(kb)
    board = result.scoreboard
    maturity = [{"id": c, "title": titles.get(c, c), "level": board.maturity.get(c),
                 "label": labels.get(str(board.maturity.get(c)), labels.get("N/A", "")),
                 "note": board.maturity_notes.get(c, "")} for c in ORDERED]
    cov = list(board.coverage.values())
    m = result.manifest
    return {
        "product": PRODUCT_NAME, "m": m, "date": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "target": Path(m.target_root).name or m.target_root,
        "board": board, "watermark_fr": WATERMARK_FR, "watermark_en": WATERMARK_EN,
        "live": live, "dismissed": dismissed, "unverified": unverified, "ref": ref,
        "blocking": [f for f in live if f.verdict == "CONFIRMED" and f.criticality in CRITICAL_LEVELS],
        "domains": domains, "scenarios": scenarios, "actions": actions, "maturity": maturity,
        "n_code": cov.count("assessed_code"), "n_policy": cov.count("assessed_policy"),
        "n_onsite": cov.count("requires_onsite"), "n_total": len(cov),
        "crit_en": CRIT_EN, "council_reviewed": sum(1 for f in findings if f.reviewed_by_council),
    }


def render_md(result: RunResult, kb: Any = None, lang: str = "fr") -> str:
    e = env()
    e.autoescape = False
    e.trim_blocks = True
    e.lstrip_blocks = True
    e.filters["md"] = md
    return e.get_template(f"report_{lang}.md.j2").render(**build_context(result, kb))


def render_html(result: RunResult, kb: Any = None, lang: str = "fr") -> str:
    template = "report.html.j2" if lang == "fr" else "report_en.html.j2"
    return env().get_template(template).render(**build_context(result, kb))


def html_to_pdf(html: str, pdf_path: Path, watermark: str = WATERMARK_FR) -> None:
    """A4 PDF from HTML with PyMuPDF Story, then a watermark line on every page."""
    import pymupdf

    story = pymupdf.Story(html=html)
    writer = pymupdf.DocumentWriter(str(pdf_path))
    page = pymupdf.paper_rect("a4")
    where = page + (36, 40, -36, -36)
    more = True
    while more:
        dev = writer.begin_page(page)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    doc = pymupdf.open(str(pdf_path))
    for i, p in enumerate(doc, 1):
        p.insert_text((36, 24), f"{watermark}   ·   {i}/{doc.page_count}", fontsize=8, color=(0.75, 0.35, 0.0))
    doc.saveIncr()
    doc.close()


def write_reports(result: RunResult, out_dir: Path, kb: Any = None, warnings: list[str] | None = None) -> list[str]:
    """Markdown, HTML and PDF reports in French (reference) and English, same Modèle 2.1 structure."""
    out_dir = Path(out_dir)
    warnings: list[str] = []
    for lang, files in REPORT_FILES.items():
        (out_dir / files["md"]).write_text(render_md(result, kb, lang), encoding="utf-8")
        html = render_html(result, kb, lang)
        (out_dir / files["html"]).write_text(html, encoding="utf-8")
        try:
            html_to_pdf(html, out_dir / files["pdf"], WATERMARK_FR if lang == "fr" else WATERMARK_EN)
        except Exception as e:  # noqa: BLE001 — the HTML is the fallback ("Print to PDF")
            warnings.append(f"PDF not written ({type(e).__name__}: {e}); open {files['html']} and print to PDF")
    return warnings
