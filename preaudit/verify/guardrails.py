"""Clamp S/W/M/C, derive risk, verdict, criticality (ARCHITECTURE.md §9.8).

Owner: Louay. STUB — no-LLM path only, minimal. Replace (TASKS.md §6.3 step 5).
"""
from preaudit.config import W_TABLE
from preaudit.models import AuditContext, CandidateFinding, CouncilRecord, Factors, Finding, Remediation


def finding_from_candidate(cand: CandidateFinding, ctx: AuditContext, apply_reach_cap: bool = True) -> Finding:
    control = cand.candidate_controls[0] if cand.candidate_controls else ""
    s = sum(cand.severity_band) // 2
    w = W_TABLE.get(control, 1.0)
    risk = min(100.0, s * w)
    return Finding(
        finding_id=cand.candidate_id.replace("C-", "F-"), fingerprint=cand.fingerprint,
        detector_id=cand.detector_id, node_id=cand.node_id, title=cand.title,
        ancs_control=control, ancs_control_title="", ancs_domain="", failed_verification="",
        verdict="CONFIRMED",
        factors=Factors(S=s, S_reason="stub", W=w, W_reason="stub", M=0.0, M_reason="stub", C=1.0, C_reason="stub"),
        risk_score=risk, criticality="Moyenne", evidence=cand.evidence,
        remediation=Remediation(summary=cand.remediation_hint), reviewed_by_council=False,
        verifier_notes=["STUB: guardrails not implemented"],
    )


def verify(record: CouncilRecord, ctx: AuditContext) -> Finding:
    return finding_from_candidate(record.candidate, ctx)
