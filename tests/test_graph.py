"""Tests for stages ③④ graph + paths (Swizzy)."""
import json
from pathlib import Path

import networkx as nx

from preaudit.discovery import discover
from preaudit.graph import attack_paths, build_graph, reachable
from preaudit.graph.builder import is_public_bind
from preaudit.models import Evidence, Fact, FactKind
from preaudit.privacy import redact
from tests.test_discovery import make_shop


def _shop_graph(tmp_path: Path) -> nx.DiGraph:
    root = make_shop(tmp_path)
    return build_graph(redact(discover(root)).facts)


def _f(kind: FactKind, subject: str, line: int = 1, **attrs) -> Fact:
    return Fact(kind=kind, subject=subject, attrs=attrs, evidence=Evidence(file="docker-compose.yml", line=line, snippet="x"))


def test_graph_db_exposed(tmp_path: Path):
    g = _shop_graph(tmp_path)
    assert g.nodes["svc:db"]["type"] == "datastore"
    e = g.edges["internet", "svc:db"]
    assert e["type"] == "EXPOSES" and e["port"] == 5432
    assert e["evidence"][0] == {"file": "docker-compose.yml", "line": 31, "snippet": '- "5432:5432"'}
    assert g.has_edge("internet", "svc:nginx")
    assert set(g.edges["svc:nginx", "svc:api"]["types"]) == {"CONNECTS", "ROUTES_TO"}
    assert g.has_edge("svc:api", "svc:db")          # DB_HOST=db / DSN host / depends_on
    assert g.has_edge("svc:api", "dep:pypi/flask@2.0.1")
    assert g.has_edge("svc:api", "route:GET /admin/orders")
    assert g.has_edge("svc:api", "secret:SECRET_KEY")
    json.dumps(nx.node_link_data(g, edges="links"))  # JSON-ready for graph.json


def test_loopback_bind_no_internet_edge(tmp_path: Path):
    g = _shop_graph(tmp_path)
    assert not g.has_edge("internet", "svc:worker")
    (lb,) = g.nodes["svc:worker"]["loopback_ports"]
    assert lb["host_ip"] == "127.0.0.1" and lb["port"] == 9000
    assert lb["evidence"]["snippet"] == '- "127.0.0.1:9000:9000"'


def test_internal_network_flag(tmp_path: Path):
    g = _shop_graph(tmp_path)
    assert g.nodes["net:backend_internal"]["internal"] is True
    assert g.nodes["net:default"]["internal"] is False
    assert g.has_edge("svc:worker", "net:backend_internal") and g.has_edge("net:backend_internal", "svc:worker")


def test_reachability_db_yes_worker_no(tmp_path: Path):
    g = _shop_graph(tmp_path)
    r = reachable(g)
    assert {"svc:db", "svc:api", "svc:nginx", "svc:redis"} <= r
    assert "svc:worker" not in r and "dep:pypi/pyyaml@5.3.1" not in r
    paths = attack_paths(g)
    db_paths = [p.nodes for p in paths if p.nodes[-1] == "svc:db"]
    assert ["internet", "svc:db"] in db_paths
    assert ["internet", "svc:nginx", "net:default", "svc:db"] in db_paths
    assert len(db_paths) <= 3
    assert [p.path_id for p in paths] == [f"P-{i:02d}" for i in range(1, len(paths) + 1)]
    assert not [p for p in paths if "svc:worker" in p.nodes]


def test_worker_becomes_reachable_if_internal_flag_removed():
    facts = [
        _f(FactKind.SERVICE, "svc:web", name="web"),
        _f(FactKind.SERVICE, "svc:worker", name="worker"),
        _f(FactKind.PORT_PUBLISHED, "svc:web", host_ip="0.0.0.0", host_port=80, container_port=80),
        _f(FactKind.SERVICE_NETWORK, "svc:web", network="back"),
        _f(FactKind.SERVICE_NETWORK, "svc:worker", network="back"),
    ]
    assert "svc:worker" in reachable(build_graph(facts))
    facts.append(_f(FactKind.NETWORK, "net:back", name="back", internal=True))
    assert "svc:worker" not in reachable(build_graph(facts))


