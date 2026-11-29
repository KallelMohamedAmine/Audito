"""Product name is Audito; legacy names (preaudit) keep working."""
import runpy
import sys

import pytest

from preaudit import config
from preaudit.config import PRODUCT_NAME, Settings, env_flag, env_value, load_settings


def test_product_name_and_defaults():
    assert PRODUCT_NAME == "Audito"
    assert str(Settings(target=".").out_dir) == "audito-out"
    assert config.CACHE_DIR.name == ".audito-cache"


def test_new_env_name_wins_over_legacy(monkeypatch):
    monkeypatch.setenv("AUDITO_NO_CACHE", "1")
    monkeypatch.setenv("PREAUDIT_NO_CACHE", "0")
    assert env_flag("NO_CACHE")


def test_legacy_env_name_still_works(monkeypatch):
    monkeypatch.delenv("AUDITO_FAKE_LLM", raising=False)
    monkeypatch.setenv("PREAUDIT_FAKE_LLM", "1")
    assert env_flag("FAKE_LLM")
    assert env_value("MISSING_VAR", "d") == "d"


def test_config_file_new_then_legacy(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "preaudit.toml").write_text("[run]\nmax_council_findings = 3\n", encoding="utf-8")
    assert load_settings(target=tmp_path).max_council_findings == 3
    (tmp_path / "audito.toml").write_text("[run]\nmax_council_findings = 5\n", encoding="utf-8")
    assert load_settings(target=tmp_path).max_council_findings == 5


def test_python_m_audito_runs_the_cli(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["audito", "--help"])
    with pytest.raises(SystemExit) as e:
        runpy.run_module("audito", run_name="__main__")
    assert e.value.code == 0
    assert "Audito" in capsys.readouterr().out
