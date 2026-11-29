"""Detectors D-AUTH-01..02: missing authentication, weak signing keys (ANCS 8.5).

D-AUTH-01 is syntactic: it sees a missing auth decorator/middleware on a sensitive route.
It cannot see authorisation logic inside the handler (e.g. an ownership check), so an IDOR
on an authenticated route is a known, documented false negative.

Owner: Swizzy (TASKS.md §4 step 14, ARCHITECTURE.md §9.5).
"""
from __future__ import annotations

import re

from preaudit.detectors.base import Detector, facts_of, register
from preaudit.models import FactKind

SENSITIVE = re.compile(
    r"^/(?:api/)?(?:v\d+/)?(admin|orders?|users?|accounts?|payments?|billing|invoices?|customers?|internal|debug"
    r"|config|settings|dashboard|manage|management|staff|export|reports?|wallet|transfers?)(?:/|$|<|:|\{)", re.I)
PUBLIC = re.compile(r"(?i)^/(?:api/)?(?:v\d+/)?(login|logout|register|signup|health|healthz|ready|status|static|public|docs)")
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
SIGNING_KEY = re.compile(r"(?i)(secret_?key|jwt|signing|session_?secret|app_?secret|token_?secret|^secret$)")


@register
class SensitiveRouteNoAuth(Detector):
    id, controls, band = "D-AUTH-01", ["8.5"], (55, 75)
    remediation = ("Protect the route with the authentication decorator/middleware (`@login_required`, "
                   "`Depends(get_current_user)`, `requireAuth`) and check the caller's role.")

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.ROUTE):
            a = f.attrs
            path, method = str(a.get("path", "")), str(a.get("method", ""))
            if a.get("has_auth") or PUBLIC.match(path):
                continue
            if not (SENSITIVE.match(path) or (path.startswith("/api") and method in WRITE_METHODS)):
                continue
            yield self.make(ctx, f.subject, f"Sensitive route {method} {path} has no authentication",
                            [f.evidence], f"{method} {path}")


@register
class WeakSigningKey(Detector):
    id, controls, band = "D-AUTH-02", ["8.5"], (60, 75)
    remediation = ("Generate a random key of at least 32 bytes (`python -c \"import secrets; "
                   "print(secrets.token_urlsafe(48))\"`) and inject it from the environment.")

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.SECRET):
            a = f.attrs
            if a.get("example_file") or a.get("type") == "env_tracked" or not SIGNING_KEY.search(str(a.get("key", ""))):
                continue
            weak, short = bool(a.get("weak")), int(a.get("length") or 0) < 32
            if not (weak or short):
                continue
            why = "known default value" if weak else f"only {a.get('length')} characters"
            yield self.make(ctx, f.subject, f"Signing key '{a.get('key')}' is weak ({why})", [f.evidence],
                            f"{a.get('file')}|{a.get('key')}")
