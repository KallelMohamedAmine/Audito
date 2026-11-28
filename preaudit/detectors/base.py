"""Detector base class, registry and fingerprint helper.

Owner: Swizzy (TASKS.md §4 step 14). The registry/run loop below is usable as-is.
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterable

from preaudit.models import AuditContext, CandidateFinding

REGISTRY: list[type["Detector"]] = []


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


def fingerprint(detector_id: str, node_id: str, key: str) -> str:
    """Stable id across runs. Never include line numbers in `key`."""
    return hashlib.sha1(f"{detector_id}|{node_id}|{key}".encode()).hexdigest()[:16]


def run_detectors(ctx: AuditContext) -> list[CandidateFinding]:
    found: list[CandidateFinding] = []
    for cls in REGISTRY:
        found.extend(cls().run(ctx))
    found.sort(key=lambda c: c.severity_band[1], reverse=True)
    for i, c in enumerate(found, start=1):
        c.candidate_id = f"C-{i:04d}"
    return found
