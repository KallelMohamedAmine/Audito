"""Tests for stage ⑤ detectors (Swizzy): each detector on a tiny fixture where it must fire,
and one where it must NOT fire. Fixture repos are written to tmp_path (fake values only)."""
from pathlib import Path

import pytest

from preaudit.config import Settings
from preaudit.detectors import REGISTRY, base, run_detectors
from preaudit.detectors.deps import band_from_score
from preaudit.discovery import discover
from preaudit.graph import attack_paths, build_graph
from preaudit.models import AuditContext, CandidateFinding
from preaudit.privacy import redact
from tests.test_discovery import make_shop


def audit(root: Path, vulns: dict | None = None) -> list[CandidateFinding]:
    r = redact(discover(root))
    g = build_graph(r.facts)
    ctx = AuditContext(settings=Settings(target=root), root=str(root), files=r.files, facts=r.facts, graph=g,
                       paths=attack_paths(g), vulns=vulns or {})
    cands = run_detectors(ctx)
    for c in cands:  # every citation must point at the real (redacted) line
        for e in c.evidence:
            assert r.files[e.file][e.line - 1].strip() == e.snippet, (c.detector_id, e)
    return cands


def repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return tmp_path


def ids(cands, detector: str) -> list[str]:
    return [c.node_id for c in cands if c.detector_id == detector]


HARD = """services:
  web:
    image: nginx:1.27
    user: "101:101"
    ports: ["443:443"]
    networks: [front]
    restart: unless-stopped
    healthcheck: {test: ["CMD", "true"]}
    logging: {driver: json-file}
    deploy: {resources: {limits: {memory: 128M}}}
  api:
    image: shop/api:1.4.2
    user: "10001:10001"
    networks: [front, back]
    restart: unless-stopped
    healthcheck: {test: ["CMD", "true"]}
    logging: {driver: json-file}
    deploy: {resources: {limits: {memory: 256M}}}
  db:
    image: postgres:16.4
    user: "999:999"
    ports:
      - target: 5432
        published: 5432
        host_ip: 127.0.0.1
    networks: [back]
    volumes: [pgdata:/var/lib/postgresql/data]
    restart: unless-stopped
    healthcheck: {test: ["CMD", "pg_isready"]}
    deploy: {resources: {limits: {memory: 512M}}}
  backup:
    image: shop/pg-backup:2.0.0
    user: "10002:10002"
    command: ["sh", "-c", "pg_dump -h db shop"]
    networks: [back]
    restart: unless-stopped
    healthcheck: {test: ["CMD", "true"]}
    logging: {driver: json-file}
    deploy: {resources: {limits: {memory: 64M}}}
networks:
  front: {}
  back: {internal: true}
volumes:
  pgdata: {}
"""


def test_hardened_stack_yields_nothing(tmp_path: Path):
    assert audit(repo(tmp_path, {"docker-compose.yml": HARD})) == []


def test_registry_has_all_22_detectors():
    got = sorted(c.id for c in REGISTRY)
    assert got == sorted(["D-NET-01", "D-NET-02", "D-NET-03", "D-NET-04", "D-PRIV-01", "D-PRIV-02", "D-SEC-01",
                          "D-SEC-02", "D-AUTH-01", "D-AUTH-02", "D-CFG-01", "D-CFG-02", "D-DEP-01", "D-DEP-02",
                          "D-CAP-01", "D-RED-01", "D-BAK-01", "D-LOG-01", "D-CRY-01", "D-CODE-01", "D-CODE-02",
                          "D-ENV-01"])


# ---------- network ----------

def test_net01_fires_on_public_db_not_loopback(tmp_path: Path):
    c = audit(repo(tmp_path / "a", {"docker-compose.yml": HARD.replace("host_ip: 127.0.0.1", "host_ip: 0.0.0.0")}))
    (d,) = [x for x in c if x.detector_id == "D-NET-01"]
    assert d.node_id == "svc:db" and d.reachable_from_internet and d.candidate_controls == ["8.20", "8.22"]
    assert d.attack_path_ids and d.severity_band == (80, 95)
    assert ids(audit(repo(tmp_path / "b", {"docker-compose.yml": HARD})), "D-NET-01") == []


