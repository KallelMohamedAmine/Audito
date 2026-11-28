"""Tests for stage ① discovery (Swizzy). Step 1: walker + classify."""
from pathlib import Path

import pytest

from preaudit.discovery.walker import classify, walk


def _write(p: Path, text: str = "x\n") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _rel(paths: list[Path], root: Path) -> set[str]:
    return {p.relative_to(root.resolve()).as_posix() for p in paths}


# ---------- walk ----------

def test_walker_skips_node_modules(tmp_path: Path):
    _write(tmp_path / "app.js")
    _write(tmp_path / "node_modules" / "lib" / "index.js")
    _write(tmp_path / ".git" / "config")
    _write(tmp_path / "api" / "__pycache__" / "x.py")
    _write(tmp_path / ".venv" / "lib" / "site.py")
    _write(tmp_path / "preaudit-out" / "run" / "findings.json")
    assert _rel(walk(tmp_path), tmp_path) == {"app.js"}


def test_walker_skips_big_and_binary_files(tmp_path: Path):
    _write(tmp_path / "ok.py", "print(1)\n")
    (tmp_path / "big.txt").write_bytes(b"a" * 2_000)
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00")
    assert _rel(walk(tmp_path, max_bytes=1_000), tmp_path) == {"ok.py"}


def test_walker_max_files(tmp_path: Path):
    for i in range(10):
        _write(tmp_path / f"f{i}.py")
    assert len(walk(tmp_path, max_files=3)) == 3


def test_walker_rejects_non_directory(tmp_path: Path):
    with pytest.raises(NotADirectoryError):
        walk(_write(tmp_path / "file.txt"))


def _symlink_or_skip(link: Path, target: Path, is_dir: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=is_dir)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not permitted on this machine (Windows without Developer Mode)")


def test_symlink_outside_root_ignored(tmp_path: Path):
    root = tmp_path / "repo"
    outside = _write(tmp_path / "outside" / "secret.env", "PASSWORD=x\n")
    _write(root / "docker-compose.yml", "services: {}\n")
    inside = _write(root / "real.py")
    _symlink_or_skip(root / "leak.env", outside)
    _symlink_or_skip(root / "alias.py", inside)
    _symlink_or_skip(root / "outdir", outside.parent, is_dir=True)
    assert _rel(walk(root), root) == {"docker-compose.yml", "real.py", "alias.py"}


# ---------- classify ----------

@pytest.mark.parametrize("path,kind", [
    ("docker-compose.yml", "compose"),
    ("docker-compose.prod.yaml", "compose"),
    ("compose.yaml", "compose"),
    ("deploy/compose.override.yml", "compose"),
    ("api/Dockerfile", "dockerfile"),
    ("Dockerfile.worker", "dockerfile"),
    (".env", "env"),
    (".env.production", "env"),
    ("requirements.txt", "req_py"),
    ("requirements-dev.txt", "req_py"),
    ("pyproject.toml", "pyproject"),
    ("web/package.json", "package_json"),
    ("nginx.conf", "nginx"),
    ("nginx/default.conf", "nginx"),
    ("deploy/nginx/sites/app.conf", "nginx"),
    ("api/app.py", "py"),
    ("web/server.js", "js"),
    ("web/src/index.ts", "js"),
])
def test_walker_classifies_compose(path: str, kind: str):
    assert classify(Path(path)) == kind


@pytest.mark.parametrize("path", [
    "README.md", "conf/app.conf", "package-lock.json", "config.yml", "notes.txt", "logo.png",
])
def test_classify_ignores_other_files(path: str):
    assert classify(Path(path)) is None


# ---------- yaml_lines (step 2) ----------

from preaudit.discovery import yaml_lines as yl  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "core" / "shop"


def test_yaml_ports_item_line_is_exact():
    root = yl.load((FIXTURE / "docker-compose.yml").read_text(encoding="utf-8"))
    ports = yl.get(root, "services", "db", "ports")
    assert isinstance(ports, yl.SequenceNode)
    item = yl.seq(ports)[0]
    assert yl.line(item) == 31
    assert yl.scalar(item) == "5432:5432"
    assert yl.line(yl.get_key(yl.get(root, "services"), "db")) == 28


def test_yaml_scalar_keeps_raw_text_not_sexagesimal():
    root = yl.load("ports:\n  - 22:22\n")
    assert yl.scalar(yl.seq(yl.get(root, "ports"))[0]) == "22:22"   # safe_load would give 1342


