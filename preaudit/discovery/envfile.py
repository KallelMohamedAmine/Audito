""".env files -> ENV_VAR / DEBUG_FLAG facts (stage ①, discovery).

`KEY=VALUE` (also `export KEY=VALUE`, quoted values, trailing `# comments`) -> ENV_VAR.
`DEBUG=True|1`, `FLASK_DEBUG=1`, `NODE_ENV=development`, … -> DEBUG_FLAG.
Values are RAW here; the redactor (stage ②) removes secret values before anything else reads them.

Owner: Swizzy (TASKS.md §4 step 5).
"""
from __future__ import annotations

import re

from preaudit.discovery.common import fact, is_debug_setting
from preaudit.models import Fact, FactKind

_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(.*)$")
EXAMPLE_MARKERS = ("example", "sample", "template", "dist", "defaults")


def is_example_env(rel: str) -> bool:
    """`.env.example`, `.env.sample`, `.env.template`…: meant to be committed, with placeholders."""
    name = rel.rsplit("/", 1)[-1].lower()
    return any(m in name for m in EXAMPLE_MARKERS)


def _value(raw: str) -> str:
    raw = raw.strip()
    if raw[:1] in {"'", '"'}:
        q = raw[0]
        end = raw.find(q, 1)
        return raw[1:end] if end != -1 else raw[1:]
    return re.split(r"\s+#", raw, maxsplit=1)[0].strip()


def parse(rel: str, text: str, lines: list[str], subject: str | None = None,
          warnings: list[str] | None = None) -> list[Fact]:
    subject = subject or f"file:{rel}"
    example = is_example_env(rel)
    facts: list[Fact] = []
    for lineno, raw in enumerate(lines, start=1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = _LINE.match(raw)
        if not m:
            continue
        key, value = m.group(1), _value(m.group(2))
        facts.append(fact(FactKind.ENV_VAR, subject, rel, lines, lineno, key=key, value=value,
                          source="env", example=example))
        if is_debug_setting(key, value):
            facts.append(fact(FactKind.DEBUG_FLAG, subject, rel, lines, lineno, key=key, value=value,
                              source="env", example=example))
    return facts
