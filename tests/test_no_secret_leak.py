"""NFR-01: no secret VALUE survives stage ② (Swizzy).

A fixture repo is filled with fake secrets built at runtime (never committed as literals, so
GitHub push protection is not triggered). After discover + redact, none of them may appear
in the redacted files, the facts, or the JSON dump of the result.
"""
import json
from pathlib import Path

from preaudit.discovery import discover
from preaudit.privacy import redact

SECRETS = {
    "aws": "AKIA" + "Q" * 16,
    "github": "gh" + "p_" + "Zx9" * 12,
    "jwt": "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiI0MiJ9xyz" + "." + "ZmFrZS1zaWduYXR1cmU",
    "dsn": "dsnPw" + "9876",
    "env": "envSecret" + "4242",
    "compose": "composePw" + "777",
    "py_literal": "pyLiteral" + "555",
    "pem_body": "MIIEow" + "IBAAKCAQEA" + "x" * 30,
    "entropy": "Rk8" + "zQ2vLp9XwT4mN7bC1d",
}


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_no_secret_leaks(tmp_path: Path):
    s = SECRETS
    _write(tmp_path, "docker-compose.yml",
           "services:\n"
           "  api:\n"
           "    build: ./api\n"
           "    environment:\n"
           f"      - DATABASE_URL=postgres://shop:{s['dsn']}@db:5432/shop\n"
           f"      - GITHUB_TOKEN={s['github']}\n"
           "  db:\n"
           "    image: postgres:16\n"
           "    environment:\n"
           f"      POSTGRES_PASSWORD: {s['compose']}\n")
    _write(tmp_path, ".env", f"SECRET_KEY={s['env']}\nAWS_ACCESS_KEY_ID={s['aws']}\nSESSION_KEY={s['entropy']}\n")
    _write(tmp_path, "api/app.py",
           "import psycopg2\n"
           f"conn = psycopg2.connect(password=\"{s['py_literal']}\")\n"
           f"TOKEN = '{s['jwt']}'\n")
    _write(tmp_path, "api/Dockerfile", f"FROM python:3.12\nENV API_KEY={s['env']}\n")
    _write(tmp_path, "certs/server.pem",
           f"-----BEGIN PRIVATE KEY-----\n{s['pem_body']}\n-----END PRIVATE KEY-----\n")

    d = discover(tmp_path)
    assert any(s["env"] in "".join(lines) for lines in d.raw_lines.values())  # raw text did contain them
    r = redact(d)

    dumped = json.dumps(r.model_dump(), ensure_ascii=False)
    texts = "\n".join("\n".join(lines) for lines in r.files.values())
    for name, value in SECRETS.items():
        assert value not in texts, f"{name} leaked into redacted files"
        assert value not in dumped, f"{name} leaked into facts/result JSON"
    assert r.secrets_found >= len(SECRETS) - 1   # the pem body is one hit with the BEGIN line
    assert "raw_lines" not in r.model_dump()
