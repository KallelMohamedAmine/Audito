"""Run stages ①-⑩ in order. Walking skeleton: calls every stage (stubs until replaced).

Owner: Louay. Extend with timings, Rich progress, gating (TASKS.md §6.3 step 3).
"""
import time

import networkx as nx

from preaudit.config import KB_DIR, PRODUCT_NAME, Settings
from preaudit.council.loop import judge_candidate
from preaudit.detectors import run_detectors
from preaudit.discovery import discover
from preaudit.graph import GraphTools, attack_paths, build_graph
from preaudit.intel.osv import lookup_vulns
from preaudit.models import AuditContext, FactKind, RunManifest, RunResult
from preaudit.privacy import redact
from preaudit.rag.kb import KB
from preaudit.rag.retriever import Retriever
from preaudit.render import write_outputs
from preaudit.scoring import score
from preaudit.store import new_run
from preaudit.verify import finding_from_candidate, verify


def run_audit(s: Settings) -> RunResult:
    timings: dict[str, float] = {}
    t0 = time.perf_counter()

    def lap(name: str) -> None:
        nonlocal t0
        now = time.perf_counter()
        timings[name] = round(now - t0, 3)
        t0 = now

    d = discover(s.target, s); lap("discovery")
    r = redact(d); lap("privacy")
    g = build_graph(r.facts); paths = attack_paths(g); lap("graph")
    ctx = AuditContext(settings=s, root=str(s.target), files=r.files, facts=r.facts, graph=g, paths=paths)
    ctx.vulns = lookup_vulns([f for f in r.facts if f.kind == FactKind.DEPENDENCY], s.offline)
    ctx.tools = GraphTools(g, r.files, r.facts)
    cands = run_detectors(ctx); lap("detectors")

    findings, transcripts, reviewed = [], {}, set()
    if not s.no_llm and s.mode in ("single", "council"):
        kb = KB.load(KB_DIR)
        ctx.retriever = Retriever(kb)
        gated = [c for c in cands if c.severity_band[1] >= s.council_min_severity][: s.max_council_findings]
        for c in gated:
            rec = judge_candidate(c, ctx, mode=s.mode)
            transcripts[c.candidate_id] = rec.model_dump()
            findings.append(verify(rec, ctx))
            reviewed.add(c.candidate_id)
        lap("council")
    for c in cands:
        if c.candidate_id not in reviewed:
            findings.append(finding_from_candidate(c, ctx, apply_reach_cap=(s.mode != "detectors")))
    board = score(findings); lap("scoring")

    run_id, out_dir = new_run(s)
    manifest = RunManifest(run_id=run_id, product=PRODUCT_NAME, target_root=str(s.target),
                           attested_by_user=s.i_own_this, profile=s.profile, mode=s.mode,
                           offline=s.offline, timings_s=timings)
    result = RunResult(manifest=manifest, findings=findings, scoreboard=board,
                       graph=nx.node_link_data(g, edges="links"), attack_paths=paths, transcripts=transcripts)
    write_outputs(result, out_dir)
    return result