def test_yaml_to_plain_and_missing_keys():
    root = yl.load("a:\n  b: [1, 2]\n  c: {d: true}\n")
    assert yl.to_plain(root) == {"a": {"b": [1, 2], "c": {"d": True}}}
    assert yl.get(root, "a", "zzz") is None
    assert yl.get(root, "a", "b", "c") is None
    assert yl.load("") is None


def test_yaml_merge_keys_followed():
    text = "x: &base\n  restart: always\n  image: a\ny:\n  <<: *base\n  image: b\n"
    root = yl.load(text)
    assert yl.scalar(yl.get(root, "y", "image")) == "b"          # own key wins
    assert yl.scalar(yl.get(root, "y", "restart")) == "always"   # merged key found
    assert yl.line(yl.get(root, "y", "restart")) == 2            # line of the anchor's value


# ---------- compose (step 3) ----------

from preaudit.discovery import compose  # noqa: E402
from preaudit.discovery.common import read_text, split_lines  # noqa: E402
from preaudit.models import FactKind  # noqa: E402


def _compose_facts(text: str, rel: str = "docker-compose.yml"):
    warnings: list[str] = []
    facts = compose.parse(rel, text, split_lines(text), warnings)
    return facts, warnings


def _fixture_compose():
    text = read_text(FIXTURE / "docker-compose.yml")
    return compose.parse("docker-compose.yml", text, split_lines(text)), split_lines(text)


def _of(facts, kind, subject=None):
    return [f for f in facts if f.kind == kind and (subject is None or f.subject == subject)]


def test_compose_spec_example_db():
    facts, _ = _fixture_compose()
    (svc,) = _of(facts, FactKind.SERVICE, "svc:db")
    assert svc.attrs["datastore"] is True and svc.evidence.line == 28
    (img,) = _of(facts, FactKind.IMAGE, "svc:db")
    assert (img.attrs["name"], img.attrs["tag"], img.evidence.line) == ("postgres", "15", 29)
    (port,) = _of(facts, FactKind.PORT_PUBLISHED, "svc:db")
    assert port.attrs.items() >= {"host_ip": "0.0.0.0", "host_port": 5432, "container_port": 5432}.items()
    assert port.evidence.line == 31 and port.evidence.snippet == '- "5432:5432"'
    (net,) = _of(facts, FactKind.SERVICE_NETWORK, "svc:db")
    assert net.attrs["network"] == "default" and net.attrs["implicit"] is True and net.evidence.line == 28


def test_compose_ports_forms():
    text = (
        "services:\n"
        "  a:\n"
        "    image: x:1\n"
        "    ports:\n"
        '      - "5432:5432"\n'
        '      - "127.0.0.1:9000:9000"\n'
        '      - "3000"\n'
        "      - target: 80\n"
        "        published: 8080\n"
        "        host_ip: 10.0.0.5\n"
        "      - 22:22\n"
        '      - "[::1]:6379:6379/tcp"\n'
        "    expose:\n"
        '      - "7000"\n'
    )
    facts, _ = _compose_facts(text)
    got = [(f.attrs["host_ip"], f.attrs["host_port"], f.attrs["container_port"], f.evidence.line)
           for f in _of(facts, FactKind.PORT_PUBLISHED)]
    assert got == [
        ("0.0.0.0", 5432, 5432, 5),
        ("127.0.0.1", 9000, 9000, 6),
        ("0.0.0.0", None, 3000, 7),
        ("10.0.0.5", 8080, 80, 8),
        ("0.0.0.0", 22, 22, 11),
        ("::1", 6379, 6379, 12),
    ]  # expose: never becomes PORT_PUBLISHED


def test_compose_implicit_default_network():
    facts, _ = _fixture_compose()
    nets = {f.subject: f.attrs["network"] for f in _of(facts, FactKind.SERVICE_NETWORK)}
    assert nets == {"svc:nginx": "default", "svc:api": "default", "svc:redis": "default",
                    "svc:db": "default", "svc:worker": "backend_internal"}


def test_compose_internal_network():
    facts, lines = _fixture_compose()
    (net,) = _of(facts, FactKind.NETWORK)
    assert net.subject == "net:backend_internal" and net.attrs["internal"] is True
    assert lines[net.evidence.line - 1].strip() == "backend_internal:"


