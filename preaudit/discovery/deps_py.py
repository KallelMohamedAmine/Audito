"""requirements*.txt / pyproject.toml -> DEPENDENCY facts (stage ①, discovery).

`flask==2.0.1` -> {ecosystem: "PyPI", name: "flask", version: "2.0.1", pinned: True}
`flask>=2`     -> {pinned: False, version: None}
Names are normalised (PEP 503: lower-case, runs of -_. become "-"). Subject `dep:pypi/<name>`.

Owner: Swizzy (TASKS.md §4 step 6).
"""
from __future__ import annotations

import re
import tomllib

from preaudit.discovery.common import fact
from preaudit.models import Fact, FactKind

_REQ = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*(.*)$")
_EXACT = re.compile(r"^===?\s*([A-Za-z0-9][A-Za-z0-9.+!_-]*)$")


def normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirement(spec: str) -> dict | None:
    """'flask[async]==2.0.1 ; python_version>"3"' -> {name, version, pinned, spec}. None if not a requirement."""
    spec = spec.split(";", 1)[0].strip()
    spec = re.split(r"\s+#", spec, maxsplit=1)[0].strip()
    if not spec or spec.startswith(("-", "#")) or "://" in spec or spec.startswith((".", "/")):
        return None
    m = _REQ.match(spec)
    if not m:
        return None
    name, constraint = m.group(1), m.group(3).strip().replace(" ", "")
    exact = _EXACT.match(constraint)
    pinned = bool(exact) and "*" not in constraint and "," not in constraint
    return {"ecosystem": "PyPI", "name": normalize_name(name), "version": exact.group(1) if pinned else None,
            "pinned": pinned, "spec": constraint}


def parse(rel: str, text: str, lines: list[str], subject: str | None = None,
          warnings: list[str] | None = None) -> list[Fact]:
    """requirements*.txt, line by line."""
    facts: list[Fact] = []
    for lineno, raw in enumerate(lines, start=1):
        req = parse_requirement(raw)
        if req:
            facts.append(fact(FactKind.DEPENDENCY, f"dep:pypi/{req['name']}", rel, lines, lineno,
                              manifest=rel, dev=False, **req))
    return facts


def _find_line(lines: list[str], needle: str, start: int = 0) -> int:
    for i in range(start, len(lines)):
        if needle in lines[i]:
            return i + 1
    return 1


def parse_pyproject(rel: str, text: str, lines: list[str], subject: str | None = None,
                    warnings: list[str] | None = None) -> list[Fact]:
    """pyproject.toml: [project].dependencies (+ optional) and [tool.poetry.*dependencies]."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        if warnings is not None:
            warnings.append(f"{rel}: invalid TOML, skipped")
        return []
    facts: list[Fact] = []
    project = data.get("project", {}) or {}
    specs: list[tuple[str, bool]] = [(s, False) for s in project.get("dependencies", []) or []]
    for group in (project.get("optional-dependencies", {}) or {}).values():
        specs.extend((s, True) for s in group or [])
    for spec, dev in specs:
        req = parse_requirement(spec)
        if req:
            facts.append(fact(FactKind.DEPENDENCY, f"dep:pypi/{req['name']}", rel, lines,
                              _find_line(lines, spec), manifest=rel, dev=dev, **req))
    poetry = (data.get("tool", {}) or {}).get("poetry", {}) or {}
    sections = [(poetry.get("dependencies", {}) or {}, False), (poetry.get("dev-dependencies", {}) or {}, True)]
    for gname, group in (poetry.get("group", {}) or {}).items():
        sections.append(((group or {}).get("dependencies", {}) or {}, True))
    for deps, dev in sections:
        for name, value in deps.items():
            if name.lower() == "python":
                continue
            version_spec = value if isinstance(value, str) else (value or {}).get("version", "")
            version_spec = str(version_spec).replace(" ", "")
            exact = re.fullmatch(r"=?=?(\d[\w.+!-]*)", version_spec)
            pinned = bool(exact)
            facts.append(fact(FactKind.DEPENDENCY, f"dep:pypi/{normalize_name(name)}", rel, lines,
                              _find_line(lines, name), manifest=rel, dev=dev, ecosystem="PyPI",
                              name=normalize_name(name), version=exact.group(1) if exact else None,
                              pinned=pinned, spec=version_spec))
    return facts
