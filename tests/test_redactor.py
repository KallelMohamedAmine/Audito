"""Tests for stage ② privacy (Swizzy): patterns + redactor."""
import subprocess
from pathlib import Path

import pytest

from preaudit.discovery import discover
from preaudit.models import DiscoveryResult, Evidence, Fact, FactKind
from preaudit.privacy import redact
from preaudit.privacy.patterns import find_secrets, is_weak, shannon_entropy
from tests.test_discovery import make_shop


def _dr(files: dict[str, list[str]], facts: list[Fact] | None = None, root: str = ".") -> DiscoveryResult:
    return DiscoveryResult(root=root, files=list(files), facts=facts or [], raw_lines=files)


def test_redactor_replaces_value_keeps_line():
    env = Fact(kind=FactKind.ENV_VAR, subject="svc:api", attrs={"key": "DB_PASSWORD", "value": "souk123"},
               evidence=Evidence(file=".env", line=2, snippet="DB_PASSWORD=souk123"))
    r = redact(_dr({".env": ["# fake", "DB_PASSWORD=souk123", "NAME=shop"]}, [env]))
    assert r.files[".env"] == ["# fake", "DB_PASSWORD=<REDACTED:password>", "NAME=shop"]
    (ev,) = [f for f in r.facts if f.kind == FactKind.ENV_VAR]
    assert ev.evidence.line == 2 and ev.evidence.snippet == "DB_PASSWORD=<REDACTED:password>"
    assert ev.attrs["value"] == "<REDACTED>"
    (sec,) = [f for f in r.facts if f.kind == FactKind.SECRET]
    assert sec.subject == "secret:DB_PASSWORD" and sec.evidence.line == 2
    assert sec.attrs["type"] == "password" and sec.attrs["length"] == 7 and "souk123" not in str(sec.attrs)
    assert r.secrets_found == 1
    assert not hasattr(r, "raw_lines")


def test_code_vs_config_generic_rules():
    # code: only quoted literals count; config: bare values count too
    assert find_secrets('password = request.form["password"]', config_file=False) == []
    assert [h.value for h in find_secrets('connect(password="souk123")', config_file=False)] == ["souk123"]
    assert [h.value for h in find_secrets("POSTGRES_PASSWORD: souk123", config_file=True)] == ["souk123"]
    assert find_secrets("POSTGRES_PASSWORD_FILE: /run/secrets/db", config_file=True) == []
    assert find_secrets("DB_PASSWORD=${DB_PASSWORD}", config_file=True) == []
    assert find_secrets("TOKEN_EXPIRY=3600", config_file=True) == []


def test_known_formats_and_dsn():
    aws = "AKIA" + "Z" * 16
    gh = "gh" + "p_" + "a1B2" * 9
    jwt = "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxIn0abc" + "." + "c2lnbmF0dXJlLXZhbHVl"
    line = f"x = '{aws}' # {gh} {jwt}"
    types = [h.type for h in find_secrets(line, config_file=False)]
    assert types == ["aws_access_key", "github_token", "jwt"]
    (dsn,) = find_secrets("DATABASE_URL=postgres://souk:souk123@db:5432/souk", config_file=True)
    assert dsn.type == "dsn_password" and dsn.value == "souk123"


def test_weak_and_entropy():
    assert is_weak("changeme") and is_weak("dev") and not is_weak("k3J9x!pQz7Lm2Rt8")
    assert shannon_entropy("aaaa") == 0
    assert shannon_entropy("aB3dE5gH7jK9mN1pQ3sT") > 4.0
    (h,) = find_secrets("SIGNING_KEY=aB3dE5gH7jK9mN1pQ3sT", config_file=True)
    assert h.value == "aB3dE5gH7jK9mN1pQ3sT"


def test_pem_block_fully_redacted():
    body = ["MIIEvQ" + "A" * 40, "B" * 44]
    lines = ["-----BEGIN RSA PRIVATE KEY-----", *body, "-----END RSA PRIVATE KEY-----", "after"]
    r = redact(_dr({"key.pem": lines}))
    assert r.files["key.pem"] == [lines[0], "<REDACTED:private_key>", "<REDACTED:private_key>", lines[3], "after"]
    (sec,) = [f for f in r.facts if f.kind == FactKind.SECRET]
    assert sec.attrs["type"] == "private_key" and sec.evidence.line == 1


def test_shop_secrets_attached_to_services(tmp_path: Path):
    root = make_shop(tmp_path)
    r = redact(discover(root))
    secrets = {(f.evidence.file, f.attrs["key"]): f for f in r.facts if f.kind == FactKind.SECRET}
    assert set(secrets) == {(".env", "SECRET_KEY"), (".env", "DB_PASSWORD"),
                            ("docker-compose.yml", "dsn_password"), ("docker-compose.yml", "POSTGRES_PASSWORD")}
    assert secrets[(".env", "SECRET_KEY")].attrs["weak"] is True
    assert secrets[(".env", "SECRET_KEY")].attrs["services"] == ["svc:api"]
    assert secrets[("docker-compose.yml", "POSTGRES_PASSWORD")].attrs["services"] == ["svc:db"]
    assert "souk123" not in "\n".join(r.files["docker-compose.yml"])


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_env_tracked_by_git(tmp_path: Path):
    root = make_shop(tmp_path)
    try:
        _git("init", "-q", cwd=root)
        _git("add", ".env", cwd=root)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git not available")
    r = redact(discover(root))
    (tracked,) = [f for f in r.facts if f.kind == FactKind.SECRET and f.attrs["type"] == "env_tracked"]
    assert tracked.subject == "file:.env" and tracked.attrs["services"] == ["svc:api"]
    assert tracked.attrs["secrets_in_file"] == 2


def test_env_not_tracked_outside_git(tmp_path: Path):
    root = make_shop(tmp_path)
    r = redact(discover(root))
    assert not [f for f in r.facts if f.attrs.get("type") == "env_tracked"]
