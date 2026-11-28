"""Facts -> NetworkX DiGraph (ARCHITECTURE.md §9.3).

Owner: Swizzy. STUB — only the internet node. Replace (TASKS.md §4 step 10).
"""
import networkx as nx

from preaudit.models import Fact


def build_graph(facts: list[Fact]) -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_node("internet", type="internet", evidence=[])
    return g
