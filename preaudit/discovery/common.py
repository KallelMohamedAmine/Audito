"""Shared helpers for the discovery parsers: reading text, splitting lines, building Evidence.

Every parser cites evidence through `make_evidence()`, so line numbering is identical
everywhere (1-based, split on "\\n" only, the same way the verifier reads files).

Owner: Swizzy (TASKS.md §4 step 15).
"""
from __future__ import annotations

from pathlib import Path, PurePosixPath

from preaudit.models import Evidence, Fact, FactKind


def read_text(path: Path) -> str:
    """Read a file as UTF-8 (undecodable bytes replaced), BOM removed, newlines normalised to \\n."""
    text = path.read_bytes().decode("utf-8", errors="replace")
    if text.startswith("﻿"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def split_lines(text: str) -> list[str]:
    """Split normalised text into lines. Only "\\n" separates lines (unlike str.splitlines)."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def rel_posix(path: Path, root: Path) -> str:
    """Path relative to the target root, POSIX style ("api/app.py")."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def make_evidence(rel: str, lines: list[str], lineno: int) -> Evidence:
    """Evidence for 1-based `lineno` of file `rel`; the snippet is the stripped raw line."""
    lineno = max(1, min(lineno, len(lines))) if lines else 1
    snippet = lines[lineno - 1].strip() if lines else ""
    return Evidence(file=rel, line=lineno, snippet=snippet)


def fact(kind: FactKind, subject: str, rel: str, lines: list[str], lineno: int, **attrs) -> Fact:
    return Fact(kind=kind, subject=subject, attrs=attrs, evidence=make_evidence(rel, lines, lineno))


def resolve_rel(base_dir: str, ref: str) -> str:
    """Resolve `ref` (e.g. "./nginx/nginx.conf", "../x") against a POSIX dir relative to root.

    Returns a normalised POSIX path relative to root; may start with "../" if it escapes.
    """
    parts: list[str] = []
    for part in PurePosixPath(base_dir, ref.replace("\\", "/")).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if parts and parts[-1] != "..":
                parts.pop()
            else:
                parts.append("..")
        else:
            parts.append(part)
    return "/".join(parts) if parts else "."


def is_under(rel: str, directory: str) -> bool:
    """True if POSIX path `rel` is inside POSIX dir `directory` ("." = root)."""
    if directory in ("", "."):
        return not rel.startswith("../")
    return rel == directory or rel.startswith(directory.rstrip("/") + "/")


TRUE_WORDS = frozenset({"1", "true", "yes", "on"})


def is_debug_setting(key: str, value: str | None) -> bool:
    """Shared rule for DEBUG_FLAG (env files, compose environment, Dockerfile ENV)."""
    if value is None:
        return False
    k, v = key.strip().upper(), value.strip().strip("'\"").lower()
    if k in {"DEBUG", "FLASK_DEBUG", "APP_DEBUG", "DJANGO_DEBUG"} or k.endswith("_DEBUG"):
        return v in TRUE_WORDS
    if k in {"NODE_ENV", "FLASK_ENV", "APP_ENV", "ENV", "ENVIRONMENT", "RAILS_ENV"}:
        return v in {"development", "dev"}
    return False
