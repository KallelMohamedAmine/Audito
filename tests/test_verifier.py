"""Tests for verify/: citation checks and the S/W/M/C guardrails (ARCHITECTURE §9.8, FINAL_IDEA §6.2)."""
from pathlib import Path

import networkx as nx
import pytest

from preaudit.config import Settings
from preaudit.models import (AttackPath, AuditContext, AuditorOutput, CandidateFinding, ControlRecord,
                             CouncilRecord, DefenderOutput, Evidence, Fact, FactKind, Factors, JudgeOutput,
                             NodeType, Remediation)
from preaudit.rag.kb import KB
from preaudit.verify import check, finding_from_candidate, normalize, verify

COMPOSE = [""] * 50
COMPOSE[11] = "  api:"                         # line 12
COMPOSE[30] = '      - "5432:5432"'           # line 31
COMPOSE[43] = '      - "127.0.0.1:9000:9000"' # line 44
FILES = {"docker-compose.yml": COMPOSE, "worker/requirements.txt": ["celery==5.3", "pyyaml==5.3"]}
POLICY = Fact(kind=FactKind.POLICY_CHUNK, subject="policy:§3", attrs={"text": "Les journaux sont centralisés."},
              evidence=Evidence(file="docs/PSSI.md", line=18, snippet="Les journaux sont centralisés."))


def kb() -> KB:
    def rec(i: str, title: str) -> ControlRecord:
        return ControlRecord(id=i, title=title, domain="8. Contrôles de sécurité technologiques",
                             description="d", verifications=[f"Si la vérification {i} est faite", "Autre"],
                             moyens=[], preuves=[])
    return KB({c.id: c for c in [rec("8.22", "Cloisonnement des réseaux"), rec("8.20", "Sécurité des réseaux"),
                                 rec("8.8", "Gestion des vulnérabilités techniques"), rec("8.15", "Journalisation")]})


def ctx(tmp_path: Path) -> AuditContext:
    path = AttackPath(path_id="P-01", nodes=["internet", "svc:nginx", "net:default", "svc:db"],
                      target_type=NodeType.DATASTORE)
    return AuditContext(settings=Settings(target=tmp_path), root=str(tmp_path), files=FILES, facts=[POLICY],
                        graph=nx.DiGraph(), paths=[path])


def cand(cid="C-0001", control="8.22", band=(80, 95), reachable=True, evidence=None) -> CandidateFinding:
    return CandidateFinding(
        candidate_id=cid, detector_id="D-NET-01", node_id="svc:db", title="DB port published",
        candidate_controls=[control], severity_band=band, reachable_from_internet=reachable,
        evidence=evidence or [Evidence(file="docker-compose.yml", line=31, snippet='- "5432:5432"')],
        attack_path_ids=["P-01"], remediation_hint="Remove the port mapping", fingerprint="fp-1")


def record(c, S, M, C, control="8.22", auditor_ev=None, defender_ev=None, verdict="CONFIRMED",
           failed="Si la vérification 8.22 est faite") -> CouncilRecord:
    return CouncilRecord(
        candidate=c, reviewed_by_council=True,
        auditor=AuditorOutput(ancs_control=control, failed_verification=failed,
                              evidence=auditor_ev if auditor_ev is not None else c.evidence, argument="a"),
        defender=DefenderOutput(concedes=not defender_ev, defender_evidence=defender_ev or [], argument="d"),
        judge=JudgeOutput(verdict=verdict, ancs_control=control,
                          factors=Factors(S=S, S_reason="s", W=1.0, W_reason="w", M=M, M_reason="m", C=C, C_reason="c"),
                          judge_summary_fr="fr", judge_summary_en="en", remediation=Remediation(summary="fix")))


# ---------- citations ----------
def test_normalize_and_check():
    assert normalize(' - "5432:5432" ') == "-5432:5432"
    assert check(Evidence(file="docker-compose.yml", line=31, snippet="5432:5432"), FILES)
    assert not check(Evidence(file="docker-compose.yml", line=30, snippet="5432:5432"), FILES)  # wrong line
    assert not check(Evidence(file="docker-compose.yml", line=999, snippet="x"), FILES)        # out of range
    assert not check(Evidence(file="nope.yml", line=1, snippet="x"), FILES)                    # unknown file
    assert not check(Evidence(file="docker-compose.yml", line=31, snippet="   "), FILES)       # empty snippet


def test_fake_line_rejected_and_finding_unverified(tmp_path):
    fake = [Evidence(file="docker-compose.yml", line=31, snippet="privileged: true")]
    f = verify(record(cand(), 90, 0.0, 1.0, auditor_ev=fake), ctx(tmp_path), kb=kb())
    assert not f.verified
    assert any("citation rejected" in n for n in f.verifier_notes)
    assert f.factors.C == 0.8  # no verified file:line evidence


# ---------- the three worked examples (FINAL_IDEA §6.2) ----------
def test_worked_example_db_exposed_is_critique_100(tmp_path):
    f = verify(record(cand(), 90, 0.0, 1.0), ctx(tmp_path), kb=kb())
    assert (f.risk_score, f.criticality, f.verdict) == (100.0, "Critique", "CONFIRMED")
    assert f.factors.W == 1.2 and f.verified
    assert f.attack_path == ["internet", "svc:nginx", "net:default", "svc:db"]
    assert f.ancs_control_title == "Cloisonnement des réseaux"


