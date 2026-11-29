"""Issue #24 pre-pitch fixes: --policy warning, empty-folder warning, BOM config, kb_version, compare across projects."""
import json

from typer.testing import CliRunner

from preaudit.cli import app
from preaudit.config import load_settings
from preaudit.discovery import discover
from preaudit.pipeline import _kb_version, policy_warnings

SOUK = "targets/souk-express"


def test_policy_option_warns_instead_of_silently_ignoring(tmp_path):
    pol = tmp_path / "PSSI.md"
    pol.write_text("# Politique\nLes journaux sont centralisés.\n", encoding="utf-8")
    assert policy_warnings(pol, []) == [
        "--policy is not supported in this version; PSSI.md was ignored (coverage unchanged)"]
    assert policy_warnings(None, []) == []
    out = tmp_path / "out"
    res = CliRunner().invoke(app, ["run", SOUK, "--no-llm", "--offline", "--i-own-this", "--no-open",
                                   "--policy", str(pol), "--out", str(out)])
    assert res.exit_code == 0, res.output
    run_dir = next(out.iterdir())
    warnings = json.loads((run_dir / "warnings.json").read_text(encoding="utf-8"))
    assert any("--policy is not supported" in w for w in warnings)


def test_empty_folder_says_readiness_is_not_meaningful(tmp_path):
    d = discover(tmp_path)
    assert any("No supported files found" in w for w in d.warnings)
    assert not any("No supported files found" in w for w in discover(SOUK).warnings)


def test_config_with_utf8_bom_loads(tmp_path):
    cfg = tmp_path / "audito.toml"
    cfg.write_bytes("﻿[models]\nprofile = \"lite\"\n".encode("utf-8"))
    assert load_settings(cfg, target=tmp_path).profile == "lite"


def test_kb_version_is_recorded():
    v = _kb_version()
    assert v and "2026-11-28" in v


def test_compare_names_both_folders_without_alarm(tmp_path):
    out = tmp_path / "out"
    for target in (SOUK, "targets/souk-express-hardened"):
        r = CliRunner().invoke(app, ["run", target, "--no-llm", "--offline", "--i-own-this", "--no-open", "--out", str(out)])
        assert r.exit_code == 0, r.output
    a, b = sorted(p.name for p in out.iterdir() if p.is_dir())
    res = CliRunner().invoke(app, ["compare", a, b, "--out", str(out), "--no-open"])
    assert res.exit_code == 0, res.output
    assert "Comparing two folders" in res.output        # neutral note: the demo compares a repo with its hardened twin
    assert "not be meaningful" not in res.output


def test_package_version_matches_the_release_tags():
    import tomllib
    from pathlib import Path

    import preaudit

    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["version"] == preaudit.__version__ == "1.1.2"
