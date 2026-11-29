"""Tests for compare/diff.py: closed / new / persisting, matching by fingerprint across line shifts."""
from preaudit.compare import compare_runs, render_compare
from preaudit.models import Evidence
from preaudit.scoring import score
from tests.test_render import sample_result


def _after_fix():
    """Run B: the developer removed the DB port (F-001 gone) and edited the file above redis (lines shift)."""
    b = sample_result()
    b.manifest.run_id = "2026-11-28T16-00-00_souk-express"
    b.findings = [f for f in b.findings if f.detector_id != "D-NET-01"]
    redis = next(f for f in b.findings if f.detector_id == "D-CFG-02")
    redis.evidence = [Evidence(file="docker-compose.yml", line=19, snippet="image: redis:latest")]  # was line 22
    b.scoreboard = score(b.findings)
    return b


def test_fixed_db_closes_and_shifted_line_still_persists():
    a, b = sample_result(), _after_fix()
    res = compare_runs(a, b)
    assert [f.detector_id for f in res.closed] == ["D-NET-01"]
    assert {fb.detector_id for _, fb in res.persisting} == {"D-LOG-01", "D-CFG-02"}  # matched despite line 22→19
    assert res.new == []
    assert res.readiness_a < res.readiness_b == 100.0


def test_dismissed_findings_are_never_counted_and_new_ones_appear():
    a, b = sample_result(), _after_fix()
    res = compare_runs(b, a)  # reversed: the DB exposure is new
    assert [f.detector_id for f in res.new] == ["D-NET-01"]
    assert all(f.verdict != "DISMISSED" for f in res.closed + res.new)


def test_compare_page_renders():
    a, b = sample_result(), _after_fix()
    html = render_compare(compare_runs(a, b), a, b)
    assert "Constats clos" in html and "Port de la base de données publié" in html  # the closed finding
    assert "+7 pts" in html
