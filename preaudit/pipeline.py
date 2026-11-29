"""Run stages ⓪-⑩ in order and return the RunResult.

Owner: Louay (TASKS.md §6.3 step 3). Each stage is another member's function behind the
ARCHITECTURE §8 interface; until a real one is merged, its M0 stub answers instead.
"""
from __future__ import annotations

import configparser
import json
import re
import time
from collections.abc import Callable
from pathlib import Path

from preaudit.config import KB_DIR, PRODUCT_NAME, Settings
from preaudit.council.loop import judge_candidate
from preaudit.detectors import run_detectors
from preaudit.discovery import discover
from preaudit.graph import GraphTools, attack_paths, build_graph
from preaudit.intel.osv import lookup_vulns
from preaudit.models import AuditContext, CandidateFinding, CouncilRecord, FactKind, RunManifest, RunResult
from preaudit.privacy import redact
from preaudit.rag.kb import KB
from preaudit.render import graph_json, write_outputs
from preaudit.scoring import score
from preaudit.store import new_run
from preaudit.verify import finding_from_candidate, verify

Progress = Callable[[str], None]


def _git_dir(target: Path) -> Path | None:
    """The .git directory of the repo containing target (handles worktree/submodule 'gitdir:' files)."""
    for d in [target, *target.parents]:
        g = d / ".git"
        if g.is_dir():
            return g
        if g.is_file():
            text = g.read_text(encoding="utf-8", errors="replace").strip()
            if text.startswith("gitdir:"):
                p = Path(text[7:].strip())
                return p if p.is_absolute() else (d / p).resolve()
    return None


def git_info(target: Path) -> tuple[str | None, str | None]:
    """(origin url, HEAD commit) of the target for the attestation log (FR-02), or (None, None).

    Reads the .git files directly and never runs `git`: a hostile repository config (core.fsmonitor,
    aliases, hooks…) could otherwise make the auditor execute code (ARCHITECTURE §15, NFR-09).
    """
    try:
        g = _git_dir(Path(target).resolve())
        if g is None:
            return None, None
        common = g
        if (g / "commondir").is_file():  # linked worktree: config and refs live in the main .git
            common = (g / (g / "commondir").read_text(encoding="utf-8").strip()).resolve()
        cfg = configparser.ConfigParser(strict=False, interpolation=None)
        cfg.read(common / "config", encoding="utf-8")
        remote = cfg.get('remote "origin"', "url", fallback=None)
        head = (g / "HEAD").read_text(encoding="utf-8").strip()
        commit: str | None = head if re.fullmatch(r"[0-9a-f]{40,64}", head) else None
        if head.startswith("ref:"):
            ref = head[4:].strip()
            for base in (g, common):
                if (base / ref).is_file():
                    commit = (base / ref).read_text(encoding="utf-8").strip()
                    break
            else:
                packed = common / "packed-refs"
                if packed.is_file():
                    for line in packed.read_text(encoding="utf-8").splitlines():
                        if line.endswith(" " + ref):
                            commit = line.split()[0]
        return remote, commit
    except (OSError, configparser.Error, UnicodeDecodeError):
        return None, None


def _kb_version() -> str:
    manifest = KB_DIR / "manifest.json"
    if not manifest.is_file():
        return ""
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    version = data.get("version") or data.get("built_at") or data.get("built") or data.get("source") or ""
    digest = str(data.get("controls_sha256") or "")[:12]
    return " · ".join(x for x in (str(version), digest) if x)


def module_warnings() -> list[str]:
    """Warnings other stages keep in a module-level `last_warnings` list (detectors, OSV), reset each run."""
    import importlib

    out: list[str] = []
    for mod, label in (("preaudit.intel.osv", "osv"), ("preaudit.detectors.base", "detectors")):
        try:
            out += [f"{label}: {w}" for w in getattr(importlib.import_module(mod), "last_warnings", []) or []]
        except Exception:  # noqa: BLE001 — a missing/odd module never breaks the run
            continue
    return out


def council_warnings(records: dict[str, CouncilRecord], host: str) -> list[str]:
    """Say when the AI review did not happen, so a run never looks council-reviewed when it is rules-only.

    The council keeps the error on each record (Ollama down, model missing, invalid JSON twice); without this
    the run finished silently with the deterministic result.
    """
    failed = [(cid, rec.error) for cid, rec in records.items() if not rec.reviewed_by_council]
    if not failed:
        return []
    if len(failed) == len(records):
        return [f"council: rules-only result, the AI reviewed 0 of {len(records)} findings. "
                f"Is Ollama running at {host}? Run `audito doctor`. First error: {failed[0][1]}"]
    return [f"council: {cid} not reviewed by the AI ({err}); rules-only result kept" for cid, err in failed]


