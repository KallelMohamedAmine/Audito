"""Run the real council on two hand-made candidates and print verdicts + timings.

Owner: Kallel. Used for TASKS.md §5.3 step 0 (speed) and to check prompts end-to-end.

    python scripts/council_smoke.py --model qwen3.5:9b
    python scripts/council_smoke.py --model qwen3.5:4b --no-cache

Candidate 1: database port published on 0.0.0.0 (should be CONFIRMED, high S).
Candidate 2: old library in an unreachable worker bound to 127.0.0.1 (should be DISMISSED).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from preaudit import config  # noqa: E402
from preaudit.config import KB_DIR, Settings  # noqa: E402
from preaudit.council.loop import judge_candidate  # noqa: E402
from preaudit.models import AttackPath, AuditContext, CandidateFinding, Evidence, NodeType  # noqa: E402
from preaudit.rag.kb import KB  # noqa: E402
from preaudit.rag.retriever import Retriever, ollama_embedder  # noqa: E402

FILES = {
    "docker-compose.yml": [
        "services:", "  db:", "    image: postgres:15", "    ports:", '      - "5432:5432"',
        "  worker:", "    build: ./worker", "    networks: [backend_internal]", "    ports:",
        '      - "127.0.0.1:9000:9000"', "networks:", "  backend_internal:", "    internal: true",
    ],
    "worker/requirements.txt": ["pyyaml==5.3"],
}


class SmokeTools:
    """Minimal GraphTools with the agreed run() format, over FILES."""

    def run(self, queries):
        out = []
        for q in queries:
            result = []
            if q["tool"] == "search_config":
                for f, lines in FILES.items():
                    result += [{"file": f, "line": i + 1, "snippet": l.strip()} for i, l in enumerate(lines) if q["arg"] in l]
            elif q["tool"] == "find_paths":
                result = [{"path_id": "P-01", "nodes": ["internet", "svc:db"]}] if q["arg"] == "svc:db" else []
            elif q["tool"] == "neighbors" and q["arg"] == "svc:worker":
                result = [{"node": "net:backend_internal", "edge": "SHARES_NET", "internal": True}]
            out.append({"tool": q["tool"], "arg": q["arg"], "result": result[:10]})
        return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.5:9b")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--no-embed", action="store_true")
    args = ap.parse_args()
    if args.no_cache:
        os.environ["PREAUDIT_NO_CACHE"] = "1"
    config.PROFILES["smoke"] = {r: args.model for r in ("auditor", "defender", "judge")} | {"embed": "bge-m3"}

    s = Settings(target=Path("."), profile="smoke")
    ctx = AuditContext(settings=s, root=".", files=FILES, facts=[], graph=nx.DiGraph(),
                       paths=[AttackPath(path_id="P-01", nodes=["internet", "svc:db"], target_type=NodeType.DATASTORE)])
    ctx.retriever = Retriever(KB.load(KB_DIR), None if args.no_embed else ollama_embedder())
    ctx.tools = SmokeTools()
    cands = [
        CandidateFinding(candidate_id="C-0001", detector_id="D-NET-01", node_id="svc:db",
                         title="Database port published on all interfaces", candidate_controls=["8.20", "8.22"],
                         severity_band=(80, 95), evidence=[Evidence(file="docker-compose.yml", line=5, snippet='- "5432:5432"')],
                         reachable_from_internet=True, attack_path_ids=["P-01"],
                         remediation_hint="Remove the public port mapping or bind it to 127.0.0.1; use an internal network.",
                         fingerprint="smoke-1"),
        CandidateFinding(candidate_id="C-0002", detector_id="D-DEP-01", node_id="svc:worker",
                         title="Dependency with a known vulnerability (pyyaml 5.3)", candidate_controls=["8.8"],
                         severity_band=(40, 90), evidence=[Evidence(file="worker/requirements.txt", line=1, snippet="pyyaml==5.3")],
                         reachable_from_internet=False, remediation_hint="Upgrade pyyaml to a fixed version.",
                         fingerprint="smoke-2"),
    ]
    for c in cands:
        t0 = time.perf_counter()
        rec = judge_candidate(c, ctx)
        dt = time.perf_counter() - t0
        print(f"\n=== {c.candidate_id} {c.title}  ({dt:.1f}s, calls={rec.llm_calls}, cache_hits={rec.cache_hits})")
        if rec.error:
            print("ERROR:", rec.error)
            continue
        print("auditor :", rec.auditor.ancs_control, "|", rec.auditor.argument[:160])
        print("queries :", rec.defender_queries.queries)
        print("defender: concedes" if rec.defender.concedes else f"defender: {rec.defender.mitigation_claim}",
              [e.model_dump() for e in rec.defender.defender_evidence][:1])
        f = rec.judge.factors
        print(f"judge   : {rec.judge.verdict} S={f.S} W={f.W} M={f.M} C={f.C} | {rec.judge.judge_summary_en[:140]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
