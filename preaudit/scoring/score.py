"""Maturity per control, readiness gauge, coverage map and counts (ARCHITECTURE §9.9).

Owner: Louay (TASKS.md §6.3 step 6). Per-finding risk/criticality/verdict are computed by the verifier;
this module aggregates verified findings only (unverified ones never move a score).
"""
from __future__ import annotations

from typing import Any

from preaudit.config import ALL_CONTROL_IDS, CRITICAL_LEVELS, MVP_CONTROLS
from preaudit.models import Finding, ScoreBoard
from preaudit.verify.guardrails import domain_of

LEVELS = ("Critique", "Élevée", "Moyenne", "Faible")
NO_FINDING_NOTE = "Aucun constat dans le code ; un niveau ≥ 3 exige des preuves documentaires."
POLICY_NOTE = "Aucun constat dans le code et une politique couvre ce contrôle : plafond 3."


def is_blocking(f: Finding) -> bool:
    """A finding that makes its control 'not ready': verified, CONFIRMED, Critique or Élevée."""
    return f.verified and f.verdict == "CONFIRMED" and f.criticality in CRITICAL_LEVELS


def maturity_for(findings: list[Finding], policy_covered: bool = False) -> tuple[int, str]:
    """Maturity 0–5 of one control from its verified findings (code evidence caps it at 2, policy at 3)."""
    live = [f for f in findings if f.verdict != "DISMISSED"]
    if not findings:
        return (3, POLICY_NOTE) if policy_covered else (2, NO_FINDING_NOTE)
    if any(f.criticality in CRITICAL_LEVELS for f in live):
        worst = max(live, key=lambda f: f.risk_score)
        return 0, f"Constat {worst.criticality} ({worst.finding_id}, risque {worst.risk_score:.0f})."
    if any(f.criticality == "Moyenne" for f in live):
        return 1, "Constat(s) de criticité Moyenne : pratique informelle."
    return 2, "Constats faibles ou écartés uniquement ; un niveau ≥ 3 exige des preuves documentaires."


def score(findings: list[Finding], kb: Any = None, policy_controls: set[str] | None = None) -> ScoreBoard:
    policy_controls = policy_controls or set()
    verified = [f for f in findings if f.verified]

    by_control: dict[str, list[Finding]] = {c: [] for c in MVP_CONTROLS}
    for f in verified:
        by_control.setdefault(f.ancs_control, []).append(f)

    maturity: dict[str, int | None] = {}
    notes: dict[str, str] = {}
    for c in MVP_CONTROLS:
        maturity[c], notes[c] = maturity_for(by_control[c], c in policy_controls)

    ready = {c: not any(is_blocking(f) for f in by_control[c]) for c in MVP_CONTROLS}
    readiness = round(100 * sum(ready.values()) / len(MVP_CONTROLS), 2) if MVP_CONTROLS else 0.0
    per_domain: dict[str, list[bool]] = {}
    for c in MVP_CONTROLS:
        per_domain.setdefault(domain_of(c, kb), []).append(ready[c])
    readiness_by_domain = {d: round(100 * sum(v) / len(v), 2) for d, v in per_domain.items()}

    ids = list(getattr(kb, "controls", None) or {}) or ALL_CONTROL_IDS
    coverage = {}
    for cid in ids:
        if cid in MVP_CONTROLS:
            coverage[cid] = "assessed_code"
        elif cid in policy_controls:
            coverage[cid] = "assessed_policy"
        else:
            coverage[cid] = "requires_onsite"

    counts = {lvl: sum(1 for f in verified if f.criticality == lvl and f.verdict != "DISMISSED") for lvl in LEVELS}
    counts["DISMISSED"] = sum(1 for f in verified if f.verdict == "DISMISSED")
    counts["unverified"] = len(findings) - len(verified)
    counts["blocking"] = sum(1 for f in verified if is_blocking(f))
    # Citation validity for the benchmark (NFR-08): checked = kept + rejected, over council-reviewed findings.
    reviewed = [f for f in findings if f.reviewed_by_council]
    rejected = sum(1 for f in reviewed for n in f.verifier_notes if n.startswith("citation rejected"))
    kept = sum(len(f.evidence) + len(f.defender_evidence) for f in reviewed if f.verified)
    kept += sum(len(f.defender_evidence) for f in reviewed if not f.verified)
    counts["citations_checked"] = kept + rejected
    counts["citations_rejected"] = rejected
    counts["council_reviewed"] = len(reviewed)
    return ScoreBoard(readiness_pct=readiness, readiness_by_domain=readiness_by_domain, maturity=maturity,
                      maturity_notes=notes, coverage=coverage, counts=counts)