def test_net02_db_on_default_with_exposed_proxy(tmp_path: Path):
    text = "services:\n  web:\n    image: nginx:1.27\n    ports: ['80:80']\n  db:\n    image: postgres:16\n"
    c = audit(repo(tmp_path, {"docker-compose.yml": text}))
    (d,) = [x for x in c if x.detector_id == "D-NET-02"]
    assert d.node_id == "svc:db" and [e.line for e in d.evidence] == [5, 2]


def test_net03_and_net04(tmp_path: Path):
    files = {"docker-compose.yml": "services:\n  proxy:\n    image: nginx:1.27\n    ports: ['80:80']\n"
                                   "  api:\n    image: shop/api:1.0\n    ports: ['8000:8000']\n",
             "nginx/nginx.conf": "server {\n  listen 80;\n  location / { proxy_pass http://api:8000; }\n}\n"}
    c = audit(repo(tmp_path / "a", files))
    (n3,) = [x for x in c if x.detector_id == "D-NET-03"]
    assert n3.node_id == "svc:proxy" and n3.evidence[0].line == 2
    assert ids(c, "D-NET-04") == ["svc:api"]
    files["nginx/nginx.conf"] = ("server {\n  listen 80;\n  return 301 https://$host$request_uri;\n}\n"
                                 "server {\n  listen 443 ssl;\n  ssl_certificate /c.pem;\n}\n")
    files["docker-compose.yml"] = files["docker-compose.yml"].replace("    ports: ['8000:8000']\n", "")
    c = audit(repo(tmp_path / "b", files))
    assert ids(c, "D-NET-03") == [] and ids(c, "D-NET-04") == []


# ---------- privilege ----------

def test_priv01_root_vs_user(tmp_path: Path):
    files = {"docker-compose.yml": "services:\n  api:\n    build: ./api\n  worker:\n    build: ./worker\n"
                                   "  cache:\n    image: redis:7.4\n  ok:\n    image: x:1\n    user: '1000'\n",
             "api/Dockerfile": "FROM python:3.12\nCMD python app.py\n",
             "worker/Dockerfile": "FROM python:3.12\nUSER app\n"}
    c = audit(repo(tmp_path, files))
    assert sorted(ids(c, "D-PRIV-01")) == ["svc:api", "svc:cache"]
    (api,) = [x for x in c if x.detector_id == "D-PRIV-01" and x.node_id == "svc:api"]
    assert [e.file for e in api.evidence] == ["docker-compose.yml", "api/Dockerfile"]


def test_priv02_privileged_and_socket(tmp_path: Path):
    text = ("services:\n  agent:\n    image: a:1\n    user: '1'\n    privileged: true\n    volumes:\n"
            "      - /var/run/docker.sock:/var/run/docker.sock\n  ok:\n    image: b:1\n    user: '1'\n")
    c = audit(repo(tmp_path, {"docker-compose.yml": text}))
    hits = [(x.node_id, x.evidence[0].line) for x in c if x.detector_id == "D-PRIV-02"]
    assert hits == [("svc:agent", 5), ("svc:agent", 7)]


# ---------- secrets & auth ----------

def test_sec01_compose_secret_but_not_placeholder_or_example(tmp_path: Path):
    files = {"docker-compose.yml": "services:\n  db:\n    image: postgres:16\n    environment:\n"
                                   "      POSTGRES_PASSWORD: souk123\n  db2:\n    image: postgres:16\n"
                                   "    environment:\n      POSTGRES_PASSWORD: ${DB_PASSWORD}\n",
             ".env.example": "SECRET_KEY=changeme\n"}
    c = audit(repo(tmp_path, files))
    (s,) = [x for x in c if x.detector_id == "D-SEC-01"]
    assert s.node_id == "secret:POSTGRES_PASSWORD" and "souk123" not in s.model_dump_json()
    assert ids(c, "D-AUTH-02") == []          # .env.example placeholders are never flagged


def test_sec01_untracked_env_ignored_tracked_flagged(tmp_path: Path):
    import subprocess
    root = make_shop(tmp_path)
    try:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git not available")
    c = audit(root)                                       # git repo, .env NOT added
    assert not [x for x in c if x.detector_id == "D-SEC-01" and x.evidence[0].file == ".env"]
    assert ids(c, "D-SEC-02") == []
    assert ids(c, "D-AUTH-02") == ["secret:SECRET_KEY"]   # weak key flagged wherever it lives
    subprocess.run(["git", "add", ".env"], cwd=root, check=True, capture_output=True)
    c = audit(root)
    assert ids(c, "D-SEC-02") == ["file:.env"]
    assert {x.node_id for x in c if x.detector_id == "D-SEC-01" and x.evidence[0].file == ".env"} == \
        {"secret:SECRET_KEY", "secret:DB_PASSWORD"}


