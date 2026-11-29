"""Tests for preaudit/store.py: run ids, folders, resolving and loading runs."""
import json
import shutil
from datetime import datetime
from pathlib import Path

import pytest

from preaudit.config import Settings
from preaudit.models import RunManifest
from preaudit.store import RunNotFoundError, list_runs, load_run, new_run, resolve_run

SAMPLE = Path(__file__).parent / "fixtures" / "outputs" / "sample_findings.json"
T = datetime(2026, 11, 28, 14, 5, 11)


def _settings(tmp_path: Path, name: str = "souk express") -> Settings:
    target = tmp_path / name
    target.mkdir(exist_ok=True)
    return Settings(target=target, out_dir=tmp_path / "out")


def _fake_run(s: Settings, now: datetime) -> str:
    run_id, folder = new_run(s, now=now)
    (folder / "manifest.json").write_text(
        RunManifest(run_id=run_id, product="Audit Blanc", target_root=str(s.target),
                    attested_by_user=True, profile="standard").model_dump_json(), encoding="utf-8")
    shutil.copy(SAMPLE, folder / "findings.json")
    (folder / "graph.json").write_text(json.dumps({"nodes": [{"id": "svc:db"}], "links": []}), encoding="utf-8")
    (folder / "council_transcripts").mkdir()
    (folder / "council_transcripts" / "C-0001.json").write_text('{"reviewed_by_council": true}', encoding="utf-8")
    return run_id


def test_new_run_id_format_and_only_out_dir_created(tmp_path):
    s = _settings(tmp_path)
    run_id, folder = new_run(s, now=T)
    assert run_id == "2026-11-28T14-05-11_souk-express"
    assert folder == tmp_path / "out" / run_id and folder.is_dir()
    assert list((tmp_path / "souk express").iterdir()) == []  # target untouched


def test_same_second_runs_do_not_collide(tmp_path):
    s = _settings(tmp_path)
    ids = [new_run(s, now=T)[0] for _ in range(3)]
    assert ids == ["2026-11-28T14-05-11_souk-express", "2026-11-28T14-05-11_souk-express-2",
                   "2026-11-28T14-05-11_souk-express-3"]


def test_last_resolves_to_newest_and_load_round_trips(tmp_path):
    s = _settings(tmp_path)
    old = _fake_run(s, T)
    new = _fake_run(s, datetime(2026, 11, 28, 15, 0, 0))
    out = tmp_path / "out"
    assert list_runs(out) == [old, new]
    assert resolve_run("last", out).name == new
    r = load_run("last", out)
    assert r.manifest.run_id == new
    assert len(r.findings) == 4 and r.findings[0].criticality == "Critique"
    assert r.scoreboard.readiness_pct == pytest.approx(92.86)
    assert r.graph["nodes"][0]["id"] == "svc:db"
    assert r.transcripts == {"C-0001": {"reviewed_by_council": True}}
    assert load_run(old, out).manifest.run_id == old           # by id
    assert load_run(out / old).manifest.run_id == old          # by path


def test_missing_runs_raise_clear_error(tmp_path):
    with pytest.raises(RunNotFoundError):
        load_run("last", tmp_path / "nothing")
    with pytest.raises(RunNotFoundError):
        resolve_run("2020-01-01T00-00-00_x", tmp_path)
