"""One function to call a local model with a JSON schema: complete(role, messages, schema, settings).

Owner: Kallel (TASKS.md §5.3 step 5).

- Ollama structured outputs (`format` = the Pydantic JSON schema), temperature 0, seed 42.
- Response cache (llm/cache.py); 1 retry with the validation error on invalid JSON;
  then LLMUnavailable (the pipeline turns the candidate into an unreviewed finding).
- FakeLLM: deterministic, no Ollama. Activate with PREAUDIT_FAKE_LLM=1 or use_fake_llm().
  It reads the <candidate> block of the prompt and answers with valid, citable JSON,
  so teammates can run the whole pipeline and their tests without a model.
"""
from __future__ import annotations

import json
import os
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError

from preaudit.config import W_TABLE, Settings
from preaudit.llm import cache


class LLMUnavailable(RuntimeError):
    """The model could not produce a valid answer (down, missing, or invalid JSON twice)."""


@dataclass
class LLMStats:
    calls: int = 0
    cache_hits: int = 0
    latency_s: float = 0.0
    errors: list[str] = field(default_factory=list)


_FAKE: "FakeLLM | None" = None


def _fake_active() -> "FakeLLM | None":
    if _FAKE is not None:
        return _FAKE
    if os.environ.get("PREAUDIT_FAKE_LLM", "") in ("1", "true", "yes"):
        return FakeLLM()
    return None


@contextmanager
def use_fake_llm(fake: "FakeLLM | None" = None):
    """with use_fake_llm(): run_audit(...)  -> no Ollama needed."""
    global _FAKE
    previous, _FAKE = _FAKE, fake or FakeLLM()
    try:
        yield _FAKE
    finally:
        _FAKE = previous


def complete(role: str, messages: list[dict], schema: type[BaseModel], settings: Settings,
             num_predict: int = 400, stats: LLMStats | None = None, think: bool | None = None) -> BaseModel:
    stats = stats if stats is not None else LLMStats()
    fake = _fake_active()
    if fake is not None:
        stats.calls += 1
        return fake.answer(role, messages, schema)

    model = settings.model_for(role)
    think = settings.think if think is None else think
    options = {"temperature": 0, "seed": 42, "num_predict": num_predict, "num_ctx": 8192}
    json_schema = schema.model_json_schema()
    key = cache.cache_key(model, messages, json_schema, options, think)
    hit = cache.get(key)
    if hit is not None:
        try:
            obj = schema.model_validate_json(hit)
            stats.cache_hits += 1
            return obj
        except ValidationError:
            pass  # stale entry (schema changed): call the model again

    try:
        from ollama import Client

        client = Client(host=settings.ollama_host)
    except Exception as e:  # pragma: no cover
        raise LLMUnavailable(f"{role}: ollama client unavailable: {e}") from e

    convo = list(messages)
    last_error = ""
    for _attempt in range(2):
        t0 = time.perf_counter()
        try:
            resp = client.chat(model=model, messages=convo, format=json_schema, options=options,
                               keep_alive="30m", think=think)
        except Exception as e:
            stats.errors.append(str(e))
            raise LLMUnavailable(f"{role}: {model} call failed: {e}") from e
        finally:
            stats.latency_s += time.perf_counter() - t0
        stats.calls += 1
        content = resp.message.content or ""
        try:
            obj = schema.model_validate_json(content)
        except ValidationError as e:
            last_error = str(e)[:600]
            stats.errors.append(last_error)
            convo = convo + [
                {"role": "assistant", "content": content[:2000]},
                {"role": "user", "content": f"Your JSON was invalid: {last_error}\nReply again with valid JSON only."},
            ]
            continue
        cache.put(key, content, {"role": role, "model": model})
        return obj
    raise LLMUnavailable(f"{role}: invalid JSON twice from {model}: {last_error}")


# ---------------------------------------------------------------- FakeLLM
_BLOCK = re.compile(r"<(?P<tag>candidate|tool_results|defender_answer|ancs_controls)>\s*(?P<body>.*?)\s*</(?P=tag)>", re.S)