def test_auth01_and_auth02(tmp_path: Path):
    files = {"app.py": ("@app.route('/admin/users')\ndef a():\n    pass\n"
                        "@app.route('/orders/<i>')\n@login_required\ndef b(i):\n    pass\n"
                        "@app.get('/health')\ndef c():\n    pass\n"
                        "@app.post('/api/items')\ndef d():\n    pass\n"
                        "app.config['SECRET_KEY'] = 'k9Qz2Lm8Rt4Vx7Pa1Sd6Fg3Hj5Kl0ZxCvBnM'\n"
                        "app.secret_key = 'dev'\n")}
    c = audit(repo(tmp_path, files))
    assert sorted(ids(c, "D-AUTH-01")) == ["route:GET /admin/users", "route:POST /api/items"]
    (a2,) = [x for x in c if x.detector_id == "D-AUTH-02"]
    assert a2.evidence[0].line == 15 and "weak" in a2.title     # the strong 36-char key is not flagged


# ---------- config ----------

def test_cfg01_debug_not_in_dev_files(tmp_path: Path):
    files = {"docker-compose.yml": "services:\n  api:\n    image: a:1\n    environment:\n      FLASK_DEBUG: '1'\n",
             "docker-compose.dev.yml": "services:\n  api:\n    environment:\n      DEBUG: 'true'\n",
             ".env.local": "DEBUG=1\n"}
    c = audit(repo(tmp_path, files))
    (d,) = [x for x in c if x.detector_id == "D-CFG-01"]
    assert d.node_id == "svc:api" and [(e.file, e.line) for e in d.evidence] == [("docker-compose.yml", 5)]
    assert d.candidate_controls[0] == "8.9"


def test_cfg02_latest_and_missing_tag_not_digest_or_stage(tmp_path: Path):
    files = {"docker-compose.yml": "services:\n  a:\n    image: redis:latest\n  b:\n    image: memcached\n"
                                   "  c:\n    image: nginx@sha256:abc\n  d:\n    build: ./d\n",
             "d/Dockerfile": "FROM node AS build\nFROM build\nUSER node\n"}
    c = audit(repo(tmp_path, files))
    assert sorted(ids(c, "D-CFG-02")) == ["svc:a", "svc:b"]


def test_env01_seed_data_in_prod(tmp_path: Path):
    text = ("services:\n  db:\n    image: postgres:16\n    volumes:\n"
            "      - ./seeds/demo.sql:/docker-entrypoint-initdb.d/demo.sql\n"
            "  api:\n    image: a:1\n    environment:\n      LOAD_FIXTURES: 'true'\n")
    c = audit(repo(tmp_path, {"docker-compose.yml": text}))
    assert sorted(ids(c, "D-ENV-01")) == ["svc:api", "svc:db"]
    assert ids(audit(repo(tmp_path / "b", {"docker-compose.yml": HARD})), "D-ENV-01") == []


# ---------- deps ----------

VULNS = {"pypi/pyyaml@5.3.1": [{"id": "GHSA-fake-0001", "summary": "fake", "aliases": [], "score": 9.8,
                                "severity": None, "fixed": ["5.4"]}]}


def test_dep01_fires_on_unreachable_worker(tmp_path: Path):
    root = make_shop(tmp_path)
    c = audit(root, vulns=VULNS)
    (d,) = [x for x in c if x.detector_id == "D-DEP-01"]
    assert d.node_id == "svc:worker" and d.reachable_from_internet is False   # the council's FP to dismiss
    assert d.severity_band == (80, 90) and "5.4" in d.remediation_hint
    assert d.evidence[0].file == "worker/requirements.txt" and d.evidence[0].line == 1
    assert ids(audit(make_shop(tmp_path / "b")), "D-DEP-01") == []               # no OSV data, no candidate


def test_dep02_unpinned_unless_locked(tmp_path: Path):
    c = audit(repo(tmp_path / "a", {"requirements.txt": "flask\nrequests>=2\nrich==13.7.1\n"}))
    (d,) = [x for x in c if x.detector_id == "D-DEP-02"]
    assert [e.line for e in d.evidence] == [1, 2]
    c = audit(repo(tmp_path / "b", {"requirements.txt": "flask\n", "poetry.lock": ""}))
    assert ids(c, "D-DEP-02") == []


