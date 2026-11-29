"""llm.client: retry on invalid JSON, LLMUnavailable, cache hit, FakeLLM. No Ollama needed."""
from types import SimpleNamespace

import pytest

from preaudit.config import Settings
from preaudit.llm import client as llm
from preaudit.llm.client import FakeLLM, LLMStats, LLMUnavailable, complete, use_fake_llm
from preaudit.models import AuditorOutput

GOOD = '{"ancs_control":"8.22","failed_verification":"Si le réseau est divisé","evidence":[],"argument":"x","rag_sources":[]}'


class FakeClient:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), 0

    def chat(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(message=SimpleNamespace(content=self.answers.pop(0)))


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDITO_CACHE_DIR", str(tmp_path))
    for k in ("AUDITO_FAKE_LLM", "PREAUDIT_FAKE_LLM", "AUDITO_NO_CACHE", "PREAUDIT_NO_CACHE"):
        monkeypatch.delenv(k, raising=False)
    return Settings(target=tmp_path)


def patch_client(monkeypatch, fake):
    import ollama
    monkeypatch.setattr(ollama, "Client", lambda host=None: fake)


def test_retry_after_invalid_json(settings, monkeypatch):
    fake = FakeClient(["not json", GOOD])
    patch_client(monkeypatch, fake)
    stats = LLMStats()
    out = complete("auditor", [{"role": "user", "content": "hi"}], AuditorOutput, settings, stats=stats)
    assert out.ancs_control == "8.22" and fake.calls == 2 and stats.calls == 2


def test_two_failures_raise(settings, monkeypatch):
    patch_client(monkeypatch, FakeClient(["bad", "still bad"]))
    with pytest.raises(LLMUnavailable):
        complete("auditor", [{"role": "user", "content": "x"}], AuditorOutput, settings)


def test_cache_hit_skips_model(settings, monkeypatch):
    fake = FakeClient([GOOD])
    patch_client(monkeypatch, fake)
    msgs = [{"role": "user", "content": "same prompt"}]
    complete("auditor", msgs, AuditorOutput, settings)
    stats = LLMStats()
    complete("auditor", msgs, AuditorOutput, settings, stats=stats)
    assert fake.calls == 1 and stats.cache_hits == 1


def test_connection_error_raises_unavailable(settings, monkeypatch):
    class Down:
        def chat(self, **kw):
            raise ConnectionError("refused")
    patch_client(monkeypatch, Down())
    with pytest.raises(LLMUnavailable):
        complete("judge", [{"role": "user", "content": "x"}], AuditorOutput, settings)


def test_fake_llm_context_and_env(settings, monkeypatch):
    msg = [{"role": "user", "content": '<candidate>{"candidate_controls":["8.22"],"evidence":[]}</candidate>'}]
    with use_fake_llm():
        assert complete("auditor", msg, AuditorOutput, settings).ancs_control == "8.22"
    monkeypatch.setenv("AUDITO_FAKE_LLM", "1")
    assert llm._fake_active() is not None
    assert isinstance(llm._fake_active(), FakeLLM)
