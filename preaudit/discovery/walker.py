"""Safe file walk + classification by file type (stage ①, discovery).

`walk()` lists the files of a target repository that are worth reading, without
ever leaving the root, following hostile symlinks, or reading huge/binary files.
`classify()` maps a path to the parser that should read it (or None).

We only *read* the target: nothing here executes, imports or modifies it.
Owner: Swizzy (TASKS.md §4 step 1).
"""
from __future__ import annotations

import fnmatch
import os
from pathlib import Path

SKIP_DIRS: frozenset[str] = frozenset({
    ".git", "node_modules", "venv", ".venv", "dist", "build", "__pycache__", "audito-out", "preaudit-out",
})
SNIFF_BYTES = 1024

FileKind = str  # "compose" | "dockerfile" | "env" | "req_py" | "pyproject" | "package_json" | "nginx" | "py" | "js"


def _is_inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _is_binary(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            return b"\x00" in fh.read(SNIFF_BYTES)
    except OSError:
        return True  # unreadable: treat as not worth reading


def walk(root: Path | str, max_files: int = 5000, max_bytes: int = 1_000_000) -> list[Path]:
    """Return the readable text files under `root`, sorted, as absolute paths.

    Skips SKIP_DIRS, symlinks (files or dirs) that resolve outside `root`, files larger
    than `max_bytes`, binary files (NUL byte in the first 1,024 bytes) and stops after
    `max_files` files. Directory symlinks are never descended (prevents loops).
    """
    root = Path(root).resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"target is not a directory: {root}")

    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        # prune in place: skip listed dirs and any symlinked dir (inside or outside root)
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and not (Path(dirpath) / d).is_symlink()
        )
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.is_symlink():
                try:
                    target = p.resolve(strict=True)
                except (OSError, RuntimeError):
                    continue  # broken or looping link
                if not _is_inside(target, root):
                    continue
            try:
                if not p.is_file() or p.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            if _is_binary(p):
                continue
            found.append(p)
            if len(found) >= max_files:
                return found
    return found


def classify(path: Path | str) -> FileKind | None:
    """Map a file path to the parser kind that should read it, or None to ignore it."""
    p = Path(path)
    name = p.name
    lower = name.lower()

    if fnmatch.fnmatch(lower, "docker-compose*.y*ml") or fnmatch.fnmatch(lower, "compose*.y*ml"):
        return "compose"
    if name.startswith("Dockerfile"):
        return "dockerfile"
    if name.startswith(".env"):
        return "env"
    if fnmatch.fnmatch(lower, "requirements*.txt"):
        return "req_py"
    if lower == "pyproject.toml":
        return "pyproject"
    if lower == "package.json":
        return "package_json"
    if lower.endswith(".conf") and ("nginx" in lower or "nginx" in (part.lower() for part in p.parent.parts)):
        return "nginx"
    if lower.endswith(".py"):
        return "py"
    if lower.endswith((".js", ".ts")):
        return "js"
    return None