def test_band_from_score():
    assert band_from_score(9.8) == (80, 90) and band_from_score(7.5) == (65, 75)
    assert band_from_score(3.1) == (40, 50) and band_from_score(None) == (50, 70)


# ---------- resilience ----------

def test_resilience_detectors(tmp_path: Path):
    text = ("services:\n  proxy:\n    image: nginx:1.27\n  api:\n    image: a:1\n    logging:\n      driver: none\n"
            "  db:\n    image: postgres:16\n    volumes:\n      - pg:/var/lib/postgresql/data\nvolumes:\n  pg: {}\n")
    c = audit(repo(tmp_path / "a", {"docker-compose.yml": text}))
    assert sorted(ids(c, "D-CAP-01")) == ["svc:api", "svc:db", "svc:proxy"]
    assert sorted(ids(c, "D-RED-01")) == ["svc:api", "svc:db"]            # the proxy is not a critical service
    assert ids(c, "D-BAK-01") == ["svc:db"]
    (lg,) = [x for x in c if x.detector_id == "D-LOG-01"]
    assert lg.node_id == "svc:api" and lg.evidence[0].line == 7 and "driver: none" in lg.title
    hard = audit(repo(tmp_path / "b", {"docker-compose.yml": HARD}))
    assert hard == []


def test_red01_skips_oneshot_jobs_not_apps_or_datastores(tmp_path: Path):
    # post-freeze fix for the held-out FP (one-shot backup job flagged for no restart/healthcheck)
    text = ("services:\n"
            "  nightly_backup:\n    image: example.invalid/snapshot:1.0\n"
            "  db_migrate:\n    image: example.invalid/tool:1.0\n    restart: \"no\"\n"
            "  api:\n    image: example.invalid/api:1.0\n    restart: \"no\"\n"
            "  cron_db:\n    image: postgres:16\n    restart: \"no\"\n")
    c = audit(repo(tmp_path, {"docker-compose.yml": text}))
    # backup job and `restart: "no"` migration job are skipped; a plain app with restart "no" still fires,
    # and a datastore is never treated as a one-shot job
    assert sorted(ids(c, "D-RED-01")) == ["svc:api", "svc:cron_db"]


def test_log01_satisfied_by_app_logging(tmp_path: Path):
    files = {"docker-compose.yml": "services:\n  api:\n    build: ./api\n",
             "api/app.py": "import logging\nlogging.basicConfig(level=logging.INFO)\n"}
    assert ids(audit(repo(tmp_path, files)), "D-LOG-01") == []


# ---------- code ----------

def test_code_detectors_on_shop(tmp_path: Path):
    c = audit(make_shop(tmp_path))
    assert ids(c, "D-CODE-01") == ["svc:api"] and ids(c, "D-CODE-02") == ["svc:api"] and ids(c, "D-CRY-01") == ["svc:api"]
    clean = {"app.py": "import bcrypt\ndef h(password):\n    return bcrypt.hashpw(password, bcrypt.gensalt())\n"
                       "def q(cur, i):\n    cur.execute('SELECT 1 WHERE id = %s', (i,))\n"}
    c = audit(repo(tmp_path / "b", clean))
    assert ids(c, "D-CODE-01") == ids(c, "D-CODE-02") == ids(c, "D-CRY-01") == []


# ---------- runner ----------

def test_runner_numbers_sorts_dedupes_and_survives_crash(tmp_path: Path, monkeypatch):
    class Boom(base.Detector):
        id = "D-BOOM"

        def run(self, ctx):
            raise RuntimeError("bug")
    monkeypatch.setattr(base, "REGISTRY", [*base.REGISTRY, Boom])
    c = audit(make_shop(tmp_path))
    assert [x.candidate_id for x in c] == [f"C-{i:04d}" for i in range(1, len(c) + 1)]
    bands = [x.severity_band[1] for x in c]
    assert bands == sorted(bands, reverse=True)
    assert len({x.fingerprint for x in c}) == len(c)
    assert base.last_warnings and "D-BOOM" in base.last_warnings[0]


def test_fingerprints_stable_when_lines_shift(tmp_path: Path):
    a = {x.fingerprint for x in audit(make_shop(tmp_path / "a"))}
    root = make_shop(tmp_path / "b")
    p = root / "docker-compose.yml"
    p.write_text("# a new comment shifts every line\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    assert {x.fingerprint for x in audit(root)} == a
