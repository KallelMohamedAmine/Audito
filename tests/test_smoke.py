"""Skeleton smoke test: the walking skeleton runs end-to-end on stubs."""
from pathlib import Path

from preaudit.config import Settings
from preaudit.models import Evidence, Fact, FactKind
from preaudit.pipeline import run_audit


def test_models_build():
    f = Fact(kind=FactKind.SERVICE, subject="svc:db", evidence=Evidence(file="docker-compose.yml", line=28, snippet="db:"))
    assert f.kind is FactKind.SERVICE


def test_pipeline_runs_on_empty_repo(tmp_path: Path):
    target = tmp_path / "repo"
    target.mkdir()
    (target / "README.md").write_text("hello", encoding="utf-8")
    s = Settings(target=target, out_dir=tmp_path / "out", no_llm=True, offline=True, i_own_this=True)
    result = run_audit(s)
    run_dir = tmp_path / "out" / result.manifest.run_id
    assert (run_dir / "findings.json").exists()
    assert (run_dir / "manifest.json").exists()
