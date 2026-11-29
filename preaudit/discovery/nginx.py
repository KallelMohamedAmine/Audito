"""nginx config -> LISTEN / TLS / PROXY_PASS facts (stage ①, discovery).

Reads line by line, tracking `{ … }` blocks, so we know which `server {}` each
directive belongs to. Per server block:
  * `listen 80;` / `listen 443 ssl;`        -> LISTEN {port, ssl, redirect_https}
  * `ssl_certificate …;`                    -> TLS
  * `return 301 https://…` / `rewrite … https://` -> sets redirect_https=True on that block's LISTENs
  * `proxy_pass http://api:8000;`           -> PROXY_PASS {host, port} (upstream blocks resolved)

The subject is `svc:<the compose service that serves this file>`, default `svc:nginx`.
Owner: Swizzy (TASKS.md §4 step 4).
"""
from __future__ import annotations

import re
from typing import Any

from preaudit.discovery.common import fact
from preaudit.models import Fact, FactKind

_LISTEN = re.compile(r"^listen\s+([^;]+);")
_PROXY = re.compile(r"^(?:proxy_pass|fastcgi_pass|uwsgi_pass|grpc_pass)\s+([^;]+);")
_REDIRECT = re.compile(r"^(?:return\s+30[1278]\s+https://|rewrite\s+\S+\s+https://)")
_UPSTREAM_SERVER = re.compile(r"^server\s+([^\s;]+)")


def _strip_comment(line: str) -> str:
    return line.split("#", 1)[0].strip()


def _parse_listen(arg: str) -> dict[str, Any]:
    tokens = arg.split()
    addr = tokens[0] if tokens else ""
    port: int | None = None
    host = None
    if addr.startswith("unix:"):
        host = addr
    else:
        m = re.fullmatch(r"(?:\[([^\]]+)\]:|([^:\[\]]+):)?(\d+)", addr)
        if m:
            host = m.group(1) or m.group(2)
            port = int(m.group(3))
        elif addr.isdigit():
            port = int(addr)
        else:  # "localhost" / "*" without port means port 80
            host, port = addr, 80
    return {"port": port, "host": host, "ssl": "ssl" in tokens[1:] or "quic" in tokens[1:],
            "http2": "http2" in tokens[1:]}


def _parse_upstream(target: str) -> dict[str, Any]:
    m = re.match(r"^(?:(\w+)://)?(?:unix:)?([^:/\s]+)(?::(\d+))?", target.strip())
    if not m:
        return {"scheme": None, "host": target.strip(), "port": None}
    return {"scheme": m.group(1), "host": m.group(2), "port": int(m.group(3)) if m.group(3) else None}


def parse(rel: str, text: str, lines: list[str], subject: str = "svc:nginx",
          warnings: list[str] | None = None) -> list[Fact]:
    facts: list[Fact] = []
    stack: list[str] = []            # block kinds: "http", "server", "location", "upstream:<name>", ...
    server_idx = -1
    server_listens: dict[int, list[Fact]] = {}
    server_redirect: dict[int, bool] = {}
    upstreams: dict[str, list[tuple[dict[str, Any], int]]] = {}
    pending_proxies: list[tuple[dict[str, Any], int, int]] = []   # (target, lineno, server_idx)

    for lineno, raw in enumerate(lines, start=1):
        line = _strip_comment(raw)
        if not line:
            continue
        # directives and block openings/closings may share a line ("location / { proxy_pass x; }")
        for chunk in re.split(r"(?<=[{};])", line):
            chunk = chunk.strip()
            if not chunk:
                continue
            if chunk.endswith("{"):
                head = chunk[:-1].strip().split()
                kind = head[0] if head else ""
                if kind == "server":
                    server_idx += 1
                    server_listens[server_idx] = []
                    server_redirect[server_idx] = False
                    stack.append("server")
                elif kind == "upstream" and len(head) > 1:
                    stack.append(f"upstream:{head[1]}")
                    upstreams.setdefault(head[1], [])
                else:
                    stack.append(kind)
                continue
            if chunk == "}":
                if stack:
                    stack.pop()
                continue
            in_server = "server" in stack
            current_upstream = next((s.split(":", 1)[1] for s in reversed(stack) if s.startswith("upstream:")), None)
            if current_upstream:
                m = _UPSTREAM_SERVER.match(chunk)
                if m:
                    upstreams[current_upstream].append((_parse_upstream(m.group(1)), lineno))
                continue
            if not in_server:
                continue
            if m := _LISTEN.match(chunk):
                f = fact(FactKind.LISTEN, subject, rel, lines, lineno, server_index=server_idx,
                         redirect_https=False, **_parse_listen(m.group(1)))
                facts.append(f)
                server_listens[server_idx].append(f)
            elif chunk.startswith("ssl_certificate ") or chunk.startswith("ssl_certificate\t"):
                facts.append(fact(FactKind.TLS, subject, rel, lines, lineno, server_index=server_idx))
            elif _REDIRECT.match(chunk):
                server_redirect[server_idx] = True
            elif m := _PROXY.match(chunk):
                pending_proxies.append((_parse_upstream(m.group(1)), lineno, server_idx))

    for idx, redirect in server_redirect.items():
        if redirect:
            for f in server_listens[idx]:
                f.attrs["redirect_https"] = True

    for target, lineno, idx in pending_proxies:
        members = upstreams.get(target["host"] or "")
        if members:
            for member, _ in members:
                facts.append(fact(FactKind.PROXY_PASS, subject, rel, lines, lineno, server_index=idx,
                                  host=member["host"], port=member["port"], scheme=target["scheme"],
                                  via_upstream=target["host"]))
        else:
            facts.append(fact(FactKind.PROXY_PASS, subject, rel, lines, lineno, server_index=idx,
                              host=target["host"], port=target["port"], scheme=target["scheme"]))
    return facts
