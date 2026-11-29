"""Tests for cli.py + pipeline.py: the commands exist and a deterministic run works end to end."""
import hashlib
import json
from pathlib import Path

from typer.testing import CliRunner

from preaudit.cli import app

runner = CliRunner()


def _tree_hash(root: Path) -> str:
    h = hashlib.sha1()
    for p in sorted(root.rglob("*")):
        h.update(str(p.relative_to(root)).encode())
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "docker-compose.yml").write_text("services:\n  db:\n    image: postgres:16\n", encoding="utf-8")
    return repo


def test_help_lists_four_commands():
    out = runner.invoke(app, ["--help"]).output
    for cmd in ("run", "view", "compare", "doctor"):
        assert cmd in out


def test_run_no_llm_writes_outputs_and_never_touches_target(tmp_path):
    repo, out = _repo(tmp_path), tmp_path / "out"
    before = _tree_hash(repo)
    res = runner.invoke(app, ["run", str(repo), "--no-llm", "--i-own-this", "--offline", "--no-open", "--out", str(out)])
    assert res.exit_code == 0, res.output
    assert _tree_hash(repo) == before  # NFR-02 read-only
    run_dir = next(out.iterdir())
    for name in ("manifest.json", "findings.json", "graph.json"):
        assert (run_dir / name).is_file()
    data = json.loads((run_dir / "findings.json").read_text(encoding="utf-8"))
    assert set(data) == {"findings", "scoreboard", "attack_paths"}
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["attested_by_user"] is True and "discovery" in manifest["timings_s"]
    graph = json.loads((run_dir / "graph.json").read_text(encoding="utf-8"))
    assert all("color" in n for n in graph["nodes"])


def test_run_refuses_without_attestation(tmp_path):
    res = runner.invoke(app, ["run", str(_repo(tmp_path)), "--no-llm", "--no-open", "--out", str(tmp_path / "o")],
                        input="n\n")
    assert res.exit_code == 2 and not (tmp_path / "o").exists()


def test_view_without_runs_is_a_clear_error(tmp_path):
    res = runner.invoke(app, ["view", "--out", str(tmp_path / "none"), "--no-open"])
    assert res.exit_code == 2 and "No runs found" in res.output


def test_policy_controls_from_policy_chunks():
    from preaudit.models import Evidence, Fact, FactKind
    from preaudit.pipeline import policy_controls

    ev = Evidence(file="docs/PSSI.md", line=3, snippet="Sauvegardes quotidiennes")
    facts = [Fact(kind=FactKind.POLICY_CHUNK, subject="policy:§1", attrs={"controls": ["8.13", "5.1"]}, evidence=ev),
             Fact(kind=FactKind.SERVICE, subject="svc:db", evidence=ev)]
    assert policy_controls(facts) == {"8.13", "5.1"}


def test_git_info_reads_files_without_running_git(tmp_path):
    from preaudit.pipeline import git_info

    g = tmp_path / "repo" / ".git"
    (g / "refs" / "heads").mkdir(parents=True)
    (g / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (g / "refs" / "heads" / "main").write_text("a" * 40 + "\n", encoding="utf-8")
    (g / "config").write_text('[core]\n\tfsmonitor = "calc.exe"\n[remote "origin"]\n\turl = https://example.invalid/r.git\n',
                              encoding="utf-8")
    (tmp_path / "repo" / "sub").mkdir()
    assert git_info(tmp_path / "repo" / "sub") == ("https://example.invalid/r.git", "a" * 40)
    assert git_info(tmp_path / "nothing") == (None, None)


def test_stage_warnings_are_kept(tmp_path):
    import json as _json

    from preaudit.render import write_outputs
    from tests.test_render import sample_result

    write_outputs(sample_result(), tmp_path, warnings=["docker-compose.yml: bad YAML at line 3"])
    assert _json.loads((tmp_path / "warnings.json").read_text(encoding="utf-8")) == ["docker-compose.yml: bad YAML at line 3"]
    assert "bad YAML at line 3" in (tmp_path / "dashboard.html").read_text(encoding="utf-8")


def test_module_warnings_are_collected(monkeypatch):
    import preaudit.detectors.base as base
    from preaudit.pipeline import module_warnings

    monkeypatch.setattr(base, "last_warnings", ["D-X crashed on svc:a"], raising=False)
    assert "detectors: D-X crashed on svc:a" in module_warnings()


def test_max_council_flag_reaches_settings(tmp_path, monkeypatch):
    seen = {}

    def fake_run(s, progress=None):
        seen["max"] = s.max_council_findings
        raise SystemExit(0)

    monkeypatch.setattr("preaudit.pipeline.run_audit", fake_run)
    runner.invoke(app, ["run", str(_repo(tmp_path)), "--i-own-this", "--no-open", "--max-council", "8",
                        "--out", str(tmp_path / "o")])
    assert seen["max"] == 8


def _failed(cand_id: str, error: str = "judge: qwen3.5:4b call failed: [WinError 10061] connection refused"):
    from preaudit.models import CandidateFinding, CouncilRecord

    cand = CandidateFinding.model_construct(candidate_id=cand_id)
    return CouncilRecord.model_construct(candidate=cand, reviewed_by_council=False, error=error)


def test_council_warnings_say_when_the_ai_never_ran():
    from preaudit.pipeline import council_warnings

    out = council_warnings({"C-0001": _failed("C-0001"), "C-0002": _failed("C-0002")}, "http://127.0.0.1:11434")
    assert len(out) == 1
    assert "0 of 2" in out[0] and "rules-only" in out[0] and "127.0.0.1:11434" in out[0]
    assert "connection refused" in out[0]


def test_council_warnings_list_each_partial_failure():
    from preaudit.models import CouncilRecord
    from preaudit.pipeline import council_warnings

    ok = CouncilRecord.model_construct(candidate=_failed("C-0001").candidate, reviewed_by_council=True, error=None)
    out = council_warnings({"C-0001": ok, "C-0002": _failed("C-0002", "auditor: invalid JSON twice")}, "h")
    assert out == ["council: C-0002 not reviewed by the AI (auditor: invalid JSON twice); rules-only result kept"]
    assert council_warnings({"C-0001": ok}, "h") == []


def test_ollama_down_is_reported_not_silent(tmp_path, monkeypatch):
    repo, out = _repo(tmp_path), tmp_path / "out"
    (repo / "docker-compose.yml").write_text(
        "services:\n  db:\n    image: postgres:16\n    ports:\n      - \"5432:5432\"\n", encoding="utf-8")
    from preaudit.models import CouncilRecord

    def dead(cand, ctx, mode="council"):
        return CouncilRecord(candidate=cand, error="judge: qwen3.5:4b call failed: connection refused")

    monkeypatch.setattr("preaudit.pipeline.judge_candidate", dead)
    res = runner.invoke(app, ["run", str(repo), "--i-own-this", "--offline", "--no-open", "--out", str(out)])
    assert res.exit_code == 0, res.output
    warnings = json.loads((next(out.iterdir()) / "warnings.json").read_text(encoding="utf-8"))
    assert any("rules-only" in w for w in warnings), warnings
    assert "rules-only" in res.output
