"""Risk, criticality, maturity, readiness, coverage (ARCHITECTURE.md §9.9).

Owner: Louay. STUB. Replace (TASKS.md §6.3 step 6).
"""
from preaudit.models import Finding, ScoreBoard


def score(findings: list[Finding], kb=None) -> ScoreBoard:
    return ScoreBoard(counts={"total": len(findings)})
