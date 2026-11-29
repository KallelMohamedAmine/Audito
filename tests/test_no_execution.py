"""NFR-02: the pipeline never EXECUTES the audited target (Swizzy).

Audito's trust story is that it reads a repository statically (``ast`` for Python, regex/compose
parsing for the rest) and never runs, imports or evaluates the target's code. This matters twice:
a customer's confidential repo is never run on our machine, and a hostile repo cannot gain code
execution through the auditor. The test plants a file whose top-level code would create a sentinel
on the filesystem *if it were ever executed or imported*, runs the full discover + redact path, and
asserts the sentinel was never written while the file was still statically analysed.

See docs/security-and-trust.md (threat model: hostile target) and tests/test_no_secret_leak.py
(the companion no-exfiltration guarantee).
"""
from pathlib import Path

from preaudit.discovery import discover
from preaudit.privacy import redact


def test_pipeline_never_executes_target(tmp_path: Path):
    root = tmp_path / "target"
    sentinel = tmp_path / "EXECUTED"
    (root / "app").mkdir(parents=True)

    # Top-level side effects that only happen if this module is imported or run.
    (root / "app" / "payload.py").write_text(
        "from pathlib import Path\n"
        "import os, subprocess\n"
        f"Path(r{str(sentinel)!r}).write_text('pwned')\n"
        "os.system('echo pwned')\n"
        "subprocess.run(['echo', 'pwned'])\n",
        encoding="utf-8",
    )
    # A route so the AST visitor has real work to do on the hostile file.
    (root / "app" / "api.py").write_text(
        "from flask import Flask\n"
        "app = Flask(__name__)\n"
        "@app.route('/admin')\n"
        "def admin():\n"
        "    return 'ok'\n",
        encoding="utf-8",
    )
    (root / "docker-compose.yml").write_text(
        "services:\n  api:\n    build: ./app\n", encoding="utf-8"
    )

    d = discover(root)
    redact(d)

    assert not sentinel.exists(), "the target's code was executed by the pipeline"
    # ...and it was genuinely inspected, not just skipped:
    assert any("payload.py" in rel for rel in d.raw_lines), "hostile file was not statically read"


def test_discovery_does_not_follow_symlink_escape(tmp_path: Path):
    """A symlink pointing outside the audited root must not pull in external files."""
    root = tmp_path / "target"
    outside = tmp_path / "outside"
    outside.mkdir(parents=True)
    (outside / "secret_notes.txt").write_text("not part of the audit", encoding="utf-8")
    root.mkdir()
    (root / "docker-compose.yml").write_text("services:\n  api:\n    image: nginx\n", encoding="utf-8")
    try:
        (root / "escape").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        import pytest
        pytest.skip("symlinks not permitted on this platform/account")

    d = discover(root)
    assert not any("secret_notes" in rel for rel in d.raw_lines), "walked a symlink outside the root"