def test_privileged_service_is_attack_target():
    facts = [
        _f(FactKind.SERVICE, "svc:agent", name="agent"),
        _f(FactKind.PORT_PUBLISHED, "svc:agent", host_ip="", host_port=8080, container_port=8080),
        _f(FactKind.VOLUME, "svc:agent", docker_sock=True, source="/var/run/docker.sock"),
    ]
    (p,) = attack_paths(build_graph(facts))
    assert p.nodes == ["internet", "svc:agent"] and p.target_type.value == "service"


def test_implicit_app_assumed_exposed(tmp_path: Path):
    (tmp_path / "app.py").write_text("@app.route('/admin')\ndef a():\n    pass\n", encoding="utf-8")
    g = build_graph(redact(discover(tmp_path)).facts)
    assert g.edges["internet", "svc:app"]["assumed"] is True
    assert "route:GET /admin" in reachable(g)


def test_is_public_bind():
    assert is_public_bind("0.0.0.0") and is_public_bind("") and is_public_bind("::") and is_public_bind("${IP}")
    assert not is_public_bind("127.0.0.1") and not is_public_bind("::1") and not is_public_bind("10.0.0.5")
    assert is_public_bind("8.8.8.8")


def test_path_explosion_bounded():
    g = nx.DiGraph()
    g.add_node("internet", type="internet", evidence=[])
    layers = [[f"svc:l{i}_{j}" for j in range(6)] for i in range(6)]
    for layer in layers:
        for n in layer:
            g.add_node(n, type="service", evidence=[])
    g.add_node("svc:db", type="datastore", evidence=[])
    for n in layers[0]:
        g.add_edge("internet", n)
    for a, b in zip(layers, layers[1:]):
        for u in a:
            for v in b:
                g.add_edge(u, v)
    for n in layers[-1]:
        g.add_edge(n, "svc:db")
    paths = attack_paths(g, max_len=10)
    assert len(paths) == 3 and all(len(p.nodes) == 8 for p in paths)


# ---------- GraphTools (step 12) ----------

from preaudit.graph import GraphTools  # noqa: E402


def _shop_tools(tmp_path: Path) -> GraphTools:
    root = make_shop(tmp_path)
    r = redact(discover(root))
    return GraphTools(build_graph(r.facts), r.files, r.facts)


def test_tools_search_config_finds_worker_loopback(tmp_path: Path):
    t = _shop_tools(tmp_path)
    (res,) = t.run([{"tool": "search_config", "arg": "127.0.0.1"}])
    assert res["result"] == [{"file": "docker-compose.yml", "line": 41, "snippet": '- "127.0.0.1:9000:9000"'}]


def test_tools_worker_defence_queries(tmp_path: Path):
    t = _shop_tools(tmp_path)
    out = t.run([
        {"tool": "find_paths", "arg": "svc:worker"},
        {"tool": "neighbors", "arg": "svc:worker", "edge_type": "SHARES_NET"},
        {"tool": "rm_rf", "arg": "/"},                      # unknown tool: ignored
        {"tool": "find_paths", "arg": "svc:db"},
        {"tool": "neighbors", "arg": ["svc:db", "SHARES_NET"]},
        {"tool": "search_config", "arg": "x"},              # 5th valid query: capped
    ])
    assert [o["tool"] for o in out] == ["find_paths", "neighbors", "find_paths", "neighbors"]
    assert out[0]["result"] == [] and out[0]["reachable_from_internet"] is False
    (n,) = out[1]["result"]
    assert n["node"] == "net:backend_internal" and n["internal"] is True and n["direction"] == "both"
    assert ["internet", "svc:db"] in [p["nodes"] for p in out[2]["result"]]
    assert out[3]["result"][0]["node"] == "net:default" and out[3]["result"][0]["internal"] is False


def test_tools_never_crash_and_policy_search(tmp_path: Path):
    t = _shop_tools(tmp_path)
    assert t.find_paths("svc:nope") == [] and t.neighbors("svc:nope") == [] and t.search_config("") == []
    assert t.run(None) == [] and t.run(["junk", {"tool": "neighbors"}])[0]["result"] == []
    chunk = Evidence(file="PSSI.md", line=12, snippet="Les sauvegardes sont chiffrées et testées chaque mois")
    t2 = GraphTools(nx.DiGraph(), {}, [], policy_chunks=[chunk])
    assert t2.search_policy("sauvegardes testées") == [chunk] and t2.search_policy("firewall") == []