def test_compose_line_numbers_exact():
    facts, lines = _fixture_compose()
    assert facts
    for f in facts:
        assert f.evidence.snippet == lines[f.evidence.line - 1].strip(), f


def test_compose_service_attrs_and_other_facts():
    facts, _ = _fixture_compose()
    (api,) = _of(facts, FactKind.SERVICE, "svc:api")
    assert api.attrs["build_context"] == "api" and api.attrs["dockerfile"] == "api/Dockerfile"
    assert api.attrs["env_files"] == [".env"]
    (nginx,) = _of(facts, FactKind.SERVICE, "svc:nginx")
    assert nginx.attrs["proxy"] is True and nginx.attrs["datastore"] is False
    (redis_img,) = _of(facts, FactKind.IMAGE, "svc:redis")
    assert redis_img.attrs["tag"] == "latest" and redis_img.attrs["tag_explicit"] is True
    assert {f.attrs["target"] for f in _of(facts, FactKind.DEPENDS_ON, "svc:api")} == {"svc:db", "svc:redis"}
    env = {f.attrs["key"]: f.attrs["value"] for f in _of(facts, FactKind.ENV_VAR, "svc:api")}
    assert env["DB_HOST"] == "db"
    assert [f.attrs["key"] for f in _of(facts, FactKind.DEBUG_FLAG)] == ["FLASK_DEBUG"]
    (vol,) = _of(facts, FactKind.VOLUME, "svc:nginx")
    assert vol.attrs["source_rel"] == "nginx/nginx.conf" and vol.attrs["type"] == "bind"
    (limits,) = _of(facts, FactKind.RESOURCE_LIMITS)
    assert limits.subject == "svc:worker" and limits.evidence.snippet == "limits:"
    assert [f.subject for f in _of(facts, FactKind.RESTART_POLICY)] == ["svc:worker"]
    assert [f.subject for f in _of(facts, FactKind.HEALTHCHECK)] == ["svc:worker"]
    assert _of(facts, FactKind.PRIVILEGED) == [] and _of(facts, FactKind.LOGGING) == []


def test_compose_privileged_socket_user_logging_backup():
    text = (
        "services:\n"
        "  agent:\n"
        "    image: agent\n"
        "    privileged: true\n"
        "    user: root\n"
        "    volumes:\n"
        "      - /var/run/docker.sock:/var/run/docker.sock\n"
        "    logging:\n"
        "      driver: none\n"
        "    environment:\n"
        "      NODE_ENV: development\n"
        "      EMPTY:\n"
        "  backup:\n"
        "    image: postgres:15\n"
        '    command: ["sh", "-c", "pg_dump -h db > /b/dump.sql"]\n'
    )
    facts, _ = _compose_facts(text)
    assert [f.evidence.line for f in _of(facts, FactKind.PRIVILEGED)] == [4]
    (user,) = _of(facts, FactKind.USER)
    assert user.attrs["root"] is True
    (vol,) = _of(facts, FactKind.VOLUME)
    assert vol.attrs["docker_sock"] is True
    (log,) = _of(facts, FactKind.LOGGING)
    assert log.attrs == log.attrs | {"driver": "none", "configured": False}
    env = {f.attrs["key"]: f.attrs["value"] for f in _of(facts, FactKind.ENV_VAR)}
    assert env == {"NODE_ENV": "development", "EMPTY": None}
    assert [f.subject for f in _of(facts, FactKind.DEBUG_FLAG)] == ["svc:agent"]
    (bk,) = _of(facts, FactKind.BACKUP_JOB)
    assert bk.subject == "svc:backup" and bk.attrs["how"] == "backup"


def test_compose_bad_yaml_warns_not_crash():
    facts, warnings = _compose_facts("services: [unclosed\n")
    assert facts == [] and warnings and "invalid YAML" in warnings[0]


def test_parse_image_forms():
    assert compose.parse_image("redis")["tag"] == "latest"
    assert compose.parse_image("registry:5000/org/app:1.2").items() >= {"name": "registry:5000/org/app", "tag": "1.2"}.items()
    assert compose.parse_image("registry:5000/org/app")["tag_explicit"] is False
    d = compose.parse_image("nginx@sha256:abc")
    assert d["digest"] == "sha256:abc" and d["name"] == "nginx"


# ---------- nginx (step 4) ----------

