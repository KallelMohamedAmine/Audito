"""Deterministic, read-only search tools the Defender may call.

Owner: Swizzy. STUB — every tool returns nothing. Replace (TASKS.md §4 step 12).
"""
from typing import Any

import networkx as nx

from preaudit.models import AttackPath, Evidence, Fact


class GraphTools:
    def __init__(self, g: nx.DiGraph, files: dict[str, list[str]], facts: list[Fact], policy_chunks=()):
        self.g, self.files, self.facts, self.policy_chunks = g, files, facts, list(policy_chunks)

    def find_paths(self, node_id: str) -> list[AttackPath]:
        return []

    def neighbors(self, node_id: str, edge_type: str | None = None) -> list[dict[str, Any]]:
        return []

    def search_config(self, needle: str) -> list[Evidence]:
        return []

    def search_policy(self, query: str) -> list[Evidence]:
        return []

    def run(self, queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return []
