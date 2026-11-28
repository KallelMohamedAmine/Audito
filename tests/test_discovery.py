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
