"""Detectors D-CRY-01, D-CODE-01..02: weak password hashing, SQL built from input, dangerous calls
(ANCS 8.24, 8.28). Facts come from the AST/regex parsers with exact lines.

Owner: Swizzy (TASKS.md §4 step 14, ARCHITECTURE.md §9.5).
"""
from __future__ import annotations

from preaudit.detectors.base import Detector, facts_of, norm, owner, register
from preaudit.models import FactKind


@register
class WeakPasswordHash(Detector):
    id, controls, band = "D-CRY-01", ["8.24"], (65, 80)
    remediation = "Hash passwords with bcrypt or argon2 (`bcrypt.hashpw(pw, bcrypt.gensalt())`), never MD5/SHA-1."

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.WEAK_HASH):
            where = f.attrs.get("function") or f.evidence.file
            yield self.make(ctx, owner(f), f"Password hashed with {str(f.attrs.get('algo')).upper()} in {where}",
                            [f.evidence], f"{f.evidence.file}|{norm(f.evidence.snippet)}")


@register
class SqlBuiltFromInput(Detector):
    id, controls, band = "D-CODE-01", ["8.28"], (70, 85)
    remediation = "Use parameterised queries (`cur.execute(\"… WHERE id = %s\", (order_id,))`) instead of string building."

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.SQL_CONCAT):
            where = f.attrs.get("function") or f.evidence.file
            yield self.make(ctx, owner(f), f"SQL query built with {f.attrs.get('form')} in {where} (injection risk)",
                            [f.evidence], f"{f.evidence.file}|{norm(f.evidence.snippet)}")


@register
class DangerousCall(Detector):
    id, controls, band = "D-CODE-02", ["8.28"], (65, 85)
    remediation = "Remove the call or use a safe alternative (`ast.literal_eval`, `json.loads`, `yaml.safe_load`, no `shell=True`)."

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.DANGEROUS_CALL):
            where = f.attrs.get("function") or f.evidence.file
            yield self.make(ctx, owner(f), f"Dangerous call {f.attrs.get('call')} in {where}",
                            [f.evidence], f"{f.evidence.file}|{norm(f.evidence.snippet)}")