from preaudit.discovery import dockerfile, envfile, nginx  # noqa: E402


def _parse_with(mod, text: str, rel: str, **kw):
    return mod.parse(rel, text, split_lines(text), **kw)


def test_nginx_plain_http_no_redirect():
    facts = _parse_with(nginx, read_text(FIXTURE / "nginx" / "nginx.conf"), "nginx/nginx.conf")
    (listen,) = _of(facts, FactKind.LISTEN)
    assert listen.attrs["port"] == 80 and listen.attrs["ssl"] is False
    assert listen.attrs["redirect_https"] is False and listen.evidence.line == 4
    assert _of(facts, FactKind.TLS) == []
    assert listen.subject == "svc:nginx"


def test_nginx_proxy_pass_host():
    text = read_text(FIXTURE / "nginx" / "nginx.conf")
    facts = _parse_with(nginx, text, "nginx/nginx.conf", subject="svc:web")
    (pp,) = _of(facts, FactKind.PROXY_PASS)
    assert (pp.attrs["host"], pp.attrs["port"], pp.evidence.line, pp.subject) == ("api", 8000, 7, "svc:web")


def test_nginx_tls_redirect_and_upstream():
    text = (
        "upstream backend {\n"
        "    server api:8000;\n"
        "    server api2:8001;\n"
        "}\n"
        "server {\n"
        "    listen 80;\n"
        "    return 301 https://$host$request_uri;\n"
        "}\n"
        "server {\n"
        "    listen 443 ssl http2;   # tls\n"
        "    listen [::]:443 ssl;\n"
        "    ssl_certificate /etc/ssl/cert.pem;\n"
        "    location / { proxy_pass http://backend; }\n"
        "}\n"
    )
    facts = _parse_with(nginx, text, "nginx.conf")
    listens = [(f.attrs["port"], f.attrs["ssl"], f.attrs["redirect_https"], f.evidence.line)
               for f in _of(facts, FactKind.LISTEN)]
    assert listens == [(80, False, True, 6), (443, True, False, 10), (443, True, False, 11)]
    assert [f.evidence.line for f in _of(facts, FactKind.TLS)] == [12]
    assert [(f.attrs["host"], f.attrs["port"], f.evidence.line) for f in _of(facts, FactKind.PROXY_PASS)] == \
        [("api", 8000, 13), ("api2", 8001, 13)]


# ---------- dockerfile + envfile (step 5) ----------

def test_dockerfile_no_user():
    text = read_text(FIXTURE / "api" / "Dockerfile")
    facts = _parse_with(dockerfile, text, "api/Dockerfile", subject="svc:api")
    (user,) = _of(facts, FactKind.USER)
    assert user.attrs["has_user"] is False and user.attrs["root"] is True
    assert user.evidence.line == 1 and user.subject == "svc:api"
    (img,) = _of(facts, FactKind.IMAGE)
    assert (img.attrs["name"], img.attrs["tag"], img.attrs["exposed"]) == ("python", "3.11-slim", ["8000"])


def test_dockerfile_multistage_user_env_healthcheck():
    text = (
        "FROM node:20 AS build\n"
        "USER node\n"
        "RUN npm ci && \\\n"
        "    npm run build\n"
        "FROM build\n"
        "ENV NODE_ENV=development PORT=3000\n"
        "ENV LEGACY some value\n"
        "HEALTHCHECK CMD curl -f http://localhost/ || exit 1\n"
        "USER 1000\n"
    )
    facts = _parse_with(dockerfile, text, "Dockerfile")
    imgs = _of(facts, FactKind.IMAGE)
    assert [i.attrs["final"] for i in imgs] == [False, True] and imgs[1].attrs["from_stage"] is True
    (user,) = _of(facts, FactKind.USER)
    assert (user.attrs["user"], user.attrs["root"], user.evidence.line) == ("1000", False, 9)
    env = {f.attrs["key"]: f.attrs["value"] for f in _of(facts, FactKind.ENV_VAR)}
    assert env == {"NODE_ENV": "development", "PORT": "3000", "LEGACY": "some value"}
    assert [f.evidence.line for f in _of(facts, FactKind.DEBUG_FLAG)] == [6]
    assert _of(facts, FactKind.HEALTHCHECK)[0].attrs["disabled"] is False


