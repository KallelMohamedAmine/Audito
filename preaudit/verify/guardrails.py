"""The deterministic referee: clamp S/W/M/C, derive risk, verdict and criticality (ARCHITECTURE §9.8).

Owner: Louay (TASKS.md §6.3 step 5). The model's verdict is advisory only; every number that reaches
the report is recomputed here, and every change is written into `verifier_notes`.
"""
from __future__ import annotations

from typing import Any

from preaudit.config import (CRITICALITY_THRESHOLDS, DOMAIN_NAMES, SEVERITY_TOLERANCE, UNREACHABLE_S_CAP,
                             W_TABLE)
import re

from preaudit.models import (AuditContext, CandidateFinding, ControlRecord, CouncilRecord, Evidence, FactKind,
                             Factors, Finding, Remediation)
from preaudit.verify.citations import check, check_policy, closest, policy_files, text_in

CODE_MATURITY_CAP = 2  # code alone evidences at most maturity 2 (FINAL_IDEA §6.3)


# ---------- small helpers ----------
def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def risk_of(s: float, w: float, m: float, c: float) -> float:
    return round(min(100.0, s * w * (1 - m) * c), 2)


def criticality_of(risk: float) -> str:
    for threshold, label in CRITICALITY_THRESHOLDS:
        if risk >= threshold:
            return label
    return "Faible"


REPO_EXPOSURE_NOTE = "reach cap not applied: repository-level exposure (8.12)"


def repo_exposed(cand: CandidateFinding) -> bool:
    """Committed secrets (detector family SEC) are exposed through the repository, not the network,
    so the unreachable-node S cap does not apply to them (agreed with Swizzy/Kallel on PR #2)."""
    return cand.detector_id.startswith("D-SEC-")


NETWORK_FACT_KINDS = {FactKind.NETWORK, FactKind.SERVICE_NETWORK, FactKind.PORT_PUBLISHED}
_NETWORK_LINE = re.compile(r"^\s*(-\s*)?[\"']?(networks?\s*:|internal\s*:\s*true|ports?\s*:|expose\s*:|"
                           r"(127\.0\.0\.1|\[?::1\]?|localhost)\b)", re.I)


def isolation_relevant(cand: CandidateFinding) -> bool:
    """Same rule as the council (council/loop.py): isolation only mitigates network-relevant controls."""
    try:
        from preaudit.council.loop import network_isolation_relevant
    except ImportError:  # council not importable: fall back to the same control set
        return any(c in {"8.20", "8.22", "8.8", "8.2", "8.5"} for c in cand.candidate_controls)
    return network_isolation_relevant(cand)


def is_network_evidence(ev: Evidence, ctx: AuditContext) -> bool:
    """A line that only proves network placement: a network/port fact, `internal: true`, a loopback bind…"""
    for f in ctx.facts:
        if f.kind in NETWORK_FACT_KINDS and f.evidence.file == ev.file and f.evidence.line == ev.line:
            return True
    return bool(_NETWORK_LINE.search(ev.snippet or ""))


def verdict_of(m: float) -> str:
    return "DISMISSED" if m >= 0.9 else "DOWNGRADED" if m >= 0.3 else "CONFIRMED"


def _controls(kb: Any) -> dict[str, ControlRecord]:
    return getattr(kb, "controls", None) or {}


def domain_of(control_id: str, kb: Any = None) -> str:
    rec = _controls(kb).get(control_id)
    if rec and rec.domain and not rec.domain.strip().isdigit():
        return rec.domain
    return DOMAIN_NAMES.get(control_id.split(".")[0], "")


def _attack_path(cand: CandidateFinding, ctx: AuditContext) -> list[str]:
    by_id = {p.path_id: p for p in ctx.paths}
    for pid in cand.attack_path_ids:
        if pid in by_id:
            return list(by_id[pid].nodes)
    for p in ctx.paths:  # fallback: any path ending at the node
        if p.nodes and p.nodes[-1] == cand.node_id:
            return list(p.nodes)
    return []


def _templated(cand: CandidateFinding, control: str, title: str, reachable: bool) -> tuple[str, str]:
    reach_fr = "joignable depuis Internet" if reachable else "non joignable depuis Internet"
    reach_en = "reachable from the Internet" if reachable else "not reachable from the Internet"
    fr = (f"{cand.title} sur {cand.node_id} ({reach_fr}). Constat du détecteur {cand.detector_id} "
          f"au titre du contrôle ANCS {control} « {title} ». Non revu par le conseil IA.")
    en = (f"{cand.title} on {cand.node_id} ({reach_en}). Detector {cand.detector_id} finding under "
          f"ANCS control {control} \"{title}\". Not reviewed by the AI council.")
    return fr, en


