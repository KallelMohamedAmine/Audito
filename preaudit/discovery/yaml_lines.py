"""Read YAML while keeping line numbers (stage ①, discovery).

PyYAML's `safe_load` throws line numbers away. `yaml.compose()` instead returns the
*node tree*, where every node carries `start_mark.line` (0-based). These helpers walk
that tree so parsers can cite the exact line of every value.

Owner: Swizzy (TASKS.md §4 step 2).
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

__all__ = ["load", "to_plain", "get", "line", "items", "seq", "scalar", "MappingNode", "ScalarNode", "SequenceNode"]


def load(text: str) -> Node | None:
    """Compose a YAML document into a node tree (SafeLoader: never builds Python objects)."""
    return yaml.compose(text, Loader=yaml.SafeLoader)


def line(node: Node) -> int:
    """1-based line where `node` starts."""
    return node.start_mark.line + 1


def to_plain(node: Node | None) -> Any:
    """Mapping/Sequence/Scalar node -> plain Python values (safe constructor, merges `<<`)."""
    if node is None:
        return None
    loader = yaml.SafeLoader("")
    try:
        return loader.construct_object(node, deep=True)
    finally:
        loader.dispose()


def scalar(node: Node | None) -> str | None:
    """Raw text of a scalar node, exactly as written (no type resolution: '8080:80' stays a string)."""
    if isinstance(node, ScalarNode):
        return node.value
    return None


def items(node: Node | None) -> Iterator[tuple[ScalarNode, Node]]:
    """(key_node, value_node) pairs of a mapping, following `<<` merge keys. Later keys win."""
    if not isinstance(node, MappingNode):
        return
    seen: set[str] = set()
    own: list[tuple[Node, Node]] = []
    merged: list[tuple[Node, Node]] = []
    for k, v in node.value:
        if isinstance(k, ScalarNode) and k.tag == "tag:yaml.org,2002:merge":
            sources = v.value if isinstance(v, SequenceNode) else [v]
            for src in sources:
                merged.extend(items(src))
        else:
            own.append((k, v))
    for k, v in own + merged:  # own keys take precedence over merged ones
        key = k.value if isinstance(k, ScalarNode) else repr(k)
        if key in seen:
            continue
        seen.add(key)
        yield k, v  # type: ignore[misc]


def seq(node: Node | None) -> list[Node]:
    """Children of a sequence node ([] for anything else)."""
    return list(node.value) if isinstance(node, SequenceNode) else []


def get(node: Node | None, *keys: str) -> Node | None:
    """Walk mapping keys and return the child NODE (keeps `.start_mark`), or None if missing.

    >>> get(root, "services", "db", "ports")   # -> SequenceNode
    """
    cur = node
    for key in keys:
        if not isinstance(cur, MappingNode):
            return None
        for k, v in items(cur):
            if k.value == key:
                cur = v
                break
        else:
            return None
    return cur


def get_key(node: Node | None, key: str) -> ScalarNode | None:
    """The KEY node for `key` in a mapping (useful to cite the `db:` line itself)."""
    for k, _ in items(node):
        if k.value == key:
            return k
    return None
