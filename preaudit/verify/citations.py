"""Citation checks: does a cited file:line + snippet really exist in the redacted repo view?

Owner: Louay (TASKS.md §6.3 step 5, ARCHITECTURE §9.8 step 1). Pure functions, no model.
"""
from __future__ import annotations

import re

from preaudit.models import Evidence, Fact, FactKind

_STRIP = re.compile(r"[\s\"'`]+")
_WORD = re.compile(r"\w+", re.UNICODE)


def normalize(text: str) -> str:
    """Remove whitespace and quote characters so formatting differences don't fail a real citation."""
    return _STRIP.sub("", text or "")


def check(ev: Evidence, files: dict[str, list[str]]) -> bool:
    """True if ev.file is a scanned file, 1 ≤ ev.line ≤ len, and the snippet appears on that line."""
    lines = files.get(ev.file)
    if not lines or not 1 <= ev.line <= len(lines):
        return False
    snippet = normalize(ev.snippet)
    return bool(snippet) and snippet in normalize(lines[ev.line - 1])


def check_policy(ev: Evidence, facts: list[Fact]) -> bool:
    """True if ev cites a policy chunk (FR-16): same file and line, snippet inside the chunk text."""
    snippet = normalize(ev.snippet)
    if not snippet:
        return False
    for f in facts:
        if f.kind == FactKind.POLICY_CHUNK and f.evidence.file == ev.file and f.evidence.line == ev.line:
            if snippet in normalize(f.evidence.snippet) or snippet in normalize(str(f.attrs.get("text", ""))):
                return True
    return False


def policy_files(facts: list[Fact]) -> set[str]:
    return {f.evidence.file for f in facts if f.kind == FactKind.POLICY_CHUNK}


def text_in(quote: str, candidates: list[str]) -> bool:
    """True if a quoted control text matches one of the KB texts (either contains the other)."""
    q = normalize(quote).lower().rstrip(".…")
    if not q:
        return False
    for c in candidates:
        n = normalize(c).lower().rstrip(".…")
        if n and (q in n or n in q):
            return True
    return False


def closest(quote: str, candidates: list[str]) -> str:
    """The KB text sharing the most words with the quote (Jaccard); first candidate if no overlap."""
    if not candidates:
        return ""
    qw = set(_WORD.findall((quote or "").lower()))

    def jaccard(c: str) -> float:
        cw = set(_WORD.findall(c.lower()))
        return len(qw & cw) / len(qw | cw) if qw | cw else 0.0

    best = max(candidates, key=jaccard)
    return best if jaccard(best) > 0 else candidates[0]
