"""Detectors D-NET-01..04: network exposure and segmentation (ANCS 8.20, 8.22, 8.24).

Owner: Swizzy (TASKS.md §4 step 14, ARCHITECTURE.md §9.5).
"""
from __future__ import annotations

from preaudit.detectors.base import (Detector, facts_of, is_app, is_datastore, is_proxy, register, services)
from preaudit.models import Evidence, FactKind


def _edge_ev(ctx, u: str, v: str) -> list[Evidence]:
    return [Evidence(**e) for e in ctx.graph.edges[u, v].get("evidence", [])]


def _exposed(ctx) -> set[str]:
    return {v for v in ctx.graph.successors("internet") if ctx.graph.edges["internet", v].get("type") == "EXPOSES"} \
        if "internet" in ctx.graph else set()


@register
class DbPortPublished(Detector):
    id, controls, band = "D-NET-01", ["8.20", "8.22"], (80, 95)
    remediation = ("Remove the public `ports:` mapping or bind it to 127.0.0.1; attach the database to an "
                   "internal network (`internal: true`) reachable only by the API.")

    def run(self, ctx):
        for n in sorted(_exposed(ctx)):
            if not is_datastore(ctx, n):
                continue
            e = ctx.graph.edges["internet", n]
            ports = sorted(str(p) for p in (e.get("ports") or [e.get("port")]))
            yield self.make(ctx, n, f"Database port published on all interfaces ({n[4:]}: {', '.join(ports)})",
                            _edge_ev(ctx, "internet", n), f"port:{','.join(ports)}")


@register
class DatastoreSharesNetWithExposed(Detector):
    id, controls, band = "D-NET-02", ["8.22"], (65, 80)
    remediation = ("Create a `backend_internal` network with `internal: true`; attach only the API and the "
                   "datastore to it, and keep internet-facing services on a separate front network.")

    def run(self, ctx):
        g, exposed = ctx.graph, _exposed(ctx)
        net_facts = facts_of(ctx, FactKind.SERVICE_NETWORK)
        for d in sorted(n for n in g if is_datastore(ctx, n)):
            shared: dict[str, list[str]] = {}
            for net in g.successors(d):
                nd = g.nodes[net]
                if nd.get("type") != "network" or nd.get("internal"):
                    continue
                peers = sorted(m for m in g.successors(net) if m in exposed and m != d)
                if peers:
                    shared[net] = peers
            if not shared:
                continue
            evidence: list[Evidence] = []
            for net, peers in sorted(shared.items()):
                name = net[4:]
                for subj in [d, *peers]:
                    evidence += [f.evidence for f in net_facts if f.subject == subj and f.attrs.get("network") == name]
            desc = "; ".join(f"network '{net[4:]}' with {', '.join(p[4:] for p in peers)}" for net, peers in shared.items())
            yield self.make(ctx, d, f"Datastore {d[4:]} shares {desc} (internet-exposed)", evidence,
                            "nets:" + ",".join(sorted(shared)))


@register
class PlainHttpNoRedirect(Detector):
    id, controls, band = "D-NET-03", ["8.20", "8.24"], (55, 70)
    remediation = ("Add a TLS server block (`listen 443 ssl;` + `ssl_certificate`) and make the port-80 block "
                   "`return 301 https://$host$request_uri;`.")

    def run(self, ctx):
        groups: dict[tuple[str, str], list] = {}
        for f in facts_of(ctx, FactKind.LISTEN):
            if f.attrs.get("ssl") or f.attrs.get("redirect_https") or f.attrs.get("port") is None:
                continue
            groups.setdefault((f.subject, f.evidence.file), []).append(f)
        for (subj, rel), listens in sorted(groups.items()):
            ports = sorted({str(f.attrs["port"]) for f in listens})
            has_tls = any(t.evidence.file == rel for t in facts_of(ctx, FactKind.TLS))
            title = (f"HTTP served in clear text on port {', '.join(ports)} without redirect to HTTPS"
                     + ("" if has_tls else " (no TLS server block)"))
            yield self.make(ctx, subj, title, [f.evidence for f in listens], f"{rel}:listen:{','.join(ports)}")


@register
class AppExposedBypassingProxy(Detector):
    id, controls, band = "D-NET-04", ["8.20"], (45, 60)
    remediation = "Expose only the reverse proxy; remove the app's `ports:` mapping and let the proxy route to it."

    def run(self, ctx):
        svcs = services(ctx)
        if not any(is_proxy(ctx, s) for s in svcs):
            return
        for n in sorted(_exposed(ctx)):
            if n in svcs and is_app(ctx, n) and not ctx.graph.nodes[n].get("implicit"):
                yield self.make(ctx, n, f"Application service {n[4:]} is exposed directly, bypassing the reverse proxy",
                                _edge_ev(ctx, "internet", n), "direct")
