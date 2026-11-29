"""Facts -> NetworkX audit graph (stage ③, ARCHITECTURE.md §9.3).

| Fact                                   | Graph effect                                                  |
|----------------------------------------|---------------------------------------------------------------|
| (always)                               | node `internet` (type internet)                               |
| SERVICE                                | `svc:x` type datastore / service (attrs image, proxy, ...)    |
| NETWORK / SERVICE_NETWORK              | `net:n` (attr internal) + `svc <-SHARES_NET-> net` both ways  |
| PORT_PUBLISHED on 0.0.0.0 / :: / unset | `internet -EXPOSES-> svc` (attrs port, ports, evidence)       |
| PORT_PUBLISHED on 127.0.0.1 / ::1      | **no edge**; recorded as node attr `loopback_ports`           |
| network_mode: host                     | `internet -EXPOSES-> svc` (every port is on the host)         |
| PROXY_PASS                             | `svc:proxy -ROUTES_TO-> svc:upstream`                         |
| DEPENDS_ON, ENV_VAR = service / DSN host | `svc:a -CONNECTS-> svc:b`                                   |
| DEPENDENCY                             | `svc -USES_LIB-> dep:<eco>/<name>@<version>`                  |
| SECRET                                 | `svc -READS_SECRET-> secret:<key>` (or `file:.env`)           |
| ROUTE                                  | `svc -HANDLED_BY-> route:<METHOD> <path>`                     |

Every node and edge carries `evidence` (list of Evidence dicts), so the graph is JSON-ready
(`nx.node_link_data`). With no compose file, an implicit `svc:app` is created and, if it has
HTTP routes, assumed internet-facing (`assumed=True` on the edge).

Owner: Swizzy (TASKS.md §4 step 10).
"""
from __future__ import annotations

import ipaddress
import re
from typing import Any

import networkx as nx

from preaudit.models import EdgeType, Evidence, Fact, FactKind, NodeType

MAX_EVIDENCE = 10
_URL_HOST = re.compile(r"://(?:[^@/\s]*@)?([A-Za-z0-9_.-]+)")


def dep_node_id(f: Fact) -> str:
    """Graph id of a DEPENDENCY fact: 'dep:pypi/flask@2.0.1' (or without '@' if no version)."""
    eco = str(f.attrs.get("ecosystem", "")).lower()
    name = f.attrs.get("name", f.subject.split("/", 1)[-1])
    version = f.attrs.get("version")
    return f"dep:{eco}/{name}@{version}" if version else f"dep:{eco}/{name}"


def is_public_bind(host_ip: str | None) -> bool:
    """True when a published port listens on all interfaces or a public address."""
    ip = (host_ip or "").strip().strip("[]")
    if ip in ("", "0.0.0.0", "::", "*") or ip.startswith("$"):
        return True  # unspecified, or set by a variable we cannot resolve: assume exposed
    if ip.lower() == "localhost":
        return False
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True
    return not (addr.is_loopback or addr.is_private or addr.is_link_local)


def _ev(f: Fact) -> dict[str, Any]:
    return f.evidence.model_dump()


class _Builder:
    def __init__(self) -> None:
        self.g = nx.DiGraph()
        self.node("internet", NodeType.INTERNET, label="Internet")

    def node(self, nid: str, ntype: NodeType, ev: Evidence | dict | None = None, **attrs: Any) -> None:
        if nid not in self.g:
            self.g.add_node(nid, type=ntype.value, label=nid.split(":", 1)[-1], evidence=[])
        data = self.g.nodes[nid]
        for k, v in attrs.items():
            if v is not None or k not in data:
                data[k] = v
        self._add_ev(data, ev)

    def edge(self, u: str, v: str, etype: EdgeType, ev: Evidence | dict | None = None, **attrs: Any) -> None:
        if u not in self.g or v not in self.g or u == v:
            return
        if self.g.has_edge(u, v):
            data = self.g.edges[u, v]
            if etype.value not in data["types"]:
                data["types"].append(etype.value)
        else:
            self.g.add_edge(u, v, type=etype.value, types=[etype.value], evidence=[])
            data = self.g.edges[u, v]
        for k, val in attrs.items():
            data.setdefault(k, val)
        self._add_ev(data, ev)

    @staticmethod
    def _add_ev(data: dict, ev: Evidence | dict | None) -> None:
        if ev is None:
            return
        d = ev.model_dump() if isinstance(ev, Evidence) else dict(ev)
        if d not in data["evidence"] and len(data["evidence"]) < MAX_EVIDENCE:
            data["evidence"].append(d)


