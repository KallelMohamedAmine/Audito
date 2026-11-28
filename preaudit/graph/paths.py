"""Reachability from the internet node + attack paths.

Owner: Swizzy. STUB. Replace (TASKS.md §4 step 11).
"""
import networkx as nx

from preaudit.models import AttackPath


def reachable(g: nx.DiGraph) -> set[str]:
    return set(nx.descendants(g, "internet")) if "internet" in g else set()


def attack_paths(g: nx.DiGraph, max_len: int = 6) -> list[AttackPath]:
    return []
