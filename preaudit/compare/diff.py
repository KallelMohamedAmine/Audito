"""Before/after: match findings of two runs by fingerprint (line-independent) — ARCHITECTURE §9.11.

Owner: Louay (TASKS.md §6.3 step 10).
A finding is "open" when it is verified, not DISMISSED and not Faible.
closed = open in A, absent or no longer open in B · new = open in B, absent or not open in A ·
persisting = open in both (with the risk delta).
"""
from __future__ import annotations

from pathlib import Path

from preaudit.config import PRODUCT_NAME, WATERMARK_FR
from preaudit.models import CompareResult, Finding, RunResult


def is_open(f: Finding) -> bool:
    return f.verified and f.verdict != "DISMISSED" and f.criticality != "Faible"


def _index(findings: list[Finding]) -> dict[str, list[Finding]]:
    idx: dict[str, list[Finding]] = {}
    for f in findings:
        idx.setdefault(f.fingerprint, []).append(f)
    return idx


def compare_runs(a: RunResult, b: RunResult) -> CompareResult:
    ia, ib = _index(a.findings), _index(b.findings)
    closed: list[Finding] = []
    persisting: list[tuple[Finding, Finding]] = []
    new: list[Finding] = []
    for fp in list(ia) + [k for k in ib if k not in ia]:
        olds = [f for f in ia.get(fp, []) if is_open(f)]
        news = [f for f in ib.get(fp, []) if is_open(f)]
        for i, fa in enumerate(olds):
            if i < len(news):
                persisting.append((fa, news[i]))
            else:
                closed.append(fa)
        new.extend(news[len(olds):])
    closed.sort(key=lambda f: -f.risk_score)
    new.sort(key=lambda f: -f.risk_score)
    persisting.sort(key=lambda p: -p[1].risk_score)
    return CompareResult(run_a=a.manifest.run_id, run_b=b.manifest.run_id, closed=closed, new=new,
                         persisting=persisting, readiness_a=a.scoreboard.readiness_pct,
                         readiness_b=b.scoreboard.readiness_pct)


def render_compare(res: CompareResult, a: RunResult, b: RunResult) -> str:
    from preaudit.render.dashboard import env

    return env().get_template("compare.html.j2").render(
        res=res, a=a, b=b, product=PRODUCT_NAME, watermark=WATERMARK_FR,
        delta=round(res.readiness_b - res.readiness_a, 2))


def write_compare(res: CompareResult, a: RunResult, b: RunResult, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_compare(res, a, b), encoding="utf-8")
    return path
