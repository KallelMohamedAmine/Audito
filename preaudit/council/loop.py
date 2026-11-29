"""judge_candidate(): the council loop.

Owner: Kallel (TASKS.md §5.3 step 8, ARCHITECTURE.md §9.7).

mode="council" (5 steps, 4 model calls):
  Auditor -> Defender plan -> [code] GraphTools.run -> Defender argue -> Judge
mode="single"  (ablation): Judge alone, 1 call.
Never raises on model failure: the record gets `error` and reviewed_by_council=False,
and Louay's verifier turns it into a templated (unreviewed) finding.
"""
from __future__ import annotations

import os

from preaudit.config import env_flag
from preaudit.council import roles
from preaudit.llm.client import LLMStats, LLMUnavailable, complete
from preaudit.models import (AuditContext, AuditorOutput, CandidateFinding, CouncilRecord, DefenderOutput,
                             DefenderQueries, JudgeOutput, RetrievedContext)

ALLOWED_TOOLS = {"find_paths", "neighbors", "search_config", "search_policy"}
MAX_QUERIES = 4
FAST_DEFENDER_ENV = "FAST_DEFENDER"  # AUDITO_FAST_DEFENDER=1 (legacy PREAUDIT_): skip the LLM plan call (3 calls)

# Deterministic searches always run for the Defender (cheap, and small models forget them).
# Keyed by detector family (the part after "D-" and before the number).
MITIGATION_KEYWORDS: dict[str, list[str]] = {
    "NET": ["127.0.0.1", "internal: true"],
    "DEP": ["127.0.0.1", "internal: true"],
    "PRIV": ["user:", "USER "],
    "AUTH": ["login_required", "jwt_required"],
    "SEC": [".gitignore", "secrets:"],
    "CFG": ["DEBUG=False", "debug=False"],
    "CAP": ["limits:"],
    "RED": ["restart:", "healthcheck:"],
    "BAK": ["pg_dump", "backup"],
    "LOG": ["logging", "basicConfig"],
    "CRY": ["bcrypt", "argon2"],
    "CODE": ["%s", "?"],
    "ENV": ["prod", "production"],
}


# Controls where network isolation (no internet path, loopback bind, internal network) can
# reduce the risk. For every other control (logging, capacity, backups, config hygiene,
# secrets, crypto, secure coding...) isolation is NOT a compensating control.
# Measured 28/11 on benchmark/dev: without this rule the 4B Defender "mitigated" missing
# logging/limits/restart with `networks: [private_plane]` and the council lost 8/12 TPs.
NETWORK_RELEVANT_CONTROLS = {"8.20", "8.22", "8.8", "8.2", "8.5"}
NETWORK_FAMILIES = {"NET", "DEP", "PRIV", "AUTH"}


def network_isolation_relevant(cand: CandidateFinding) -> bool:
    return any(c in NETWORK_RELEVANT_CONTROLS for c in cand.candidate_controls)


def baseline_queries(cand: CandidateFinding) -> list[dict]:
    family = cand.detector_id.split("-")[1] if cand.detector_id.count("-") >= 2 else ""
    queries: list[dict] = []
    if family in NETWORK_FAMILIES and network_isolation_relevant(cand):
        queries += [{"tool": "find_paths", "arg": cand.node_id}, {"tool": "neighbors", "arg": cand.node_id}]
    queries += [{"tool": "search_config", "arg": k} for k in MITIGATION_KEYWORDS.get(family, [])]
    return queries


def _context(ctx: AuditContext, cand: CandidateFinding, role: str) -> RetrievedContext:
    if ctx.retriever is None:
        return RetrievedContext(role=role, controls=[], sources=[])
    return ctx.retriever.context_for(cand, role)


def _clean_queries(q: DefenderQueries, has_policy: bool = True) -> list[dict]:
    out = []
    for item in q.queries:
        tool, arg = str(item.get("tool", "")), str(item.get("arg", ""))[:200]
        if tool in ALLOWED_TOOLS and arg and (has_policy or tool != "search_policy"):
            out.append({"tool": tool, "arg": arg})
    return out[:MAX_QUERIES]


def _dedupe(queries: list[dict]) -> list[dict]:
    seen, out = set(), []
    for q in queries:
        key = (q["tool"], q["arg"])
        if key not in seen:
            seen.add(key)
            out.append(q)
    return out


def owner_index(ctx: AuditContext) -> dict[str, list[tuple[int, str]]]:
    """file -> sorted [(line, subject)] from the facts, to tell which service a line belongs to."""
    idx: dict[str, list[tuple[int, str]]] = {}
    for f in ctx.facts:
        if f.subject.startswith(("svc:", "net:")):
            idx.setdefault(f.evidence.file, []).append((f.evidence.line, f.subject))
    for v in idx.values():
        v.sort()
    return idx