def test_dockerfile_final_stage_user_root_even_if_builder_has_user():
    facts = _parse_with(dockerfile, "FROM a AS b\nUSER app\nFROM python:3.12\nCMD x\n", "Dockerfile")
    (user,) = _of(facts, FactKind.USER)
    assert user.attrs["has_user"] is False and user.evidence.line == 3


def test_env_debug_flag():
    text = ("# comment\nDEBUG=True\nexport FLASK_DEBUG=1\nNODE_ENV=production\n"
            "SECRET_KEY='changeme'  \nNAME=x # trailing\n")
    facts = _parse_with(envfile, text, ".env", subject="svc:api")
    assert [(f.attrs["key"], f.evidence.line) for f in _of(facts, FactKind.DEBUG_FLAG)] == \
        [("DEBUG", 2), ("FLASK_DEBUG", 3)]
    env = {f.attrs["key"]: f.attrs["value"] for f in _of(facts, FactKind.ENV_VAR)}
    assert env == {"DEBUG": "True", "FLASK_DEBUG": "1", "NODE_ENV": "production",
                   "SECRET_KEY": "changeme", "NAME": "x"}
    assert envfile.is_example_env(".env.example") and not envfile.is_example_env(".env")


# ---------- deps (step 6) ----------

from preaudit.discovery import deps_js, deps_py, js_source, py_source  # noqa: E402


def test_requirements_pinned_vs_unpinned():
    facts = _parse_with(deps_py, read_text(FIXTURE / "api" / "requirements.txt"), "api/requirements.txt")
    got = {f.attrs["name"]: (f.attrs["version"], f.attrs["pinned"], f.evidence.line) for f in facts}
    assert got == {"flask": ("2.0.1", True, 2), "requests": (None, False, 3), "psycopg2-binary": ("2.9.1", True, 4)}
    assert facts[0].subject == "dep:pypi/flask" and facts[0].attrs["ecosystem"] == "PyPI"


def test_requirements_edge_cases():
    text = ("-r base.txt\n-e git+https://x/y.git#egg=y\nDjango[argon2]==4.2.1 ; python_version > '3.8'\n"
            "Flask_Login===0.6.2\nnumpy==1.*\nrich~=13.0\n  # comment\n")
    got = {f.attrs["name"]: (f.attrs["version"], f.attrs["pinned"]) for f in _parse_with(deps_py, text, "r.txt")}
    assert got == {"django": ("4.2.1", True), "flask-login": ("0.6.2", True), "numpy": (None, False),
                   "rich": (None, False)}


def test_pyproject_dependencies():
    text = ('[project]\nname = "x"\ndependencies = [\n  "fastapi==0.95.0",\n  "pydantic>=2",\n]\n'
            '[tool.poetry.dependencies]\npython = "^3.11"\nrequests = "2.31.0"\n')
    facts = deps_py.parse_pyproject("pyproject.toml", text, split_lines(text))
    got = {f.attrs["name"]: (f.attrs["version"], f.attrs["pinned"], f.evidence.line) for f in facts}
    assert got == {"fastapi": ("0.95.0", True, 4), "pydantic": (None, False, 5), "requests": ("2.31.0", True, 9)}


def test_package_json_pinned_and_ranges():
    text = ('{\n  "name": "shop",\n  "dependencies": {\n    "express": "4.17.1",\n    "lodash": "^4.17.20",\n'
            '    "left-pad": "*"\n  },\n  "devDependencies": {\n    "jest": "~29.0.0"\n  }\n}\n')
    facts = _parse_with(deps_js, text, "package.json")
    got = {f.attrs["name"]: (f.attrs["version"], f.attrs["pinned"], f.attrs["dev"], f.evidence.line) for f in facts}
    assert got == {"express": ("4.17.1", True, False, 4), "lodash": ("4.17.20", False, False, 5),
                   "left-pad": (None, False, False, 6), "jest": ("29.0.0", False, True, 9)}
    assert facts[0].subject == "dep:npm/express"


# ---------- py_source (step 7) ----------

def _app_facts():
    text = read_text(FIXTURE / "api" / "app.py")
    lines = split_lines(text)
    return py_source.parse("api/app.py", text, lines, subject="svc:api"), lines


def _line_of(lines: list[str], needle: str) -> int:
    return next(i + 1 for i, ln in enumerate(lines) if needle in ln)


