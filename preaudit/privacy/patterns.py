"""Secret patterns + Shannon entropy (stage ②, privacy).

`find_secrets(line, config_file)` returns every secret VALUE span on one line:
  * known formats: AWS access key id, GitHub token, Slack token, Stripe-style key, JWT;
  * DSN passwords: `scheme://user:PASSWORD@host` (only the password is redacted);
  * generic assignments to secret-like keys (`password`, `secret`, `token`, `api_key`, ...):
    quoted values everywhere, unquoted values only in config files (.env, YAML, conf...) so code
    like `password = request.form["password"]` is not mistaken for a secret;
  * high-entropy values (entropy >= 4.0, length >= 20) assigned to key-like names.
PEM private-key blocks are handled by the redactor (they span several lines).

No real secret is written in this file: patterns are built from character classes only.
Owner: Swizzy (TASKS.md §4 step 9).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

KNOWN: list[tuple[str, re.Pattern[str], int]] = [
    ("aws_access_key", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b"), 1),
    ("github_token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,255})\b"), 1),
    ("github_token", re.compile(r"\b(github_pat_[A-Za-z0-9_]{50,255})\b"), 1),
    ("slack_token", re.compile(r"\b(xox[abposr]-[A-Za-z0-9-]{10,})\b"), 1),
    ("stripe_key", re.compile(r"\b((?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,})\b"), 1),
    ("jwt", re.compile(r"\b(eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})"), 1),
    ("dsn_password", re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^:/\s@'\"]+:([^@\s'\"/]+)@"), 1),
]
PEM_BEGIN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
PEM_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY-----")

SECRET_KEY = (r"[A-Za-z0-9_.-]*(?:password|passwd|pwd|secret|token|api_?key|apikey|private_?key|access_?key"
              r"|auth_?key|credentials?)[A-Za-z0-9_]*")
# keys that NAME a secret without holding it (files, lengths, toggles, ...)
NOT_A_VALUE_KEY = re.compile(
    r"(?i)_(file|path|dir|name|len|length|ttl|expiry|expires|expire|enabled|required|header|field|type|url|uri"
    r"|host|port|user|username|algorithm|alg|min|max|policy|reset|hash|id)$")
_GENERIC_QUOTED = re.compile(r"(?i)(?<![A-Za-z0-9_])(" + SECRET_KEY + r")['\"]?\]?\s*(?::|=|=>)\s*(['\"])([^'\"\n]+)\2")
_GENERIC_BARE = re.compile(r"(?i)(?<![A-Za-z0-9_])(" + SECRET_KEY + r")\s*[:=]\s*([^'\"\s#,;]+)")
_ENTROPY = re.compile(r"(?i)(?<![A-Za-z0-9_])([A-Za-z0-9_]*(?:key|auth|credential|salt|signing|cookie|session)"
                      r"[A-Za-z0-9_]*)['\"]?\s*[:=]\s*['\"]?([A-Za-z0-9+/=_.-]{20,})")

WEAK_DEFAULTS = frozenset({
    "changeme", "change_me", "change-me", "secret", "secretkey", "secret_key", "dev", "development", "password",
    "admin", "test", "default", "123456", "12345678", "supersecret", "mysecret", "keyboard cat", "s3cr3t",
    "qwerty", "letmein", "root", "toor", "pass", "example", "your-secret-key", "your_secret_key", "insecure",
})


@dataclass(frozen=True)
class SecretHit:
    type: str
    key: str | None
    start: int      # span of the VALUE inside the line
    end: int
    value: str      # in memory only; never written anywhere

    @property
    def length(self) -> int:
        return len(self.value)


def shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    n = len(value)
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def is_weak(value: str) -> bool:
    v = value.strip().lower()
    return v in WEAK_DEFAULTS or "changeme" in v or len(set(v)) <= 2


def _is_placeholder(value: str) -> bool:
    v = value.strip()
    return (not v or v.startswith(("$", "<", "%(", "{{", "#{")) or v.lower() in {"true", "false", "null", "none", "~"}
            or v.startswith("REDACTED"))


def _overlaps(hits: list[SecretHit], start: int, end: int) -> bool:
    return any(start < h.end and h.start < end for h in hits)


def find_secrets(line: str, config_file: bool) -> list[SecretHit]:
    hits: list[SecretHit] = []
    for typ, rx, grp in KNOWN:
        for m in rx.finditer(line):
            if not _overlaps(hits, m.start(grp), m.end(grp)) and not _is_placeholder(m.group(grp)):
                hits.append(SecretHit(typ, None, m.start(grp), m.end(grp), m.group(grp)))
    generic = [(_GENERIC_QUOTED, 3)] + ([(_GENERIC_BARE, 2)] if config_file else [])
    for rx, grp in generic:
        for m in rx.finditer(line):
            key, value = m.group(1), m.group(grp)
            if NOT_A_VALUE_KEY.search(key) or _is_placeholder(value) or _overlaps(hits, m.start(grp), m.end(grp)):
                continue
            hits.append(SecretHit("password" if re.search(r"(?i)pass|pwd", key) else "secret", key,
                                  m.start(grp), m.end(grp), value))
    for m in _ENTROPY.finditer(line):
        key, value = m.group(1), m.group(2)
        if NOT_A_VALUE_KEY.search(key) or _overlaps(hits, m.start(2), m.end(2)):
            continue
        if len(value) >= 20 and shannon_entropy(value) >= 4.0:
            hits.append(SecretHit("high_entropy", key, m.start(2), m.end(2), value))
    return sorted(hits, key=lambda h: h.start)
