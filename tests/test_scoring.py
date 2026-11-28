"""Tests for scoring/score.py on the hand-written sample findings (ARCHITECTURE §9.9)."""
from preaudit.config import MVP_CONTROLS
from preaudit.scoring import score
from tests.test_render import load_sample


def test_scoreboard_matches_hand_computed_values():
    findings, _ = load_sample()
    b = score(findings)
    assert b.readiness_pct == round(13 / 14 * 100, 2)  # only 8.22 has a CONFIRMED Critique
    assert b.readiness_by_domain == {"8. Contrôles de sécurité technologiques": b.readiness_pct}
    assert b.maturity["8.22"] == 0 and b.maturity["8.15"] == 1 and b.maturity["8.9"] == 1
    assert b.maturity["8.8"] == 2 and b.maturity["8.2"] == 2  # dismissed only / no finding
    assert set(b.maturity) == set(MVP_CONTROLS)
    assert b.counts == {"Critique": 1, "Élevée": 0, "Moyenne": 2, "Faible": 0, "DISMISSED": 1,
                        "unverified": 0, "blocking": 1, "citations_checked": 5, "citations_rejected": 0,
                        "council_reviewed": 3}
    assert len(b.coverage) == 93 and list(b.coverage.values()).count("assessed_code") == 14


def test_unverified_findings_never_move_the_score():
    findings, _ = load_sample()
    findings[0].verified = False  # the Critique
    b = score(findings)
    assert b.readiness_pct == 100.0 and b.counts["unverified"] == 1 and b.counts["Critique"] == 0


def test_policy_controls_raise_cap_and_coverage():
    b = score([], policy_controls={"8.13", "5.1"})
    assert b.maturity["8.13"] == 3 and b.coverage["5.1"] == "assessed_policy"
    assert b.readiness_pct == 100.0
