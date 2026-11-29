"""Reachability from the internet node + attack paths (stage ④, ARCHITECTURE.md §9.3).

Modelling choice (documented): a network declared `internal: true` is a segmentation
boundary. Reachability never *enters* an internal network through its SHARES_NET edges,
so a service only attached to an internal network is unreachable unless something reaches
it directly (a public port, a proxy route, an explicit connection). The full graph keeps
every edge; only the traversal view filters them.

* `reachable(g)`  = descendants of `internet` in that view.
* `attack_paths(g)` = for each target (datastore, secret, privileged service), the 3 shortest
  simple paths from `internet` with at most `max_len` hops, numbered `P-01`, `P-02`, …

Owner: Swizzy (TASKS.md §4 step 11).
"""
from __future__ import annotations

from itertools import islice

import networkx as nx

from preaudit.models import AttackPath, NodeType

PATHS_PER_TARGET = 3
MAX_CANDIDATE_PATHS = 50   # bound the path enumeration on big graphs


def reach_view(g: nx.DiGraph) -> nx.DiGraph:
    """Graph view without edges that enter an internal network."""
    def keep(u: str, v: str) -> bool:
        d = g.nodes[v]
        return not (d.get("type") == NodeType.NETWORK.value and d.get("internal"))
    return nx.subgraph_view(g, filter_edge=keep)


def reachable(g: nx.DiGraph) -> set[str]:
    if "internet" not in g:
        return set()
    return set(nx.descendants(reach_view(g), "internet"))


def _target_type(d: dict) -> NodeType | None:
    t = d.get("type")
    if t == NodeType.DATASTORE.value:
        return NodeType.DATASTORE
    if t == NodeType.SECRET.value:
        return NodeType.SECRET
    if t == NodeType.SERVICE.value and d.get("privileged"):
        return NodeType.SERVICE
    return None


def paths_to(g: nx.DiGraph, target: str, max_len: int = 6, k: int = PATHS_PER_TARGET) -> list[list[str]]:
    """Up to `k` shortest simple paths internet -> target (≤ max_len hops) in the reach view."""
    view = reach_view(g)
    if "internet" not in view or target not in view or target == "internet":
        return []
    try:
        gen = nx.shortest_simple_paths(view, "internet", target)
        out = []
        for p in islice(gen, MAX_CANDIDATE_PATHS):
            if len(p) - 1 > max_len:
                break  # paths come shortest first
            out.append(p)
            if len(out) == k:
                break
        return out
    except nx.NetworkXNoPath:
        return []


def attack_paths(g: nx.DiGraph, max_len: int = 6) -> list[AttackPath]:
    found: list[AttackPath] = []
    for node in sorted(g.nodes):
        ttype = _target_type(g.nodes[node])
        if ttype is None:
            continue
        for p in paths_to(g, node, max_len):
            found.append(AttackPath(path_id=f"P-{len(found) + 1:02d}", nodes=p, target_type=ttype))
    return found
