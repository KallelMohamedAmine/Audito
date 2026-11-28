"""Redacted file views + SECRET facts (stage ②, privacy).

`redact(d)` is the privacy boundary: after it, **no secret value exists anywhere** in what
later stages, the AI and the outputs can read.
  1. every line of every file in `d.raw_lines`: each secret value -> `<REDACTED:type>`;
  2. every fact: `evidence.snippet` rebuilt from the REDACTED line, and any secret value left in
     `attrs` (e.g. ENV_VAR `value`) replaced too;
  3. one SECRET fact per hit: {type, key, length, weak, entropy} — location and metadata, never the value;
  4. `.env` files tracked by git -> SECRET {type: "env_tracked"} (feeds D-SEC-02);
  5. `raw_lines` is NOT copied into the result, so the raw text can be dropped.

Owner: Swizzy (TASKS.md §4 step 9).
"""
from __future__ import annotations

import subprocess
from typing import Any

from preaudit.discovery.envfile import is_example_env
from preaudit.discovery.walker import classify
from preaudit.models import DiscoveryResult, Evidence, Fact, FactKind, RedactionResult
from preaudit.privacy.patterns import PEM_BEGIN, PEM_END, SecretHit, find_secrets, is_weak, shannon_entropy

CODE_KINDS = {"py", "js"}


def _scrub(value: Any, secrets: list[str]) -> Any:
    if isinstance(value, str):
        for s in secrets:
            if s in value:
                value = value.replace(s, "<REDACTED>")
        return value
    if isinstance(value, list):
        return [_scrub(v, secrets) for v in value]
    if isinstance(value, dict):
        return {k: _scrub(v, secrets) for k, v in value.items()}
    return value


def _apply(line: str, hits: list[SecretHit]) -> str:
    for h in sorted(hits, key=lambda h: h.start, reverse=True):
        line = line[:h.start] + f"<REDACTED:{h.type}>" + line[h.end:]
    return line


def tracked_env_files(root: str, candidates: list[str]) -> set[str] | None:
    """Which of `candidates` are tracked by git; None if unknown (no git, or not a repository).

    fsmonitor is disabled so a hostile repository config cannot make git run a command.
    """
    if not candidates:
        return set()
    try:
        out = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", root, "ls-files", "--", *candidates],
            capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    listed = {ln.strip() for ln in out.stdout.splitlines() if ln.strip()}
    return {c for c in candidates if c in listed}


def redact(d: DiscoveryResult) -> RedactionResult:
    files: dict[str, list[str]] = {}
    secret_facts: list[Fact] = []
    values: set[str] = set()

    # who owns which line/file (to attach SECRET facts to services)
    line_owner: dict[tuple[str, int], str] = {}
    file_owners: dict[str, list[str]] = {}
    for f in d.facts:
        if f.subject.startswith("svc:"):
            line_owner.setdefault((f.evidence.file, f.evidence.line), f.subject)
        for s in f.attrs.get("services", []) or []:
            file_owners.setdefault(f.evidence.file, [])
            if s not in file_owners[f.evidence.file]:
                file_owners[f.evidence.file].append(s)

    for rel, lines in d.raw_lines.items():
        kind = classify(rel)
        config_file = kind not in CODE_KINDS
        out: list[str] = []
        in_pem = False
        for lineno, line in enumerate(lines, start=1):
            if in_pem:
                if PEM_END.search(line):
                    in_pem = False
                    out.append(line)
                else:
                    if line.strip():
                        values.add(line.strip())
                    out.append("<REDACTED:private_key>")
                continue
            hits = find_secrets(line, config_file)
            if PEM_BEGIN.search(line):
                in_pem = True
                hits = hits + [SecretHit("private_key", None, len(line), len(line), "")]
            red = _apply(line, [h for h in hits if h.end > h.start])
            out.append(red)
            for h in hits:
                if h.value:
                    values.add(h.value)
                owner = line_owner.get((rel, lineno))
                services = [owner] if owner else list(file_owners.get(rel, []))
                key = h.key or h.type
                secret_facts.append(Fact(
                    kind=FactKind.SECRET, subject=f"secret:{key}",
                    attrs={"type": h.type, "key": key, "length": h.length, "weak": is_weak(h.value) if h.value else False,
                           "entropy": round(shannon_entropy(h.value), 2), "file": rel, "file_kind": kind,
                           "example_file": kind == "env" and is_example_env(rel), "services": services},
                    evidence=Evidence(file=rel, line=lineno, snippet=red.strip())))
        files[rel] = out

    # longest first so a value containing another is replaced whole
    secrets = sorted((v for v in values if len(v) >= 3), key=len, reverse=True)

    facts: list[Fact] = []
    for f in d.facts:
        red_lines = files.get(f.evidence.file)
        snippet = (red_lines[f.evidence.line - 1].strip()
                   if red_lines and 1 <= f.evidence.line <= len(red_lines) else _scrub(f.evidence.snippet, secrets))
        facts.append(Fact(kind=f.kind, subject=_scrub(f.subject, secrets), attrs=_scrub(dict(f.attrs), secrets),
                          evidence=Evidence(file=f.evidence.file, line=f.evidence.line, snippet=snippet)))

    # committed .env files (D-SEC-02)
    env_files = [rel for rel in d.raw_lines if classify(rel) == "env" and not is_example_env(rel)
                 and any(ln.strip() for ln in d.raw_lines[rel])]
    tracked = tracked_env_files(d.root, env_files)
    for s in secret_facts:
        if s.attrs.get("file_kind") == "env":
            rel = s.attrs["file"]
            s.attrs["git_status"] = "unknown" if tracked is None else ("tracked" if rel in tracked else "untracked")
    for rel in sorted(tracked or ()):
        first = next(i for i, ln in enumerate(files[rel], start=1) if ln.strip())
        secret_facts.append(Fact(
            kind=FactKind.SECRET, subject=f"file:{rel}",
            attrs={"type": "env_tracked", "key": rel, "file": rel, "file_kind": "env", "example_file": False,
                   "services": list(file_owners.get(rel, [])),
                   "secrets_in_file": sum(1 for s in secret_facts if s.attrs.get("file") == rel)},
            evidence=Evidence(file=rel, line=first, snippet=files[rel][first - 1].strip())))

    n_values = sum(1 for s in secret_facts if s.attrs["type"] != "env_tracked")
    return RedactionResult(files=files, facts=facts + secret_facts, secrets_found=n_values)