def line_owner(idx: dict[str, list[tuple[int, str]]], file: str, line: int) -> str | None:
    """Subject of the fact on this exact line, else of the closest fact above it in the same file."""
    best = None
    for ln, subject in idx.get(file, []):
        if ln > line:
            break
        best = subject
    return best


def _run_tools(ctx: AuditContext, queries: list[dict], node_id: str = "") -> list[dict]:
    if ctx.tools is None or not queries:
        return []
    try:
        results = ctx.tools.run(queries)
    except Exception as e:  # a tool bug must not kill the audit
        return [{"tool": "error", "arg": "", "result": [], "error": str(e)}]
    idx = owner_index(ctx)
    return [_summarise(r if isinstance(r, dict) else {"result": r}, idx, node_id) for r in (results or [])]


def _summarise(r: dict, idx: dict | None = None, node_id: str = "") -> dict:
    """Add a plain-language 'summary' so small models read empty/positive results correctly.

    Search hits are tagged with the service/network they belong to, so the Defender cannot
    defend svc:redis with a line that belongs to svc:worker (seen in a real run, 28/11).
    """
    tool, arg, res = r.get("tool", ""), r.get("arg", ""), r.get("result") or []
    if tool in ("search_config",) and idx:
        own, other = 0, set()
        for ev in res:
            if isinstance(ev, dict) and ev.get("file"):
                owner = line_owner(idx, ev["file"], int(ev.get("line", 0) or 0))
                if owner:
                    ev["belongs_to"] = owner
                    if owner == node_id or owner.startswith("net:"):
                        own += owner == node_id
                    else:
                        other.add(owner)
        if res:
            note = f"{len(res)} matching line(s) for '{arg}'"
            if node_id:
                note += f"; {own} belong to {node_id}"
                if other:
                    note += f"; others belong to {', '.join(sorted(other))} and are NOT evidence for {node_id}"
            r["summary"] = note + "."
            return r
    if tool == "find_paths":
        r["summary"] = (f"{arg} is NOT reachable from the internet (no path)." if not res
                        else f"{arg} IS reachable from the internet ({len(res)} path(s)).")
    elif tool == "neighbors":
        internal = [n.get("node") for n in res if isinstance(n, dict) and n.get("internal")]
        r["summary"] = (f"{arg} is attached to internal-only network(s): {', '.join(map(str, internal))}." if internal
                        else f"{arg} has {len(res)} neighbour(s); none is an internal-only network.")
    elif tool in ("search_config", "search_policy"):
        r["summary"] = f"{len(res)} matching line(s) for '{arg}'." if res else f"No line contains '{arg}'."
    return r


def judge_candidate(cand: CandidateFinding, ctx: AuditContext, mode: str = "council") -> CouncilRecord:
    rec = CouncilRecord(candidate=cand)
    stats = LLMStats()
    s = ctx.settings
    paths = [p for p in ctx.paths if p.path_id in set(cand.attack_path_ids)]
    try:
        if mode == "single":
            j_ctx = _context(ctx, cand, "judge")
            rec.contexts = {"judge": j_ctx}
            rec.judge = complete("judge", roles.single(cand, j_ctx), JudgeOutput, s, 600, stats)
        else:
            a_ctx = _context(ctx, cand, "auditor")
            d_ctx = _context(ctx, cand, "defender")
            j_ctx = _context(ctx, cand, "judge")
            rec.contexts = {"auditor": a_ctx, "defender": d_ctx, "judge": j_ctx}
            rec.auditor = complete("auditor", roles.auditor(cand, a_ctx, paths), AuditorOutput, s, 350, stats)
            planned: list[dict] = []
            if not env_flag(FAST_DEFENDER_ENV):
                plan = complete("defender", roles.defender_plan(cand, rec.auditor, d_ctx), DefenderQueries, s, 200, stats)
                planned = _clean_queries(plan, has_policy=bool(d_ctx.policy_chunks))
            queries = _dedupe(baseline_queries(cand) + planned)
            rec.defender_queries = DefenderQueries.model_construct(queries=queries)
            rec.tool_results = _run_tools(ctx, queries, cand.node_id)
            rec.defender = complete("defender", roles.defender_argue(cand, rec.auditor, rec.tool_results, d_ctx),
                                    DefenderOutput, s, 350, stats)
            rec.judge = complete("judge", roles.judge(cand, rec.auditor, rec.defender, j_ctx), JudgeOutput, s, 600, stats)
        rec.reviewed_by_council = True
    except LLMUnavailable as e:
        rec.error = str(e)
        rec.reviewed_by_council = False
    rec.llm_calls, rec.cache_hits, rec.latency_s = stats.calls, stats.cache_hits, round(stats.latency_s, 3)
    return rec
