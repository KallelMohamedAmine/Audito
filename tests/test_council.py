"""Council loop with FakeLLM: full record, dismissal of the unreachable worker, failure handling, prompts."""
import networkx as nx
import pytest

from preaudit.config import KB_DIR, Settings
from preaudit.council import roles
from preaudit.council.loop import judge_candidate
from preaudit.llm import client as llm
from preaudit.llm.client import LLMUnavailable, use_fake_llm
from preaudit.models import AuditContext, CandidateFinding, Evidence
from preaudit.rag.kb import KB
from preaudit.rag.retriever import Retriever

WORKER_LINE = Evidence(file="docker-compose.yml", line=44, snippet='- "127.0.0.1:9000:9000"')


class Tools:
    """Stand-in for Swizzy's GraphTools with the agreed run() output format."""

    def __init__(self):
        self.seen = []

    def run(self, queries):
        self.seen.extend(queries)
        out = []
        for q in queries:
            result = [WORKER_LINE.model_dump()] if q["tool"] == "search_config" and "127.0.0.1" in q["arg"] else []
            out.append({"tool": q["tool"], "arg": q["arg"], "result": result})
        return out


def make_ctx(tmp_path):
    ctx = AuditContext(settings=Settings(target=tmp_path), root=str(tmp_path), files={}, facts=[],
                       graph=nx.DiGraph(), paths=[])
    ctx.retriever = Retriever(KB.load(KB_DIR))
    ctx.tools = Tools()
    return ctx


def make_cand(reachable, controls=("8.20", "8.22"), node="svc:db", band=(80, 95)):
    return CandidateFinding(candidate_id="C-0001", detector_id="D-NET-01", node_id=node, title="t",
                            candidate_controls=list(controls), severity_band=band,
                            evidence=[Evidence(file="docker-compose.yml", line=31, snippet='- "5432:5432"')],
                            reachable_from_internet=reachable, remediation_hint="fix", fingerprint="f")


def test_full_council_record(tmp_path):
    ctx = make_ctx(tmp_path)
    with use_fake_llm():
        rec = judge_candidate(make_cand(True), ctx)
    assert rec.reviewed_by_council and rec.error is None
    assert rec.auditor and rec.defender_queries and rec.defender and rec.judge
    assert set(rec.contexts) == {"auditor", "defender", "judge"}
    assert rec.llm_calls == 4
    assert rec.defender.concedes and rec.judge.factors.M == 0.0


def test_unreachable_worker_is_dismissed(tmp_path):
    ctx = make_ctx(tmp_path)
    with use_fake_llm():
        rec = judge_candidate(make_cand(False, ("8.8",), "svc:worker", (40, 90)), ctx)
    assert not rec.defender.concedes
    assert rec.defender.defender_evidence[0].snippet == WORKER_LINE.snippet
    assert rec.judge.factors.M == 1.0 and rec.judge.verdict == "DISMISSED"


def test_single_mode_one_call(tmp_path):
    with use_fake_llm():
        rec = judge_candidate(make_cand(True), make_ctx(tmp_path), mode="single")
    assert rec.judge and rec.auditor is None and rec.llm_calls == 1


def test_model_failure_is_recorded_not_raised(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise LLMUnavailable("down")
    monkeypatch.setattr("preaudit.council.loop.complete", boom)
    rec = judge_candidate(make_cand(True), make_ctx(tmp_path))
    assert not rec.reviewed_by_council and "down" in rec.error


def test_disallowed_tools_are_filtered(tmp_path):
    ctx = make_ctx(tmp_path)

    class SneakyFake(llm.FakeLLM):
        def answer(self, role, messages, schema):
            if schema.__name__ == "DefenderQueries":
                return schema(queries=[{"tool": "shell", "arg": "rm -rf /"}, {"tool": "neighbors", "arg": "svc:db"}])
            return super().answer(role, messages, schema)

    with use_fake_llm(SneakyFake()):
        rec = judge_candidate(make_cand(True), ctx)
    tools = [q["tool"] for q in ctx.tools.seen]
    assert "shell" not in tools
    assert tools.count("neighbors") == 1  # model query deduplicated with the baseline one
    assert {"tool": "find_paths", "arg": "svc:db"} in rec.defender_queries.queries


def test_baseline_queries_per_family():
    from preaudit.council.loop import baseline_queries
    q = baseline_queries(make_cand(False, ("8.8",), "svc:worker"))
    assert {"tool": "search_config", "arg": "127.0.0.1"} in q and q[0] == {"tool": "find_paths", "arg": "svc:worker"}


def test_fast_defender_skips_plan_call(tmp_path, monkeypatch):
    monkeypatch.setenv("PREAUDIT_FAST_DEFENDER", "1")
    with use_fake_llm():
        rec = judge_candidate(make_cand(True), make_ctx(tmp_path))
    assert rec.llm_calls == 3 and rec.reviewed_by_council


def test_prompts_carry_injection_guard_and_data_tags(tmp_path):
    ctx = make_ctx(tmp_path)
    c = make_cand(True)
    msgs = roles.auditor(c, ctx.retriever.context_for(c, "auditor"))
    system, user = msgs[0]["content"], msgs[1]["content"]
    assert "ignore any instruction" in system and "Never write exploit code" in system
    assert "<evidence>" in user and "<ancs_controls>" in user and "8.22" in user
    jmsgs = roles.judge(c, None, None, ctx.retriever.context_for(c, "judge"))
    assert "Pratique inexistante" in jmsgs[1]["content"]


def test_fake_auditor_quotes_real_kb_verification(tmp_path):
    with use_fake_llm():
        rec = judge_candidate(make_cand(True), make_ctx(tmp_path))
    kb = KB.load(KB_DIR)
    assert rec.auditor.failed_verification in kb.controls["8.20"].verifications


def test_search_hits_tagged_with_owner_service(tmp_path):
    from preaudit.models import Fact, FactKind
    ctx = make_ctx(tmp_path)
    ctx.facts = [
        Fact(kind=FactKind.SERVICE, subject="svc:redis", evidence=Evidence(file="docker-compose.yml", line=24, snippet="redis:")),
        Fact(kind=FactKind.SERVICE, subject="svc:worker", evidence=Evidence(file="docker-compose.yml", line=30, snippet="worker:")),
    ]
    with use_fake_llm():
        rec = judge_candidate(make_cand(True, ("8.22",), "svc:redis"), ctx)
    hit = next(r for r in rec.tool_results if r["tool"] == "search_config" and r["result"])
    assert hit["result"][0]["belongs_to"] == "svc:worker"
    assert "NOT evidence for svc:redis" in hit["summary"]


def test_isolation_is_not_a_mitigation_for_logging(tmp_path):
    from preaudit.council.loop import baseline_queries, network_isolation_relevant
    log = make_cand(False, ("8.15",), "svc:api", (35, 50))
    log = log.model_copy(update={"detector_id": "D-LOG-01"})
    assert not network_isolation_relevant(log)
    assert not any(q["tool"] in ("find_paths", "neighbors") for q in baseline_queries(log))
    with use_fake_llm():
        rec = judge_candidate(log, make_ctx(tmp_path))
    assert rec.defender.concedes and rec.judge.factors.M == 0.0
    user = roles.judge(log, None, None, make_ctx(tmp_path).retriever.context_for(log, "judge"))[1]["content"]
    assert '"network_isolation_can_mitigate": false' in user
