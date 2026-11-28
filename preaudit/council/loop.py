"""judge_candidate(): the council loop.

Owner: Kallel (TASKS.md §5.3 step 8, ARCHITECTURE.md §9.7).

mode="council" (5 steps, 4 model calls):
  Auditor -> Defender plan -> [code] GraphTools.run -> Defender argue -> Judge
mode="single"  (ablation): Judge alone, 1 call.
Never raises on model failure: the record gets `error` and reviewed_by_council=False,
and Louay's verifier turns it into a templated (unreviewed) finding.
"""
from __future__ import annotations

from preaudit.council import roles
from preaudit.llm.client import LLMStats, LLMUnavailable, complete
from preaudit.models import (AuditContext, AuditorOutput, CandidateFinding, CouncilRecord, DefenderOutput,
                             DefenderQueries, JudgeOutput, RetrievedContext)

ALLOWED_TOOLS = {"find_paths", "neighbors", "search_config", "search_policy"}
MAX_QUERIES = 4


def _context(ctx: AuditContext, cand: CandidateFinding, role: str) -> RetrievedContext:
    if ctx.retriever is None:
        return RetrievedContext(role=role, controls=[], sources=[])
    return ctx.retriever.context_for(cand, role)


def _clean_queries(q: DefenderQueries) -> list[dict]:
    out = []
    for item in q.queries:
        tool, arg = str(item.get("tool", "")), str(item.get("arg", ""))[:200]
        if tool in ALLOWED_TOOLS and arg:
            out.append({"tool": tool, "arg": arg})
    return out[:MAX_QUERIES]


def _run_tools(ctx: AuditContext, queries: list[dict]) -> list[dict]:
    if ctx.tools is None or not queries:
        return []
    try:
        results = ctx.tools.run(queries)
    except Exception as e:  # a tool bug must not kill the audit
        return [{"tool": "error", "arg": "", "result": [], "error": str(e)}]
    return [r if isinstance(r, dict) else {"result": r} for r in (results or [])]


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
            plan = complete("defender", roles.defender_plan(cand, rec.auditor, d_ctx), DefenderQueries, s, 200, stats)
            rec.defender_queries = DefenderQueries(queries=_clean_queries(plan))
            rec.tool_results = _run_tools(ctx, rec.defender_queries.queries)
            rec.defender = complete("defender", roles.defender_argue(cand, rec.auditor, rec.tool_results, d_ctx),
                                    DefenderOutput, s, 350, stats)
            rec.judge = complete("judge", roles.judge(cand, rec.auditor, rec.defender, j_ctx), JudgeOutput, s, 600, stats)
        rec.reviewed_by_council = True
    except LLMUnavailable as e:
        rec.error = str(e)
        rec.reviewed_by_council = False
    rec.llm_calls, rec.cache_hits, rec.latency_s = stats.calls, stats.cache_hits, round(stats.latency_s, 3)
    return rec
