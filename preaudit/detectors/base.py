"""Detector base class, registry, shared helpers and the runner (stage ⑤).

A detector is a small deterministic rule: it reads facts + graph from `AuditContext` and yields
`CandidateFinding`s whose evidence it actually read (facts carry REDACTED evidence). Detectors
never call a model and never hide a candidate because it looks unreachable: that is the
council's job (`reachable_from_internet` tells it).

Owner: Swizzy (TASKS.md §4 step 14).
"""
from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Iterable

from preaudit.graph.paths import reachable
from preaudit.models import AuditContext, CandidateFinding, Evidence, Fact, FactKind

REGISTRY: list[type["Detector"]] = []
MAX_EVIDENCE = 6
log = logging.getLogger(__name__)
last_warnings: list[str] = []


def register(cls: type["Detector"]) -> type["Detector"]:
    REGISTRY.append(cls)
    return cls


class Detector:
    id: str = ""
    controls: list[str] = []
    band: tuple[int, int] = (0, 0)
    remediation: str = ""

    def run(self, ctx: AuditContext) -> Iterable[CandidateFinding]:
        return []

    # ----- helper to build a candidate consistently -----
    def make(self, ctx: AuditContext, node: str, title: str, evidence: list[Evidence], key: str,
             remediation: str | None = None, band: tuple[int, int] | None = None) -> CandidateFinding:
        return CandidateFinding(
            candidate_id="", detector_id=self.id, node_id=node, title=title,
            candidate_controls=list(self.controls), severity_band=band or self.band,
            evidence=dedupe_evidence(evidence), reachable_from_internet=is_reachable(ctx, node),
            attack_path_ids=path_ids(ctx, node), remediation_hint=remediation or self.remediation,
            fingerprint=fingerprint(self.id, node, key))


def fingerprint(detector_id: str, node_id: str, key: str) -> str:
    """Stable id across runs. Never include line numbers in `key`."""
    return hashlib.sha1(f"{detector_id}|{node_id}|{key}".encode()).hexdigest()[:16]


def norm(text: str) -> str:
    """Whitespace-normalised snippet, used in fingerprint keys (stable when lines shift)."""
    return re.sub(r"\s+", " ", text).strip()


# ---------- context helpers ----------

def facts_of(ctx: AuditContext, kind: FactKind, subject: str | None = None) -> list[Fact]:
    return [f for f in ctx.facts if f.kind == kind and (subject is None or f.subject == subject)]


def services(ctx: AuditContext) -> dict[str, Fact]:
    """Compose services by node id (`svc:x`); first definition wins."""
    out: dict[str, Fact] = {}
    for f in facts_of(ctx, FactKind.SERVICE):
        out.setdefault(f.subject, f)
    return out


def node_type(ctx: AuditContext, node: str) -> str | None:
    return ctx.graph.nodes[node].get("type") if node in ctx.graph else None


def is_proxy(ctx: AuditContext, node: str) -> bool:
    return bool(ctx.graph.nodes[node].get("proxy")) if node in ctx.graph else False


def is_datastore(ctx: AuditContext, node: str) -> bool:
    return node_type(ctx, node) == "datastore"


def is_app(ctx: AuditContext, node: str) -> bool:
    """An application service: not a datastore and not a reverse proxy."""
    return node_type(ctx, node) == "service" and not is_proxy(ctx, node)


_REACH_CACHE: dict[int, tuple[object, set[str]]] = {}


def is_reachable(ctx: AuditContext, node: str) -> bool:
    key = id(ctx.graph)
    cached = _REACH_CACHE.get(key)
    if cached is None or cached[0] is not ctx.graph:
        _REACH_CACHE.clear()
        cached = (ctx.graph, reachable(ctx.graph))
        _REACH_CACHE[key] = cached
    return node in cached[1]


def path_ids(ctx: AuditContext, node: str) -> list[str]:
    return [p.path_id for p in ctx.paths if node in p.nodes]


def owner(f: Fact) -> str:
    """Graph node a code/config fact belongs to: its service, else its file."""
    if f.subject.startswith("svc:"):
        return f.subject
    svcs = f.attrs.get("services") or []
    return svcs[0] if svcs else f"file:{f.evidence.file}"


def dedupe_evidence(evidence: list[Evidence]) -> list[Evidence]:
    seen: set[tuple[str, int]] = set()
    out: list[Evidence] = []
    for e in evidence:
        if (e.file, e.line) in seen:
            continue
        seen.add((e.file, e.line))
        out.append(e)
        if len(out) >= MAX_EVIDENCE:
            break
    return out


DEV_FILE = re.compile(r"(?i)(^|[._/-])(dev|develop|development|local|test|tests|testing|override|example|sample|ci)([._/-]|$)")


def is_dev_file(rel: str) -> bool:
    """Compose/env files meant for development, tests or examples (not the production config)."""
    name = rel.rsplit("/", 1)[-1]
    if name in {".env", "docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"}:
        return False
    return bool(DEV_FILE.search(name.replace("docker-compose", "").replace("compose", "")))


# ---------- runner ----------

def run_detectors(ctx: AuditContext) -> list[CandidateFinding]:
    """Run every registered detector; a crashing detector is skipped with a warning (never fatal).

    Candidates are de-duplicated by fingerprint, sorted by band (high first, stable), numbered C-0001…
    """
    last_warnings.clear()
    _REACH_CACHE.clear()
    found: list[CandidateFinding] = []
    seen: set[str] = set()
    for cls in REGISTRY:
        try:
            for c in cls().run(ctx):
                if c.fingerprint not in seen:
                    seen.add(c.fingerprint)
                    found.append(c)
        except Exception as e:  # noqa: BLE001 - one bad rule must not stop the audit
            msg = f"detector {cls.id or cls.__name__} failed: {e.__class__.__name__}: {e}"
            last_warnings.append(msg)
            log.warning(msg)
    found.sort(key=lambda c: c.severity_band[1], reverse=True)
    for i, c in enumerate(found, start=1):
        c.candidate_id = f"C-{i:04d}"
    return found
