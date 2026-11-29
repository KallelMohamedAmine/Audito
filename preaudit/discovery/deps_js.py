"""package.json -> DEPENDENCY facts (stage ①, discovery).

Takes `dependencies` + `devDependencies`.
`"express": "4.17.1"`  -> pinned, version "4.17.1"
`"express": "^4.17.1"` -> pinned False, version "4.17.1" (the floor of the range)
Anything else (`*`, `latest`, `>=1`, git URLs) -> pinned False, version None.
Subject `dep:npm/<name>`. Line = the line holding `"name": "spec"`.

Owner: Swizzy (TASKS.md §4 step 6).
"""
from __future__ import annotations

import json
import re

from preaudit.discovery.common import fact
from preaudit.models import Fact, FactKind

_EXACT = re.compile(r"^(?:=|v)?(\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)$")
_RANGE_FLOOR = re.compile(r"^[\^~](\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)$")


def parse_spec(spec: str) -> tuple[str | None, bool]:
    spec = spec.strip()
    if m := _EXACT.match(spec):
        return m.group(1), True
    if m := _RANGE_FLOOR.match(spec):
        return m.group(1), False
    return None, False


def parse(rel: str, text: str, lines: list[str], subject: str | None = None,
          warnings: list[str] | None = None) -> list[Fact]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        if warnings is not None:
            warnings.append(f"{rel}: invalid JSON, skipped")
        return []
    if not isinstance(data, dict):
        return []
    facts: list[Fact] = []
    for section, dev in (("dependencies", False), ("devDependencies", True)):
        deps = data.get(section) or {}
        if not isinstance(deps, dict):
            continue
        # search lines after the section key so a name in another section is not cited
        start = next((i for i, ln in enumerate(lines) if f'"{section}"' in ln), 0)
        for name, spec in deps.items():
            spec = str(spec)
            pattern = re.compile(r'"' + re.escape(name) + r'"\s*:')
            lineno = next((i + 1 for i in range(start, len(lines)) if pattern.search(lines[i])), start + 1)
            version, pinned = parse_spec(spec)
            facts.append(fact(FactKind.DEPENDENCY, f"dep:npm/{name}", rel, lines, lineno, manifest=rel,
                              dev=dev, ecosystem="npm", name=name, version=version, pinned=pinned, spec=spec))
    return facts
