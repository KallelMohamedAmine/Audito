"""Tests for the outputs side (render/). Starts with the hand-written sample_findings.json fixture."""
import json
from pathlib import Path

from preaudit.config import MVP_CONTROLS, W_TABLE
from preaudit.models import Finding, ScoreBoard

FIXTURE = Path(__file__).parent / "fixtures" / "outputs" / "sample_findings.json"


def load_sample() -> tuple[list[Finding], ScoreBoard]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return [Finding(**f) for f in data["findings"]], ScoreBoard(**data["scoreboard"])


def test_sample_findings_match_contract_and_formula():
    findings, board = load_sample()
    assert [f.verdict for f in findings] == ["CONFIRMED", "DISMISSED", "DOWNGRADED", "CONFIRMED"]
    assert [f.reviewed_by_council for f in findings] == [True, True, True, False]
    for f in findings:
        x = f.factors
        assert x.W == W_TABLE[f.ancs_control]
        assert f.risk_score == round(min(100, x.S * x.W * (1 - x.M) * x.C), 2)
    assert [f.risk_score for f in findings[:3]] == [100.0, 0.0, 33.6]  # FINAL_IDEA §6.2 worked examples
    assert len(board.coverage) == 93
    assert sum(v == "assessed_code" for v in board.coverage.values()) == len(MVP_CONTROLS)
    assert board.readiness_pct == round(13 / 14 * 100, 2)
