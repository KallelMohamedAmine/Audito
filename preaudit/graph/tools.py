"""Deterministic, read-only search tools the Defender may call (stage ⑦ support).

**This is the only thing the AI can "do"**: look things up in the audit graph and in the
REDACTED file views. Nothing here writes, executes, or reaches the network.

    find_paths(node_id)            -> attack paths internet -> node (empty = unreachable)
    neighbors(node_id, edge_type)  -> [{"node": "net:backend", "edge": "SHARES_NET", "internal": True, ...}]
    search_config(needle)          -> Evidence of lines containing `needle` (max 10)
    search_policy(query)           -> Evidence of policy chunks matching the query words (stretch)
    run(queries)                   -> executes ≤ 4 queries like {"tool": "search_config", "arg": "127.0.0.1"}

Owner: Swizzy (TASKS.md §4 step 12).
"""
from __future__ import annotations

import re
from typing import Any

import networkx as nx

from preaudit.graph.paths import paths_to, reachable
from preaudit.models import AttackPath, Evidence, Fact, FactKind, NodeType

MAX_HITS = 10
MAX_QUERIES = 4
TOOLS = ("find_paths", "neighbors", "search_config", "search_policy")


class GraphTools:
    def __init__(self, g: nx.DiGraph, files: dict[str, list[str]], facts: list[Fact], policy_chunks=()):
        self.g, self.files, self.facts = g, files, facts
        chunks: list[Evidence] = []
        for c in list(policy_chunks) + [f for f in facts if f.kind == FactKind.POLICY_CHUNK]:
            chunks.append(c.evidence if isinstance(c, Fact) else c)
        self.policy_chunks = chunks
        self._reach = reachable(g)

    # ----- tools -----
    def find_paths(self, node_id: str) -> list[AttackPath]:
        if node_id not in self.g:
            return []
        try:
            ttype = NodeType(self.g.nodes[node_id].get("type", "service"))
        except ValueError:
            ttype = NodeType.SERVICE
        return [AttackPath(path_id=f"Q-{i:02d}", nodes=p, target_type=ttype)
                for i, p in enumerate(paths_to(self.g, node_id), start=1)]

    def neighbors(self, node_id: str, edge_type: str | None = None) -> list[dict[str, Any]]:
        if node_id not in self.g:
            return []
        want = edge_type.upper() if edge_type else None
        seen: dict[tuple[str, str], dict[str, Any]] = {}
        for direction, edges in (("out", self.g.out_edges(node_id, data=True)), ("in", self.g.in_edges(node_id, data=True))):
            for u, v, d in edges:
                other = v if direction == "out" else u
                for et in d.get("types", [d.get("type")]):
                    if want and et != want:
                        continue
                    key = (other, et)
                    if key in seen:
                        seen[key]["direction"] = "both"
                        continue
                    nd = self.g.nodes[other]
                    item = {"node": other, "edge": et, "direction": direction, "type": nd.get("type"),
                            "reachable_from_internet": other in self._reach or other == "internet"}
                    if nd.get("type") == NodeType.NETWORK.value:
                        item["internal"] = bool(nd.get("internal"))
                    if d.get("evidence"):
                        item["evidence"] = d["evidence"][0]
                    seen[key] = item
        return sorted(seen.values(), key=lambda x: (x["edge"], x["node"]))

    def search_config(self, needle: str) -> list[Evidence]:
        needle = (needle or "").strip()
        if len(needle) < 2:
            return []
        hits = self._search(lambda line: needle in line)
        return hits or self._search(lambda line: needle.lower() in line.lower())

    def _search(self, match) -> list[Evidence]:
        hits: list[Evidence] = []
        for rel in sorted(self.files):
            for i, line in enumerate(self.files[rel], start=1):
                if match(line):
                    hits.append(Evidence(file=rel, line=i, snippet=line.strip()))
                    if len(hits) >= MAX_HITS:
                        return hits
        return hits

    def search_policy(self, query: str) -> list[Evidence]:
        words = {w for w in re.findall(r"\w{3,}", (query or "").lower())}
        if not words or not self.policy_chunks:
            return []
        scored = [(sum(w in c.snippet.lower() for w in words), i, c) for i, c in enumerate(self.policy_chunks)]
        scored = [s for s in scored if s[0] > 0]
        scored.sort(key=lambda s: (-s[0], s[1]))
        return [c for _, _, c in scored[:5]]

    # ----- dispatcher for the Defender's plan -----
    def run(self, queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for q in queries or []:
            if not isinstance(q, dict) or q.get("tool") not in TOOLS:
                continue  # unknown tools are ignored
            if len(results) >= MAX_QUERIES:
                break
            tool = q["tool"]
            arg = q.get("arg", q.get("node", q.get("needle", q.get("query", ""))))
            edge_type = q.get("edge_type")
            if isinstance(arg, (list, tuple)):
                arg, edge_type = (arg[0] if arg else ""), (arg[1] if len(arg) > 1 else edge_type)
            elif tool == "neighbors" and isinstance(arg, str) and "," in arg and edge_type is None:
                arg, edge_type = (s.strip() for s in arg.split(",", 1))
            arg = str(arg)
            item: dict[str, Any] = {"tool": tool, "arg": arg}
            try:
                if tool == "find_paths":
                    item["result"] = [p.model_dump(mode="json") for p in self.find_paths(arg)]
                    item["reachable_from_internet"] = arg in self._reach
                elif tool == "neighbors":
                    item["edge_type"] = edge_type
                    item["result"] = self.neighbors(arg, edge_type)
                elif tool == "search_config":
                    item["result"] = [e.model_dump() for e in self.search_config(arg)]
                else:
                    item["result"] = [e.model_dump() for e in self.search_policy(arg)]
            except Exception as e:  # a tool must never crash the council
                item["result"], item["error"] = [], f"{e.__class__.__name__}"
            results.append(item)
        return results