def policy_warnings(policy, facts) -> list[str]:
    """--policy is accepted but policy ingestion (FR-16) is not built yet: say so instead of ignoring it silently."""
    if not policy or any(f.kind == FactKind.POLICY_CHUNK for f in facts):
        return []
    return [f"--policy is not supported in this version; {Path(policy).name} was ignored (coverage unchanged)"]


def policy_controls(facts) -> set[str]:
    """Controls a --policy chunk was matched to (FR-16): POLICY_CHUNK facts carry attrs["controls"]."""
    out: set[str] = set()
    for f in facts:
        if f.kind == FactKind.POLICY_CHUNK:
            out |= {str(c) for c in (f.attrs.get("controls") or [])}
    return out


def gate(cands: list[CandidateFinding], s: Settings) -> list[CandidateFinding]:
    """Candidates sent to the council: upper severity ≥ threshold, worst first, at most N (latency budget)."""
    eligible = [c for c in cands if c.severity_band[1] >= s.council_min_severity]
    eligible.sort(key=lambda c: (-c.severity_band[1], c.candidate_id))
    return eligible[: s.max_council_findings]


def run_audit(s: Settings, progress: Progress | None = None) -> RunResult:
    say = progress or (lambda _msg: None)
    timings: dict[str, float] = {}
    t0 = time.perf_counter()

    def lap(name: str) -> None:
        nonlocal t0
        now = time.perf_counter()
        timings[name] = round(now - t0, 3)
        t0 = now

    target = Path(s.target)
    say("① discovery"); d = discover(target, s); lap("discovery")
    say(f"② privacy ({len(d.files)} files)"); r = redact(d); lap("privacy")
    say("③④ graph + attack paths")
    g = build_graph(r.facts)
    paths = attack_paths(g)
    lap("graph")
    ctx = AuditContext(settings=s, root=str(target), files=r.files, facts=r.facts, graph=g, paths=paths)
    say("⑤ detectors" + (" (offline: OSV skipped/cached)" if s.offline else " + OSV.dev"))
    ctx.vulns = lookup_vulns([f for f in r.facts if f.kind == FactKind.DEPENDENCY], s.offline)
    ctx.tools = GraphTools(g, r.files, r.facts)
    cands = run_detectors(ctx)
    lap("detectors")

    kb = KB.load(KB_DIR)
    records: dict[str, CouncilRecord] = {}
    use_llm = not s.no_llm and s.mode in ("single", "council")
    if use_llm:
        from preaudit.rag.retriever import Retriever  # imported late: may load embeddings

        ctx.retriever = Retriever(kb)
        gated = gate(cands, s)
        for i, c in enumerate(gated, 1):
            say(f"⑦ council {i}/{len(gated)}: {c.candidate_id} {c.detector_id} on {c.node_id}")
            records[c.candidate_id] = judge_candidate(c, ctx, mode=s.mode)
        lap("council")

    say("⑧ verifier")
    findings = []
    for c in cands:
        rec = records.get(c.candidate_id)
        if rec is not None:
            findings.append(verify(rec, ctx, kb=kb))
        else:
            findings.append(finding_from_candidate(c, ctx, apply_reach_cap=(s.mode != "detectors"), kb=kb))
    lap("verify")
    say("⑨ scoring")
    board = score(findings, kb, policy_controls=policy_controls(r.facts))
    lap("scoring")

    run_id, out_dir = new_run(s)
    remote, commit = git_info(target)
    manifest = RunManifest(
        run_id=run_id, product=PRODUCT_NAME, target_root=str(target.resolve()),
        git_remote=remote, git_commit=commit, attested_by_user=s.i_own_this,
        profile=s.profile, mode=s.mode,
        models={role: s.model_for(role) for role in ("auditor", "defender", "judge")} if use_llm else {},
        kb_version=_kb_version(), offline=s.offline, timings_s=timings,
        llm_calls=sum(rec.llm_calls for rec in records.values()),
        cache_hits=sum(rec.cache_hits for rec in records.values()),
    )
    result = RunResult(
        manifest=manifest, findings=findings, scoreboard=board, graph=graph_json(g, findings),
        attack_paths=paths, transcripts={cid: rec.model_dump(mode="json") for cid, rec in records.items()},
    )
    say(f"⑩ outputs → {out_dir}")
    warnings = (council_warnings(records, s.ollama_host) + policy_warnings(s.policy, r.facts)
                + list(d.warnings) + module_warnings())
    write_outputs(result, out_dir, kb=kb, warnings=warnings)
    return result
