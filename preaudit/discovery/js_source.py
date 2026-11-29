"""JS/TS source (regex, line by line) -> ROUTE / DANGEROUS_CALL / SQL_CONCAT (stage ①, discovery).

* Express `app.get('/x', auth, handler)` -> ROUTE {method, path, has_auth}. `has_auth` is true if an
  auth middleware name appears in the arguments, or an earlier `app.use(auth)` /
  `router.use('/admin', requireAuth)` covers the path.
* `eval(` / `new Function(` -> DANGEROUS_CALL.
* ``query(`...${x}`)`` or `query("..." + x)` -> SQL_CONCAT.

Regex parsing is shallow: a route split over several lines only sees its first line
(documented limitation). Owner: Swizzy (TASKS.md §4 step 8).
"""
from __future__ import annotations

import re

from preaudit.discovery.common import fact
from preaudit.models import Fact, FactKind

AUTH = r"(?:auth\w*|authenticate|requireAuth|isAuthenticated|verifyToken|ensureAuth\w*|checkJwt|jwtAuth|requireLogin|protect)"
_ROUTE = re.compile(r"\b(?:app|router|api|server)\.(get|post|put|delete|patch|all)\(\s*['\"`]([^'\"`]+)['\"`](.*)", re.I)
_USE_AUTH = re.compile(r"\b(?:app|router|api|server)\.use\(\s*(?:['\"`]([^'\"`]+)['\"`]\s*,\s*)?[^)]*\b" + AUTH + r"\b", re.I)
_AUTH_ARG = re.compile(r"\b" + AUTH + r"\b", re.I)
_EVAL = re.compile(r"(?<![\w.])eval\s*\(|\bnew\s+Function\s*\(")
_SQL_TEMPLATE = re.compile(r"\.(?:query|execute|raw)\s*\(\s*`[^`]*\$\{")
_SQL_CONCAT = re.compile(r"\.(?:query|execute|raw)\s*\(\s*(['\"])[^'\"]*\1\s*\+")


def parse(rel: str, text: str, lines: list[str], subject: str | None = None,
          warnings: list[str] | None = None) -> list[Fact]:
    subject = subject or f"file:{rel}"
    facts: list[Fact] = []
    auth_prefixes: list[str] = []     # path prefixes protected by app.use(...auth...); "" = everything
    for lineno, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith(("//", "*", "/*")):
            continue
        if m := _USE_AUTH.search(line):
            auth_prefixes.append(m.group(1) or "")
        if m := _ROUTE.search(line):
            method, path, rest = m.group(1).upper(), m.group(2), m.group(3)
            has_auth = bool(_AUTH_ARG.search(rest)) or any(path.startswith(p) for p in auth_prefixes)
            facts.append(fact(FactKind.ROUTE, f"route:{method} {path}", rel, lines, lineno, method=method,
                              path=path, has_auth=has_auth, framework="express"))
        if _EVAL.search(line):
            facts.append(fact(FactKind.DANGEROUS_CALL, subject, rel, lines, lineno,
                              call="new Function" if "Function" in line else "eval"))
        if _SQL_TEMPLATE.search(line):
            facts.append(fact(FactKind.SQL_CONCAT, subject, rel, lines, lineno, form="template", call="query"))
        elif _SQL_CONCAT.search(line):
            facts.append(fact(FactKind.SQL_CONCAT, subject, rel, lines, lineno, form="concat", call="query"))
    return facts
