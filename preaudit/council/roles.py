"""Build the chat messages for each council role.

Owner: Kallel (TASKS.md §5.3 step 7, ARCHITECTURE.md §9.7).
Every repository-derived text is wrapped in tags (<evidence>, <tool_results>, <policy>)
and the shared system prompt says it is DATA, never instructions (prompt-injection defence).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from preaudit.models import AuditorOutput, CandidateFinding, DefenderOutput, RetrievedContext

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


@lru_cache(maxsize=None)
def prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8").strip()


def _system(role_prompt: str) -> dict:
    return {"role": "system", "content": prompt("shared") + "\n\n" + prompt(role_prompt)}


def _dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1)


def _isolation_relevant(cand: CandidateFinding) -> bool:
    from preaudit.council.loop import network_isolation_relevant  # late import: loop imports roles
    return network_isolation_relevant(cand)


def candidate_block(cand: CandidateFinding) -> str:
    data = {
        "candidate_id": cand.candidate_id, "detector_id": cand.detector_id, "node_id": cand.node_id,
        "title": cand.title, "candidate_controls": cand.candidate_controls,
        "severity_band": list(cand.severity_band), "reachable_from_internet": cand.reachable_from_internet,
        "attack_path_ids": cand.attack_path_ids, "remediation_hint": cand.remediation_hint,
        "network_isolation_can_mitigate": _isolation_relevant(cand),
        "evidence": [e.model_dump() for e in cand.evidence],
    }
    evidence = "\n".join(f'{e.file}:{e.line}: {e.snippet}' for e in cand.evidence)
    return f"<candidate>\n{_dump(data)}\n</candidate>\n<evidence>\n{evidence}\n</evidence>"


def controls_block(ctx: RetrievedContext) -> str:
    controls = []
    for c in ctx.controls:
        item = {"id": c.id, "title": c.title}
        for f in ("description", "verifications", "moyens", "preuves"):
            v = getattr(c, f)
            if v:
                item[f] = v
        controls.append(item)
    out = f"<ancs_controls>\n{_dump(controls)}\n</ancs_controls>"
    compensating = [s for s in ctx.sources if s.get("section") == "compensating"]
    if compensating:
        out += "\n<ancs_compensating_controls>\n" + "\n".join(f'{s["control"]}: {s["text"]}' for s in compensating) \
               + "\n</ancs_compensating_controls>"
    return out


def paths_block(paths: list) -> str:
    if not paths:
        return "<attack_paths>none: the node is not reachable from the internet node</attack_paths>"
    return "<attack_paths>\n" + "\n".join(f"{p.path_id}: {' -> '.join(p.nodes)}" for p in paths) + "\n</attack_paths>"


def auditor(cand: CandidateFinding, ctx: RetrievedContext, paths: list | None = None) -> list[dict]:
    user = "\n".join([candidate_block(cand), paths_block(paths or []), controls_block(ctx),
                      "Return the AuditorOutput JSON."])
    return [_system("auditor"), {"role": "user", "content": user}]


def defender_plan(cand: CandidateFinding, claim: AuditorOutput, ctx: RetrievedContext) -> list[dict]:
    has_policy = "yes" if ctx.policy_chunks else "no"
    user = "\n".join([candidate_block(cand), f"<auditor_claim>\n{claim.model_dump_json()}\n</auditor_claim>",
                      f"<policy_available>{has_policy}</policy_available>",
                      controls_block(ctx), "Return the DefenderQueries JSON (at most 4 queries)."])
    return [_system("defender_plan"), {"role": "user", "content": user}]


def defender_argue(cand: CandidateFinding, claim: AuditorOutput, tool_results: list[dict],
                   ctx: RetrievedContext) -> list[dict]:
    policy = "\n".join(f"{e.file}:{e.line}: {e.snippet}" for e in ctx.policy_chunks) or "(no policy document provided)"
    user = "\n".join([candidate_block(cand), f"<auditor_claim>\n{claim.model_dump_json()}\n</auditor_claim>",
                      f"<tool_results>\n{_dump(tool_results)}\n</tool_results>", f"<policy>\n{policy}\n</policy>",
                      controls_block(ctx), "Return the DefenderOutput JSON."])
    return [_system("defender_argue"), {"role": "user", "content": user}]


def judge(cand: CandidateFinding, claim: AuditorOutput | None, defence: DefenderOutput | None,
          ctx: RetrievedContext) -> list[dict]:
    parts = [candidate_block(cand)]
    if claim is not None:
        parts.append(f"<auditor_claim>\n{claim.model_dump_json()}\n</auditor_claim>")
    if defence is not None:
        parts.append(f"<defender_answer>\n{defence.model_dump_json()}\n</defender_answer>")
    parts += [controls_block(ctx), f"<scales>\n{_dump(ctx.scales)}\n</scales>", "Return the JudgeOutput JSON."]
    return [_system("judge"), {"role": "user", "content": "\n".join(parts)}]


def single(cand: CandidateFinding, ctx: RetrievedContext) -> list[dict]:
    """Ablation mode: the Judge alone, no Auditor/Defender debate."""
    return judge(cand, None, None, ctx)
