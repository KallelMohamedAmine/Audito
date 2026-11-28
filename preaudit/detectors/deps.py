"""Detectors D-DEP-01..02: vulnerable and unpinned dependencies (ANCS 8.8).

D-DEP-01 fires for every pinned dependency with an OSV advisory, **including on unreachable
services** (`reachable_from_internet=False`): deciding that the risk is mitigated is the
council's job, not the detector's. Without OSV data (offline, no cache) it simply yields nothing.

Owner: Swizzy (TASKS.md §4 step 14, ARCHITECTURE.md §9.5).
"""
from __future__ import annotations

from preaudit.detectors.base import Detector, facts_of, register
from preaudit.graph.builder import dep_node_id
from preaudit.intel.osv import vuln_key
from preaudit.models import FactKind


def band_from_score(score: float | None) -> tuple[int, int]:
    """CVSS 0–10 -> S band within 40–90 (no score: 50–70, centred on 60)."""
    if score is None:
        return (50, 70)
    s10 = round(score * 10)
    return (max(40, min(80, s10 - 10)), max(50, min(90, s10)))


@register
class VulnerableDependency(Detector):
    id, controls = "D-DEP-01", ["8.8"]
    band = (40, 90)
    remediation = "Upgrade to the fixed version listed by OSV.dev, then re-run preaudit."

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.DEPENDENCY):
            a = f.attrs
            if not (a.get("pinned") and a.get("version")):
                continue
            vulns = ctx.vulns.get(vuln_key(a["ecosystem"], a["name"], a["version"])) or []
            if not vulns:
                continue
            scores = [v.get("score") for v in vulns if v.get("score") is not None]
            band = band_from_score(max(scores) if scores else None)
            ids = [v.get("id") for v in vulns][:3]
            fixed = sorted({fx for v in vulns for fx in v.get("fixed", [])})
            fix_txt = (f"Upgrade {a['name']} from {a['version']} to a fixed version ({', '.join(fixed[:3])} or later, "
                       "per OSV.dev), then re-run preaudit.") if fixed else self.remediation
            title = f"{a['name']} {a['version']} has {len(vulns)} known advisor{'y' if len(vulns) == 1 else 'ies'} ({', '.join(ids)})"
            for node in (a.get("services") or [dep_node_id(f)]):
                yield self.make(ctx, node, title, [f.evidence], f"{a['ecosystem']}/{a['name']}@{a['version']}",
                                remediation=fix_txt, band=band)


@register
class UnpinnedDependencies(Detector):
    id, controls, band = "D-DEP-02", ["8.8"], (25, 35)
    remediation = "Pin exact versions (`name==x.y.z`) and commit a lock file (poetry.lock / package-lock.json)."

    def run(self, ctx):
        groups: dict[tuple[str, str], list] = {}
        for f in facts_of(ctx, FactKind.DEPENDENCY):
            a = f.attrs
            if a.get("pinned") or a.get("dev") or a.get("locked"):
                continue
            node = (a.get("services") or [dep_node_id(f)])[0]
            groups.setdefault((node, str(a.get("manifest", f.evidence.file))), []).append(f)
        for (node, manifest), deps in sorted(groups.items()):
            names = [str(d.attrs.get("name")) for d in deps]
            yield self.make(ctx, node, f"{len(deps)} unpinned dependenc{'y' if len(deps) == 1 else 'ies'} in {manifest} "
                            f"({', '.join(names[:4])}{'…' if len(names) > 4 else ''})",
                            [d.evidence for d in deps], manifest)