def build_graph(facts: list[Fact]) -> nx.DiGraph:
    b = _Builder()
    of = lambda kind: [f for f in facts if f.kind == kind]  # noqa: E731

    # services
    for f in of(FactKind.SERVICE):
        b.node(f.subject, NodeType.DATASTORE if f.attrs.get("datastore") else NodeType.SERVICE, f.evidence,
               name=f.attrs.get("name"), image=f.attrs.get("image"), proxy=bool(f.attrs.get("proxy")),
               build_context=f.attrs.get("build_context"), compose_file=f.attrs.get("compose_file"))
    if any(f.attrs.get("implicit_app") for f in facts):
        b.node("svc:app", NodeType.SERVICE, name="app", implicit=True, proxy=False)
    services = {n for n, d in b.g.nodes(data=True) if d["type"] in ("service", "datastore")}
    names = {n[4:]: n for n in services}

    # proxies are also services that proxy_pass somewhere
    for f in of(FactKind.PROXY_PASS):
        if f.subject in b.g:
            b.g.nodes[f.subject]["proxy"] = True

    # privilege marks
    for f in of(FactKind.PRIVILEGED):
        if f.subject in b.g:
            b.g.nodes[f.subject]["privileged"] = True
            b._add_ev(b.g.nodes[f.subject], f.evidence)
    for f in of(FactKind.VOLUME):
        if f.attrs.get("docker_sock") and f.subject in b.g:
            b.g.nodes[f.subject]["privileged"] = True
            b.g.nodes[f.subject]["docker_sock"] = True

    # networks
    for f in of(FactKind.NETWORK):
        b.node(f.subject, NodeType.NETWORK, f.evidence, internal=bool(f.attrs.get("internal")),
               external=bool(f.attrs.get("external")))
    for f in of(FactKind.SERVICE_NETWORK):
        if f.subject not in b.g:
            continue
        net = str(f.attrs.get("network"))
        if f.attrs.get("network_mode"):
            if net == "host":
                b.g.nodes[f.subject]["network_mode"] = "host"
                b.edge("internet", f.subject, EdgeType.EXPOSES, f.evidence, port=None, ports=[], network_mode_host=True)
            elif net.startswith("service:") and f"svc:{net[8:]}" in b.g:
                b.edge(f.subject, f"svc:{net[8:]}", EdgeType.SHARES_NET, f.evidence)
                b.edge(f"svc:{net[8:]}", f.subject, EdgeType.SHARES_NET, f.evidence)
            continue
        nid = f"net:{net}"
        if nid not in b.g:
            b.node(nid, NodeType.NETWORK, internal=False, external=False)
        b._add_ev(b.g.nodes[nid], f.evidence)
        b.edge(f.subject, nid, EdgeType.SHARES_NET, f.evidence)
        b.edge(nid, f.subject, EdgeType.SHARES_NET, f.evidence)

    # published ports
    for f in of(FactKind.PORT_PUBLISHED):
        if f.subject not in b.g:
            continue
        port = f.attrs.get("host_port") or f.attrs.get("container_port")
        if is_public_bind(f.attrs.get("host_ip")):
            b.edge("internet", f.subject, EdgeType.EXPOSES, f.evidence, port=port, ports=[])
            ports = b.g.edges["internet", f.subject]["ports"]
            if port not in ports:
                ports.append(port)
        else:
            data = b.g.nodes[f.subject]
            data.setdefault("loopback_ports", [])
            data["loopback_ports"].append({"host_ip": f.attrs.get("host_ip"), "port": port, "evidence": _ev(f)})

    # routes (and the implicit web app's assumed exposure)
    for f in of(FactKind.ROUTE):
        b.node(f.subject, NodeType.ROUTE, f.evidence, method=f.attrs.get("method"), path=f.attrs.get("path"),
               has_auth=bool(f.attrs.get("has_auth")))
        for s in f.attrs.get("services", []) or []:
            b.edge(s, f.subject, EdgeType.HANDLED_BY, f.evidence)
            if b.g.nodes.get(s, {}).get("implicit"):
                b.edge("internet", s, EdgeType.EXPOSES, f.evidence, port=None, ports=[], assumed=True)

    # proxying and service-to-service connections
    for f in of(FactKind.PROXY_PASS):
        target = names.get(str(f.attrs.get("host")))
        if target and f.subject in b.g:
            b.edge(f.subject, target, EdgeType.ROUTES_TO, f.evidence, port=f.attrs.get("port"))
    for f in of(FactKind.DEPENDS_ON):
        b.edge(f.subject, str(f.attrs.get("target")), EdgeType.CONNECTS, f.evidence, via="depends_on")
    for f in of(FactKind.ENV_VAR):
        value = f.attrs.get("value")
        if not isinstance(value, str) or not value:
            continue
        hosts = {value.strip()} | {m.group(1) for m in _URL_HOST.finditer(value)}
        for h in hosts:
            if h in names:
                for s in ([f.subject] if f.subject.startswith("svc:") else []) + list(f.attrs.get("services", []) or []):
                    b.edge(s, names[h], EdgeType.CONNECTS, f.evidence, via=f"env {f.attrs.get('key')}")

    # libraries
    for f in of(FactKind.DEPENDENCY):
        nid = dep_node_id(f)
        b.node(nid, NodeType.DEPENDENCY, f.evidence, name=f.attrs.get("name"), version=f.attrs.get("version"),
               ecosystem=f.attrs.get("ecosystem"), pinned=bool(f.attrs.get("pinned")))
        for s in f.attrs.get("services", []) or []:
            b.edge(s, nid, EdgeType.USES_LIB, f.evidence)

    # secrets (location only, never values)
    for f in of(FactKind.SECRET):
        b.node(f.subject, NodeType.SECRET, f.evidence, secret_type=f.attrs.get("type"), key=f.attrs.get("key"))
        for s in f.attrs.get("services", []) or []:
            b.edge(s, f.subject, EdgeType.READS_SECRET, f.evidence)

    return b.g
