"""Dockerfile -> IMAGE / USER / ENV_VAR / HEALTHCHECK facts (stage ①, discovery).

* `FROM x:tag [AS name]` -> IMAGE per stage (attrs `final`, `from_stage` for `FROM builder`).
* `USER` -> one effective USER fact for the FINAL stage. **Absence matters**: with no USER
  in the final stage we emit `USER {has_user: False}` cited at the final FROM line.
* `EXPOSE` -> exposed ports, stored on the final IMAGE fact (`exposed`); they are not published.
* `ENV` -> ENV_VAR (+ DEBUG_FLAG); `HEALTHCHECK` -> HEALTHCHECK.

The subject is the compose service built from this Dockerfile (linked by `build:`), passed in
by `discover()`. Owner: Swizzy (TASKS.md §4 step 5).
"""
from __future__ import annotations

import re
import shlex

from preaudit.discovery.common import fact, is_debug_setting
from preaudit.discovery.compose import ROOT_USERS, parse_image
from preaudit.models import Fact, FactKind


def logical_lines(lines: list[str]) -> list[tuple[int, str]]:
    """Join `\\` continuations; returns (first_line_number, joined_text), skipping comments/blanks."""
    out: list[tuple[int, str]] = []
    buf, start = "", 0
    for lineno, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not buf and (not stripped or stripped.startswith("#")):
            continue
        if buf and stripped.startswith("#"):
            continue  # comment lines inside a continuation are ignored by docker
        if not buf:
            start = lineno
        if stripped.endswith("\\"):
            buf += stripped[:-1] + " "
            continue
        out.append((start, buf + stripped))
        buf = ""
    if buf:
        out.append((start, buf))
    return out


def _env_pairs(arg: str) -> list[tuple[str, str]]:
    first = arg.split(None, 1)[0] if arg.split() else ""
    if "=" not in first:  # legacy form: ENV KEY value with spaces
        key, _, value = arg.partition(" ")
        return [(key, value.strip())] if key else []
    try:
        tokens = shlex.split(arg, posix=True)
    except ValueError:
        tokens = arg.split()
    return [(t.split("=", 1)[0], t.split("=", 1)[1]) for t in tokens if "=" in t]


def parse(rel: str, text: str, lines: list[str], subject: str | None = None,
          warnings: list[str] | None = None) -> list[Fact]:
    subject = subject or f"file:{rel}"
    facts: list[Fact] = []
    stages: list[str] = []                       # stage names ("" if unnamed)
    final_from: Fact | None = None
    stage_user: tuple[str, int] | None = None    # last USER of the current stage
    exposed: list[str] = []

    for lineno, line in logical_lines(lines):
        instr, _, arg = line.partition(" ")
        instr, arg = instr.upper(), arg.strip()
        if instr == "FROM":
            tokens = [t for t in arg.split() if not t.startswith("--")]
            ref = tokens[0] if tokens else ""
            name = tokens[2] if len(tokens) >= 3 and tokens[1].lower() == "as" else ""
            from_stage = ref != "" and ref in stages
            attrs = {"source": "dockerfile", "stage_index": len(stages), "stage_name": name,
                     "from_stage": from_stage, "scratch": ref == "scratch"}
            if from_stage:
                attrs.update({"name": ref, "tag": None, "tag_explicit": True, "digest": None})
            else:
                attrs.update(parse_image(ref))
            stages.append(name)
            final_from = fact(FactKind.IMAGE, subject, rel, lines, lineno, **attrs)
            facts.append(final_from)
            stage_user, exposed = None, []
        elif instr == "USER":
            stage_user = (arg, lineno)
        elif instr == "EXPOSE":
            exposed.extend(arg.split())
        elif instr == "ENV":
            for key, value in _env_pairs(arg):
                facts.append(fact(FactKind.ENV_VAR, subject, rel, lines, lineno, key=key, value=value,
                                  source="dockerfile"))
                if is_debug_setting(key, value):
                    facts.append(fact(FactKind.DEBUG_FLAG, subject, rel, lines, lineno, key=key,
                                      value=value, source="dockerfile"))
        elif instr == "HEALTHCHECK":
            facts.append(fact(FactKind.HEALTHCHECK, subject, rel, lines, lineno,
                              disabled=arg.upper().startswith("NONE"), source="dockerfile"))

    if final_from is None:
        if warnings is not None and lines:
            warnings.append(f"{rel}: no FROM instruction")
        return facts
    for f in facts:
        if f.kind == FactKind.IMAGE:
            f.attrs["final"] = f is final_from
    final_from.attrs["exposed"] = exposed
    if stage_user:
        user, ln = stage_user
        uname = re.split(r"\s", user.strip())[0] if user.strip() else ""
        facts.append(fact(FactKind.USER, subject, rel, lines, ln, user=uname, has_user=True,
                          root=uname in ROOT_USERS, source="dockerfile"))
    else:
        facts.append(fact(FactKind.USER, subject, rel, lines, final_from.evidence.line, user=None,
                          has_user=False, root=True, source="dockerfile"))
    return facts