def test_py_source_each_pattern_once_with_lines():
    facts, lines = _app_facts()
    routes = {f.subject: (f.attrs["has_auth"], f.evidence.line) for f in _of(facts, FactKind.ROUTE)}
    assert routes == {
        "route:GET /admin/orders": (False, _line_of(lines, '"/admin/orders"')),
        "route:GET /orders/<order_id>": (True, _line_of(lines, '"/orders/<order_id>"')),
        "route:GET /health": (False, _line_of(lines, '"/health"')),
    }
    (sql,) = _of(facts, FactKind.SQL_CONCAT)
    assert sql.evidence.line == _line_of(lines, "cur.execute(") and sql.attrs["form"] == "fstring"
    assert sql.subject == "svc:api" and sql.attrs["function"] == "get_order"
    (weak,) = _of(facts, FactKind.WEAK_HASH)
    assert weak.evidence.line == _line_of(lines, "hashlib.md5") and weak.attrs["algo"] == "md5"
    (danger,) = _of(facts, FactKind.DANGEROUS_CALL)
    assert danger.evidence.line == _line_of(lines, "eval(") and danger.attrs["call"] == "eval"
    (debug,) = _of(facts, FactKind.DEBUG_FLAG)
    assert debug.evidence.line == _line_of(lines, "debug=True")
    (log,) = _of(facts, FactKind.LOGGING)
    assert log.evidence.line == _line_of(lines, "basicConfig") and log.attrs["configured"] is True
    for f in facts:
        assert f.evidence.snippet == lines[f.evidence.line - 1].strip()


def test_py_source_safe_patterns_not_flagged():
    text = (
        "import hashlib, yaml\n"
        "def checksum(data):\n"
        "    return hashlib.md5(data).hexdigest()\n"          # not about passwords
        "def q(cur, oid):\n"
        "    cur.execute('SELECT * FROM t WHERE id = %s', (oid,))\n"
        "    yaml.load(s, Loader=yaml.SafeLoader)\n"
        "    app.run(debug=False)\n"
    )
    assert py_source.parse("x.py", text, split_lines(text)) == []


def test_py_source_variants():
    text = (
        "from fastapi import Depends\n"
        "@router.post('/users')\n"
        "def create(user=Depends(get_current_user)):\n"
        "    sql = 'DELETE FROM u WHERE id=' + uid\n"
        "    db.execute(sql)\n"
        "    pickle.loads(blob)\n"
        "    yaml.load(blob)\n"
        "@app.route('/admin', methods=['GET', 'POST'])\n"
        "def admin():\n"
        "    pw_hash = hashlib.sha1(pwd.encode())\n"
        "    cur.execute('SELECT %s' % name)\n"
    )
    facts = py_source.parse("x.py", text, split_lines(text))
    routes = {f.subject: f.attrs["has_auth"] for f in _of(facts, FactKind.ROUTE)}
    assert routes == {"route:POST /users": True, "route:GET /admin": False, "route:POST /admin": False}
    sql = [(f.evidence.line, f.attrs["form"], f.attrs["via"]) for f in _of(facts, FactKind.SQL_CONCAT)]
    assert sql == [(5, "concat", "variable"), (11, "percent", "inline")]
    assert [f.attrs["call"] for f in _of(facts, FactKind.DANGEROUS_CALL)] == ["pickle.loads", "yaml.load"]
    assert [f.evidence.line for f in _of(facts, FactKind.WEAK_HASH)] == [10]


def test_py_source_syntax_error_warns():
    warnings: list[str] = []
    assert py_source.parse("bad.py", "def (:\n", ["def (:"], warnings=warnings) == []
    assert "syntax error" in warnings[0]


# ---------- js_source (step 8) ----------

def test_js_routes_eval_sql():
    text = (
        "const app = express();\n"
        "app.get('/admin/stats', (req, res) => res.json(stats));\n"
        "app.post('/orders', requireAuth, createOrder);\n"
        "router.use('/account', verifyToken);\n"
        "router.get('/account/me', me);\n"
        "// app.get('/commented', x)\n"
        "const r = eval(req.query.expr);\n"
        "db.query(`SELECT * FROM orders WHERE id = ${req.params.id}`);\n"
        "db.query('SELECT * FROM t WHERE id = ' + id);\n"
        "db.query('SELECT * FROM t WHERE id = ?', [id]);\n"
    )
    facts = _parse_with(js_source, text, "server.js", subject="svc:web")
    routes = {f.subject: (f.attrs["has_auth"], f.evidence.line) for f in _of(facts, FactKind.ROUTE)}
    assert routes == {"route:GET /admin/stats": (False, 2), "route:POST /orders": (True, 3),
                      "route:GET /account/me": (True, 5)}
    assert [f.evidence.line for f in _of(facts, FactKind.DANGEROUS_CALL)] == [7]
    assert [(f.evidence.line, f.attrs["form"]) for f in _of(facts, FactKind.SQL_CONCAT)] == \
        [(8, "template"), (9, "concat")]


