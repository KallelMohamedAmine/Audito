"""complete(role, messages, schema, settings) via Ollama structured outputs.

Owner: Kallel. STUB — always unavailable. Replace (TASKS.md §5.3 step 5).
"""
from pydantic import BaseModel

from preaudit.config import Settings


class LLMUnavailable(RuntimeError):
    pass


def complete(role: str, messages: list[dict], schema: type[BaseModel], settings: Settings,
             num_predict: int = 400) -> BaseModel:
    raise LLMUnavailable(f"STUB: llm.complete not implemented ({role})")


class FakeLLM:
    """Canned answers from tests/fixtures/ai/*.json, for running without Ollama. TODO (Kallel)."""