def _valid(evs: list[Evidence], ctx: AuditContext) -> tuple[list[Evidence], list[Evidence]]:
    """Split evidence into (valid, invalid): valid = exists in the redacted files or in a policy chunk."""
    ok, bad = [], []
    for ev in evs:
        (ok if check(ev, ctx.files) or check_policy(ev, ctx.facts) else bad).append(ev)
    return ok, bad


# ---------- no-LLM path ----------
def finding_from_candidate(cand: CandidateFinding, ctx: AuditContext, apply_reach_cap: bool = True,
                           kb: Any = None, note: str | None = None) -> Finding:
    """A finding straight from a detector (no council): S = band midpoint, M = 0, C = 1.0, templated text."""
    controls = _controls(kb)
    control = cand.candidate_controls[0] if cand.candidate_controls else ""
    rec = controls.get(control)
    title = rec.title if rec else control
    notes = [note] if note else []
    notes.append("templated: not reviewed by the AI council")

    lo, hi = cand.severity_band
    s = (lo + hi) // 2
    s_reason = f"Midpoint of detector band ({lo}, {hi})."
    if apply_reach_cap and not cand.reachable_from_internet and s > UNREACHABLE_S_CAP and repo_exposed(cand):
        notes.append(REPO_EXPOSURE_NOTE)
    elif apply_reach_cap and not cand.reachable_from_internet and s > UNREACHABLE_S_CAP:
        notes.append(f"S clamped {s}→{UNREACHABLE_S_CAP} (unreachable)")
        s, s_reason = UNREACHABLE_S_CAP, s_reason + f" Capped at {UNREACHABLE_S_CAP}: node unreachable from Internet."
    w = W_TABLE.get(control, 1.0)
    if control not in W_TABLE:
        notes.append(f"control {control or '(none)'} not in W_TABLE: W=1.0")

    valid, invalid = _valid(cand.evidence, ctx)
    for ev in invalid:
        notes.append(f"citation rejected: {ev.file}:{ev.line}")
    verified = bool(valid) or not cand.evidence
    c = 1.0 if valid else 0.8
    risk = risk_of(s, w, 0.0, c)
    fr, en = _templated(cand, control, title, cand.reachable_from_internet)
    return Finding(
        finding_id=cand.candidate_id.replace("C-", "F-", 1), fingerprint=cand.fingerprint,
        detector_id=cand.detector_id, node_id=cand.node_id, title=cand.title,
        ancs_control=control, ancs_control_title=title, ancs_domain=domain_of(control, kb),
        failed_verification=rec.verifications[0] if rec and rec.verifications else "",
        verdict="CONFIRMED",
        factors=Factors(S=s, S_reason=s_reason, W=w, W_reason=f"W_TABLE[{control}]",
                        M=0.0, M_reason="No council review: no mitigation assessed.",
                        C=c, C_reason="Deterministic detector evidence." if valid else "No verified file:line."),
        risk_score=risk, criticality=criticality_of(risk), evidence=valid or cand.evidence,
        attack_path=_attack_path(cand, ctx), judge_summary_fr=fr, judge_summary_en=en,
        remediation=Remediation(summary=cand.remediation_hint),
        verified=verified, verifier_notes=notes, reviewed_by_council=False,
        model_profile="", maturity_estimate=None,
    )


# ---------- council path ----------
def _pick_control(rec: CouncilRecord, kb: Any, notes: list[str]) -> str:
    cand = rec.candidate
    controls = _controls(kb)
    allowed = set(cand.candidate_controls)
    for ctxt in rec.contexts.values():
        allowed |= {c.id for c in ctxt.controls}
    proposed = (rec.judge.ancs_control if rec.judge else "") or (rec.auditor.ancs_control if rec.auditor else "")
    in_kb = proposed in controls if controls else True
    if proposed and proposed in allowed and in_kb:
        return proposed
    fallback = cand.candidate_controls[0] if cand.candidate_controls else proposed
    if proposed and proposed != fallback:
        why = "not in KB" if not in_kb else "not among candidate/retrieved controls"
        notes.append(f"control {proposed} rejected ({why}) → {fallback}")
    return fallback