def test_worked_example_worker_dismissed_0(tmp_path):
    c = cand("C-0002", "8.8", (80, 95), reachable=False,
             evidence=[Evidence(file="worker/requirements.txt", line=2, snippet="pyyaml==5.3")])
    d_ev = [Evidence(file="docker-compose.yml", line=44, snippet='- "127.0.0.1:9000:9000"')]
    f = verify(record(c, 95, 1.0, 1.0, control="8.8", defender_ev=d_ev, failed="Si la vérification 8.8 est faite"),
               ctx(tmp_path), kb=kb())
    assert f.factors.S == 40 and "S clamped 95→40 (unreachable)" in f.verifier_notes
    assert (f.risk_score, f.verdict, f.criticality) == (0.0, "DISMISSED", "Faible")
    assert f.defender_evidence == d_ev


def test_worked_example_logging_policy_only_downgraded_33_6(tmp_path):
    c = cand("C-0003", "8.15", (50, 70), evidence=[Evidence(file="docker-compose.yml", line=12, snippet="api:")])
    pol = [Evidence(file="docs/PSSI.md", line=18, snippet="Les journaux sont centralisés.")]
    f = verify(record(c, 60, 0.5, 0.8, control="8.15", defender_ev=pol, failed="Si la vérification 8.15 est faite"),
               ctx(tmp_path), kb=kb())
    assert f.factors.M == 0.3 and any("policy-only" in n for n in f.verifier_notes)
    assert (f.risk_score, f.verdict, f.criticality) == (33.6, "DOWNGRADED", "Moyenne")


# ---------- guardrails ----------
def test_unreachable_caps_s_at_40(tmp_path):
    f = verify(record(cand(reachable=False), 90, 0.0, 1.0), ctx(tmp_path), kb=kb())
    assert f.factors.S == 40 and f.risk_score == 48.0


def test_defender_citing_missing_line_forces_m_to_zero(tmp_path):
    ghost = [Evidence(file="docker-compose.yml", line=44, snippet="internal: true")]
    f = verify(record(cand(), 90, 1.0, 1.0, defender_ev=ghost, verdict="DISMISSED"), ctx(tmp_path), kb=kb())
    assert f.factors.M == 0.0 and f.verdict == "CONFIRMED"
    assert any("M forced" in n for n in f.verifier_notes) and any("verdict DISMISSED→CONFIRMED" in n
                                                                 for n in f.verifier_notes)


def test_s_band_w_table_c_bounds(tmp_path):
    f = verify(record(cand(band=(30, 45)), 99, 0.0, 0.2), ctx(tmp_path), kb=kb())
    assert f.factors.S == 60 and f.factors.W == 1.2 and f.factors.C == 0.6


def test_unknown_control_falls_back_and_quote_replaced(tmp_path):
    f = verify(record(cand(), 90, 0.0, 1.0, control="9.99", failed="texte inventé"), ctx(tmp_path), kb=kb())
    assert f.ancs_control == "8.22"
    assert f.failed_verification in kb().controls["8.22"].verifications
    assert any("9.99 rejected" in n for n in f.verifier_notes)


def test_council_failure_falls_back_to_detector(tmp_path):
    rec = CouncilRecord(candidate=cand(), error="timeout")
    f = verify(rec, ctx(tmp_path), kb=kb())
    assert not f.reviewed_by_council and any("council skipped: timeout" in n for n in f.verifier_notes)


@pytest.mark.parametrize("apply_cap,expected_s", [(True, 40), (False, 87)])
def test_no_llm_path(tmp_path, apply_cap, expected_s):
    f = finding_from_candidate(cand(reachable=False), ctx(tmp_path), apply_reach_cap=apply_cap, kb=kb())
    assert f.factors.S == expected_s and f.factors.M == 0.0 and f.factors.C == 1.0
    assert f.finding_id == "F-0001" and f.verified and not f.reviewed_by_council
    assert "8.22" in f.judge_summary_fr and f.ancs_domain.startswith("8.")


def test_committed_secrets_skip_reach_cap(tmp_path):
    ev = [Evidence(file="docker-compose.yml", line=12, snippet="api:")]
    sec = cand("C-0009", "8.12", (60, 80), reachable=False, evidence=ev).model_copy(update={"detector_id": "D-SEC-02"})
    f = verify(record(sec, 75, 0.0, 1.0, control="8.12", failed=""), ctx(tmp_path), kb=kb())
    assert f.factors.S == 75 and "reach cap not applied: repository-level exposure (8.12)" in f.verifier_notes
    g = finding_from_candidate(sec, ctx(tmp_path), kb=kb())
    assert g.factors.S == 70 and "reach cap not applied: repository-level exposure (8.12)" in g.verifier_notes


def test_network_isolation_does_not_mitigate_non_network_controls(tmp_path):
    iso = [Evidence(file="docker-compose.yml", line=44, snippet='- "127.0.0.1:9000:9000"')]
    log = cand("C-0010", "8.15", (40, 60), reachable=False,
               evidence=[Evidence(file="docker-compose.yml", line=12, snippet="api:")])
    f = verify(record(log, 50, 0.7, 1.0, control="8.15", defender_ev=iso, failed=""), ctx(tmp_path), kb=kb())
    assert f.factors.M == 0.0 and f.verdict == "CONFIRMED"
    assert any("network isolation is not a compensating control for 8.15" in n for n in f.verifier_notes)
    # …but it still mitigates a network-relevant control (the worker false positive, 8.8)
    dep = cand("C-0011", "8.8", (40, 90), reachable=False,
               evidence=[Evidence(file="worker/requirements.txt", line=2, snippet="pyyaml==5.3")])
    g = verify(record(dep, 60, 1.0, 1.0, control="8.8", defender_ev=iso, failed=""), ctx(tmp_path), kb=kb())
    assert g.factors.M == 1.0 and g.verdict == "DISMISSED"