class FakeLLM:
    """Deterministic stand-in for the council. Answers are built from the prompt's <candidate> JSON.

    Behaviour (useful for pipeline tests):
    - Auditor: cites the candidate's own evidence and first control.
    - Defender: plans find_paths/search_config; concedes unless the candidate is unreachable
      AND a tool result cites a 127.0.0.1 bind or an internal network -> M = 1.0.
    - Judge: S = middle of the detector band, W from W_TABLE, M from the Defender, C = 1.0.
    """

    def answer(self, role: str, messages: list[dict], schema: type[BaseModel]) -> BaseModel:
        # only the user turns hold data blocks (the system prompt names the tags in plain text)
        text = "\n".join(m.get("content", "") for m in messages if m.get("role") == "user")
        blocks = {m.group("tag"): m.group("body") for m in _BLOCK.finditer(text)}
        cand = _loads(blocks.get("candidate", "{}"))
        tools = _loads(blocks.get("tool_results", "[]")) or []
        controls = cand.get("candidate_controls") or ["8.9"]
        control = controls[0]
        evidence = cand.get("evidence", [])[:2]
        name = schema.__name__

        kb_controls = {c.get("id"): c for c in (_loads(blocks.get("ancs_controls", "[]")) or []) if isinstance(c, dict)}
        verifs = kb_controls.get(control, {}).get("verifications") or [f"Vérification du contrôle {control}"]
        if name == "AuditorOutput":
            return schema(ancs_control=control, failed_verification=verifs[0],
                          evidence=evidence, argument=f"[fake] {cand.get('title', 'finding')} fails {control}.",
                          rag_sources=[{"control": control, "section": "verifications"}])
        if name == "DefenderQueries":
            node = cand.get("node_id", "")
            return schema(queries=[{"tool": "find_paths", "arg": node}, {"tool": "search_config", "arg": "127.0.0.1"}])
        mitigation = self._mitigation(cand, tools)
        if name == "DefenderOutput":
            return schema(concedes=mitigation is None, defender_evidence=[mitigation] if mitigation else [],
                          mitigation_claim="loopback bind / internal network" if mitigation else "",
                          argument="[fake] mitigation found" if mitigation else "[fake] no compensating control found; conceding.",
                          rag_sources=[])
        if name == "JudgeOutput":
            defence = _loads(blocks.get("defender_answer", "{}"))
            if defence and not defence.get("concedes", True) and defence.get("defender_evidence"):
                mitigation = defence["defender_evidence"][0]
            lo, hi = cand.get("severity_band", [50, 50])
            m = 1.0 if mitigation else 0.0
            verdict = "DISMISSED" if m >= 0.9 else "CONFIRMED"
            return schema(
                verdict=verdict, ancs_control=control,
                factors={"S": (lo + hi) // 2, "S_reason": "[fake] band midpoint", "W": W_TABLE.get(control, 1.0),
                         "W_reason": "[fake] W table", "M": m, "M_reason": "[fake]", "C": 1.0, "C_reason": "[fake]"},
                maturity_estimate=2 if m else 0,
                judge_summary_fr=f"[fake] {cand.get('title', '')}", judge_summary_en=f"[fake] {cand.get('title', '')}",
                remediation={"summary": cand.get("remediation_hint", ""), "proposed_patch": "", "priority": "P1", "effort_hj": 0.5},
                rag_sources=[{"control": control, "section": "verifications"}],
            )
        raise LLMUnavailable(f"FakeLLM has no answer for schema {name}")

    @staticmethod
    def _mitigation(cand: dict, tools: list) -> dict | None:
        if cand.get("reachable_from_internet", True) or not cand.get("network_isolation_can_mitigate", True):
            return None
        for result in tools:
            for ev in (result.get("result") or []) if isinstance(result, dict) else []:
                if isinstance(ev, dict) and "127.0.0.1" in str(ev.get("snippet", "")):
                    return {"file": ev.get("file", ""), "line": ev.get("line", 1), "snippet": ev.get("snippet", "")}
        return None


def _loads(body: str):
    try:
        return json.loads(body)
    except (ValueError, TypeError):
        return {}