def verify(record: CouncilRecord, ctx: AuditContext, kb: Any = None) -> Finding:
    """Check every citation, bound every factor, and recompute risk/verdict/criticality."""
    cand = record.candidate
    J = record.judge
    if J is None:  # council failed or stub: fall back to the detector finding, say why
        why = record.error or "no judge output"
        return finding_from_candidate(cand, ctx, apply_reach_cap=True, kb=kb, note=f"council skipped: {why}")

    notes: list[str] = []
    controls = _controls(kb)
    control = _pick_control(record, kb, notes)
    krec = controls.get(control)

    # 1. citations
    auditor_evs = record.auditor.evidence if record.auditor else cand.evidence
    a_ok, a_bad = _valid(auditor_evs, ctx)
    d_evs = record.defender.defender_evidence if record.defender else []
    d_ok, d_bad = _valid(d_evs, ctx)
    for ev in a_bad + d_bad:
        notes.append(f"citation rejected: {ev.file}:{ev.line} \"{ev.snippet[:60]}\"")
    pfiles = policy_files(ctx.facts)
    a_config = [ev for ev in a_ok if ev.file not in pfiles]
    d_config = [ev for ev in d_ok if ev.file not in pfiles]

    # 2. factors (FINAL_IDEA §6.1)
    f = J.factors
    lo, hi = cand.severity_band
    s = int(clamp(f.S, max(0, lo - SEVERITY_TOLERANCE), min(100, hi + SEVERITY_TOLERANCE)))
    if s != f.S:
        notes.append(f"S clamped {f.S}→{s} (detector band {lo}–{hi} ±{SEVERITY_TOLERANCE})")
    if not cand.reachable_from_internet and s > UNREACHABLE_S_CAP:
        if repo_exposed(cand):
            notes.append(REPO_EXPOSURE_NOTE)
        else:
            notes.append(f"S clamped {s}→{UNREACHABLE_S_CAP} (unreachable)")
            s = UNREACHABLE_S_CAP
    w = W_TABLE.get(control, 1.0)
    if w != f.W:
        notes.append(f"W {f.W}→{w} (fixed table, never model-chosen)")
    m = clamp(f.M, 0.0, 1.0)
    if m > 0 and not d_ok:
        notes.append(f"M forced {f.M}→0.0 (no valid Defender evidence)")
        m = 0.0
    elif m > 0.3 and d_ok and not d_config:
        notes.append(f"M capped {m}→0.3 (policy-only evidence)")
        m = 0.3
    if m > 0 and d_config and not isolation_relevant(cand) and all(is_network_evidence(ev, ctx) for ev in d_config):
        notes.append(f"M forced {m}→0.0 (network isolation is not a compensating control for {control})")
        m = 0.0
    c = f.C
    if not a_config and c > 0.8:
        notes.append(f"C capped {c}→0.8 (no verified file:line evidence)")
        c = 0.8
    c2 = clamp(c, 0.6, 1.0)
    if c2 != c:
        notes.append(f"C clamped {c}→{c2} (allowed 0.6–1.0)")
    c = c2

    # 3. derived values (the model's verdict is only advisory)
    risk = risk_of(s, w, m, c)
    verdict = verdict_of(m)
    if J.verdict and J.verdict.upper() != verdict:
        notes.append(f"verdict {J.verdict}→{verdict} (derived from M={m})")
    verified = bool(a_ok)
    if not verified:
        notes.append("all auditor citations invalid: finding unverified, excluded from the score")

    # 4. quoted control text must come from the KB
    failed = record.auditor.failed_verification if record.auditor else ""
    if krec and krec.verifications and not text_in(failed, krec.verifications):
        replacement = closest(failed, krec.verifications)
        if failed:
            notes.append("failed_verification not found in KB text: replaced with the closest KB verification")
        failed = replacement

    maturity = J.maturity_estimate
    if maturity is not None and maturity > CODE_MATURITY_CAP:
        notes.append(f"maturity {maturity}→{CODE_MATURITY_CAP} (code evidence cap)")
        maturity = CODE_MATURITY_CAP

    sources: list[dict[str, Any]] = []
    for part in (record.auditor, record.defender, J):
        for src in (getattr(part, "rag_sources", None) or []):
            if (not controls or src.get("control") in controls) and src not in sources:
                sources.append(src)

    return Finding(
        finding_id=cand.candidate_id.replace("C-", "F-", 1), fingerprint=cand.fingerprint,
        detector_id=cand.detector_id, node_id=cand.node_id, title=cand.title,
        ancs_control=control, ancs_control_title=krec.title if krec else control,
        ancs_domain=domain_of(control, kb), failed_verification=failed, verdict=verdict,
        factors=Factors(S=s, S_reason=f.S_reason, W=w, W_reason=f.W_reason if w == f.W else f"W_TABLE[{control}]",
                        M=m, M_reason=f.M_reason, C=c, C_reason=f.C_reason),
        risk_score=risk, criticality=criticality_of(risk), maturity_estimate=maturity,
        evidence=a_ok or cand.evidence, defender_evidence=d_ok, attack_path=_attack_path(cand, ctx),
        auditor_argument=record.auditor.argument if record.auditor else "",
        defender_argument=record.defender.argument if record.defender else "",
        judge_summary_fr=J.judge_summary_fr, judge_summary_en=J.judge_summary_en,
        remediation=J.remediation, rag_sources=sources, verified=verified, verifier_notes=notes,
        reviewed_by_council=True, model_profile=ctx.settings.profile,
    )
