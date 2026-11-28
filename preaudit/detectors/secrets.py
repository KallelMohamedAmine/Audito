"""Detectors D-SEC-01..02: secrets stored in the repository (ANCS 8.12).

SECRET facts carry location + metadata only; the value was removed by the redactor.
A secret inside a `.env` file counts only if that file is committed (or git status is
unknown); a local, git-ignored `.env` is the recommended practice and is not flagged.
`.env.example`-style files are placeholders and are never flagged.

Owner: Swizzy (TASKS.md §4 step 14, ARCHITECTURE.md §9.5).
"""
from __future__ import annotations

from preaudit.detectors.base import Detector, facts_of, register
from preaudit.models import FactKind


@register
class HardcodedSecret(Detector):
    id, controls, band = "D-SEC-01", ["8.12"], (70, 90)
    remediation = ("Move the value to a secret store or to variables injected at deploy time "
                   "(`${VAR}` / Docker secrets), then rotate it: it is already in the repository history.")

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.SECRET):
            a = f.attrs
            if a.get("type") == "env_tracked" or a.get("example_file"):
                continue
            if a.get("file_kind") == "env" and a.get("git_status") == "untracked":
                continue
            where = a.get("file", f.evidence.file)
            yield self.make(ctx, f.subject, f"Secret '{a.get('key')}' ({a.get('type')}) stored in {where}",
                            [f.evidence], f"{where}|{a.get('key')}")


@register
class EnvFileCommitted(Detector):
    id, controls, band = "D-SEC-02", ["8.12"], (60, 80)
    remediation = ("`git rm --cached .env`, add `.env` to `.gitignore`, commit a `.env.example` with placeholders, "
                   "and rotate every secret the file contained.")

    def run(self, ctx):
        secrets = facts_of(ctx, FactKind.SECRET)
        for f in secrets:
            if f.attrs.get("type") != "env_tracked":
                continue
            rel = f.attrs.get("file", f.evidence.file)
            inside = [s.evidence for s in secrets if s.attrs.get("file") == rel and s.attrs.get("type") != "env_tracked"]
            yield self.make(ctx, f.subject, f"Environment file {rel} is committed to git "
                            f"({f.attrs.get('secrets_in_file', 0)} secret value(s) inside)", [f.evidence, *inside], rel)