# ---------- discover() end to end (step 15) ----------

import shutil  # noqa: E402

from preaudit.config import Settings  # noqa: E402
from preaudit.discovery import discover  # noqa: E402

SHOP_ENV = "# fake values for tests only\nSECRET_KEY=changeme\nDB_PASSWORD=souk123\nDEBUG=True\n"


def make_shop(tmp_path: Path) -> Path:
    """Copy the fixture stack to tmp_path and add its (gitignored) .env at runtime."""
    root = tmp_path / "shop"
    shutil.copytree(FIXTURE, root)
    (root / ".env").write_text(SHOP_ENV, encoding="utf-8")
    return root


def test_discover_fixture_links_files_to_services(tmp_path: Path):
    root = make_shop(tmp_path)
    r = discover(root, Settings(target=root))
    assert r.warnings == []
    assert {"docker-compose.yml", "api/app.py", "api/Dockerfile", "nginx/nginx.conf", ".env"} <= set(r.files)
    by = lambda kind: [f for f in r.facts if f.kind == kind]  # noqa: E731
    (api_user,) = [f for f in by(FactKind.USER) if f.subject == "svc:api"]
    assert api_user.attrs["has_user"] is False and api_user.evidence.file == "api/Dockerfile"
    assert {f.subject for f in by(FactKind.LISTEN)} == {"svc:nginx"}
    deps = {(f.attrs["name"], tuple(f.attrs["services"])) for f in by(FactKind.DEPENDENCY)}
    assert ("flask", ("svc:api",)) in deps and ("pyyaml", ("svc:worker",)) in deps
    routes = [f for f in by(FactKind.ROUTE)]
    assert routes and all(f.attrs["services"] == ["svc:api"] for f in routes)
    env = [f for f in by(FactKind.ENV_VAR) if f.evidence.file == ".env"]
    assert env and all(f.subject == "svc:api" for f in env)
    assert all(f.attrs["locked"] is False for f in by(FactKind.DEPENDENCY))
    for f in r.facts:  # exact lines everywhere
        assert f.evidence.snippet == r.raw_lines[f.evidence.file][f.evidence.line - 1].strip()


def test_discover_without_compose_uses_implicit_app(tmp_path: Path):
    (tmp_path / "app.py").write_text("@app.route('/admin')\ndef a():\n    pass\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("flask==2.0.1\n", encoding="utf-8")
    (tmp_path / "poetry.lock").write_text("", encoding="utf-8")
    r = discover(tmp_path)
    (route,) = [f for f in r.facts if f.kind == FactKind.ROUTE]
    assert route.attrs["services"] == ["svc:app"] and route.attrs["implicit_app"] is True
    (dep,) = [f for f in r.facts if f.kind == FactKind.DEPENDENCY]
    assert dep.attrs["locked"] is True


def test_discover_never_crashes_on_bad_files(tmp_path: Path):
    (tmp_path / "docker-compose.yml").write_text("services: [\n", encoding="utf-8")
    (tmp_path / "bad.py").write_text("def (:\n", encoding="utf-8")
    (tmp_path / "package.json").write_text("{nope", encoding="utf-8")
    r = discover(tmp_path)
    assert r.facts == [] and len(r.warnings) == 3


def test_discover_backup_script(tmp_path: Path):
    (tmp_path / "docker-compose.yml").write_text("services:\n  db:\n    image: postgres:16\n", encoding="utf-8")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "nightly.sh").write_text("#!/bin/sh\npg_dump -h db shop > /backups/x.sql\n", encoding="utf-8")
    r = discover(tmp_path)
    (bk,) = [f for f in r.facts if f.kind == FactKind.BACKUP_JOB]
    assert bk.evidence.file == "scripts/nightly.sh" and bk.evidence.line == 2 and bk.attrs["how"] == "pg_dump"
