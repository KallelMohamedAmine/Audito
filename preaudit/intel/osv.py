"""Dependency vulnerabilities from OSV.dev, cached 24 h (stage ⑤ support).

Privacy: OSV.dev only ever receives `{ecosystem, package name, version}` — never code.

1. Every PINNED dependency is sent in one `POST /v1/querybatch`.
2. The batch answer only lists IDs; details come from `GET /v1/vulns/<id>`
   (summary, aliases, CVSS -> score, fixed versions for this package).
3. Each package answer is cached in `~/.preaudit-cache/osv/<sha1>.json` for 24 h.
   `offline=True` reads the cache only (any age).
4. Timeout 10 s; any error -> what we have so far plus a warning (`last_warnings`). Never raises.

Returns `{"pypi/flask@2.0.1": [{"id", "summary", "aliases", "score", "severity", "fixed"}, ...]}`.
Owner: Swizzy (TASKS.md §4 step 13).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from pathlib import Path
from typing import Any

import httpx

from preaudit.config import CACHE_DIR
from preaudit.models import Fact

OSV_API = "https://api.osv.dev/v1"
TTL_S = 24 * 3600
TIMEOUT_S = 10.0
log = logging.getLogger(__name__)
last_warnings: list[str] = []


# ---------- CVSS v3.x base score (from the vector string OSV gives) ----------

_W = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}, "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62}, "CIA": {"H": 0.56, "L": 0.22, "N": 0.0},
}


def _roundup(x: float) -> float:
    i = round(x * 100000)
    return i / 100000.0 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10.0


def cvss3_score(vector: str) -> float | None:
    """Base score of a 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H' vector (None if not parsable)."""
    if not vector.startswith("CVSS:3"):
        return None
    m = dict(p.split(":", 1) for p in vector.split("/")[1:] if ":" in p)
    try:
        scope_changed = m["S"] == "C"
        pr = {"N": 0.85, "L": 0.68 if scope_changed else 0.62, "H": 0.5 if scope_changed else 0.27}[m["PR"]]
        iss = 1 - (1 - _W["CIA"][m["C"]]) * (1 - _W["CIA"][m["I"]]) * (1 - _W["CIA"][m["A"]])
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if scope_changed else 6.42 * iss
        expl = 8.22 * _W["AV"][m["AV"]] * _W["AC"][m["AC"]] * pr * _W["UI"][m["UI"]]
    except KeyError:
        return None
    if impact <= 0:
        return 0.0
    total = 1.08 * (impact + expl) if scope_changed else impact + expl
    return _roundup(min(total, 10.0))


_LABEL_SCORE = {"CRITICAL": 9.5, "HIGH": 8.0, "MODERATE": 5.5, "MEDIUM": 5.5, "LOW": 3.0}


def summarize(vuln: dict[str, Any], ecosystem: str, name: str) -> dict[str, Any]:
    """Keep only what detectors and the report need from an OSV record."""
    score = None
    for sev in vuln.get("severity", []) or []:
        if str(sev.get("type", "")).startswith("CVSS_V3"):
            score = cvss3_score(str(sev.get("score", "")))
            if score is not None:
                break
    label = str((vuln.get("database_specific") or {}).get("severity", "") or "").upper() or None
    if score is None and label in _LABEL_SCORE:
        score = _LABEL_SCORE[label]
    fixed: list[str] = []
    for aff in vuln.get("affected", []) or []:
        pkg = aff.get("package", {}) or {}
        if str(pkg.get("ecosystem", "")).lower() != ecosystem.lower():
            continue
        if re.sub(r"[-_.]+", "-", str(pkg.get("name", ""))).lower() != re.sub(r"[-_.]+", "-", name).lower():
            continue
        for rng in aff.get("ranges", []) or []:
            for ev in rng.get("events", []) or []:
                if "fixed" in ev and ev["fixed"] not in fixed:
                    fixed.append(ev["fixed"])
    return {"id": vuln.get("id"), "summary": (vuln.get("summary") or vuln.get("details", "") or "")[:300],
            "aliases": vuln.get("aliases", []) or [], "score": score, "severity": label, "fixed": fixed}


# ---------- cache ----------

def _cache_file(cache_dir: Path, key: str) -> Path:
    return cache_dir / f"{hashlib.sha1(key.encode()).hexdigest()}.json"


def _cache_get(cache_dir: Path, key: str, offline: bool) -> list[dict] | None:
    p = _cache_file(cache_dir, key)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if data.get("key") != key:
        return None
    if not offline and time.time() - float(data.get("fetched_at", 0)) > TTL_S:
        return None
    return data.get("vulns", [])


def _cache_put(cache_dir: Path, key: str, vulns: list[dict]) -> None:
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        _cache_file(cache_dir, key).write_text(
            json.dumps({"key": key, "fetched_at": time.time(), "vulns": vulns}, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        _warn(f"OSV cache not writable ({e.__class__.__name__})")


def _warn(msg: str) -> None:
    last_warnings.append(msg)
    log.warning(msg)


def vuln_key(ecosystem: str, name: str, version: str) -> str:
    return f"{ecosystem.lower()}/{name}@{version}"


# ---------- public API ----------

def lookup_vulns(deps: list[Fact], offline: bool = False, cache_dir: Path | None = None,
                 client: httpx.Client | None = None) -> dict[str, list[dict]]:
    last_warnings.clear()
    cache_dir = cache_dir or (CACHE_DIR / "osv")
    wanted: dict[str, tuple[str, str, str]] = {}
    for f in deps:
        a = f.attrs
        if a.get("pinned") and a.get("version") and a.get("name") and a.get("ecosystem"):
            wanted[vuln_key(a["ecosystem"], a["name"], a["version"])] = (a["ecosystem"], a["name"], a["version"])

    out: dict[str, list[dict]] = {}
    missing: list[str] = []
    for key in sorted(wanted):
        cached = _cache_get(cache_dir, key, offline)
        if cached is None:
            missing.append(key)
        elif cached:
            out[key] = cached
    if not missing:
        return out
    if offline:
        _warn(f"offline: {len(missing)} dependencies not in the OSV cache; D-DEP-01 skipped for them")
        return out

    own = client is None
    http = client or httpx.Client(timeout=TIMEOUT_S, headers={"User-Agent": "preaudit"})
    try:
        body = {"queries": [{"package": {"name": wanted[k][1], "ecosystem": wanted[k][0]}, "version": wanted[k][2]}
                            for k in missing]}
        resp = http.post(f"{OSV_API}/querybatch", json=body)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        details: dict[str, dict] = {}
        for key, res in zip(missing, results):
            eco, name, _ = wanted[key]
            vulns = []
            for v in (res or {}).get("vulns", []) or []:
                vid = v.get("id")
                if not vid:
                    continue
                if vid not in details:
                    r = http.get(f"{OSV_API}/vulns/{vid}")
                    r.raise_for_status()
                    details[vid] = r.json()
                vulns.append(summarize(details[vid], eco, name))
            _cache_put(cache_dir, key, vulns)
            if vulns:
                out[key] = vulns
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
        _warn(f"OSV.dev unavailable ({e.__class__.__name__}); dependency advisories incomplete")
    finally:
        if own:
            http.close()
    return out
