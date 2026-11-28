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

from preaudit.council import roles
from preaudit.llm.client import LLMStats, LLMUnavailable, complete
from preaudit.models import (AuditContext, AuditorOutput, CandidateFinding, CouncilRecord, DefenderOutput,
                             DefenderQueries, JudgeOutput, RetrievedContext)

ALLOWED_TOOLS = {"find_paths", "neighbors", "search_config", "search_policy"}
MAX_QUERIES = 4
FAST_DEFENDER_ENV = "PREAUDIT_FAST_DEFENDER"  # =1: skip the LLM plan call, baseline queries only (3 calls)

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


def baseline_queries(cand: CandidateFinding) -> list[dict]:
    family = cand.detector_id.split("-")[1] if cand.detector_id.count("-") >= 2 else ""
    queries = [{"tool": "find_paths", "arg": cand.node_id}, {"tool": "neighbors", "arg": cand.node_id}]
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


def _run_tools(ctx: AuditContext, queries: list[dict]) -> list[dict]:
    if ctx.tools is None or not queries:
        return []
    try:
        results = ctx.tools.run(queries)
    except Exception as e:  # a tool bug must not kill the audit
        return [{"tool": "error", "arg": "", "result": [], "error": str(e)}]
    return [_summarise(r if isinstance(r, dict) else {"result": r}) for r in (results or [])]


def _summarise(r: dict) -> dict:
    """Add a plain-language 'summary' so small models read empty/positive results correctly."""
    tool, arg, res = r.get("tool", ""), r.get("arg", ""), r.get("result") or []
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
            if os.environ.get(FAST_DEFENDER_ENV, "") not in ("1", "true", "yes"):
                plan = complete("defender", roles.defender_plan(cand, rec.auditor, d_ctx), DefenderQueries, s, 200, stats)
                planned = _clean_queries(plan, has_policy=bool(d_ctx.policy_chunks))
            queries = _dedupe(baseline_queries(cand) + planned)
            rec.defender_queries = DefenderQueries.model_construct(queries=queries)
            rec.tool_results = _run_tools(ctx, queries)
            rec.defender = complete("defender", roles.defender_argue(cand, rec.auditor, rec.tool_results, d_ctx),
                                    DefenderOutput, s, 350, stats)
            rec.judge = complete("judge", roles.judge(cand, rec.auditor, rec.defender, j_ctx), JudgeOutput, s, 600, stats)
        rec.reviewed_by_council = True
    except LLMUnavailable as e:
        rec.error = str(e)
        rec.reviewed_by_council = False
    rec.llm_calls, rec.cache_hits, rec.latency_s = stats.calls, stats.cache_hits, round(stats.latency_s, 3)
    return rec
