"""docker-compose file -> Facts with exact line numbers (stage ①, discovery).

Reads the YAML *node tree* (yaml_lines) so every fact cites the line it came from.
Values are read as raw text: `8080:80` stays a string (PyYAML would turn `22:22` into 1342).

Facts: SERVICE, IMAGE, PORT_PUBLISHED, SERVICE_NETWORK, NETWORK, DEPENDS_ON, USER, PRIVILEGED,
VOLUME, ENV_VAR, DEBUG_FLAG, RESOURCE_LIMITS, RESTART_POLICY, HEALTHCHECK, LOGGING, BACKUP_JOB.
Subjects are `svc:<name>` (networks: `net:<name>`). Snippets are RAW here; stage ② redacts them.

Owner: Swizzy (TASKS.md §4 step 3).
"""
from __future__ import annotations

import re
from posixpath import dirname
from typing import Any

import yaml

from preaudit.discovery import yaml_lines as yl
from preaudit.discovery.common import fact, is_debug_setting, resolve_rel
from preaudit.models import Fact, FactKind

DATASTORE_WORDS = ("postgres", "mysql", "mariadb", "mongo", "redis", "elasticsearch", "memcached", "cassandra")
PROXY_WORDS = ("nginx", "traefik", "caddy", "haproxy", "envoy", "httpd", "apache")
BACKUP_WORDS = ("backup", "pg_dump", "pg_dumpall", "mysqldump", "mongodump", "restic", "borg", "duplicity", "velero")
ROOT_USERS = {"root", "0", "0:0", "root:root"}


# ---------- small value parsers (pure functions, unit-tested) ----------

def parse_image(ref: str) -> dict[str, Any]:
    """'redis' -> {name: redis, tag: latest, tag_explicit: False}; handles registry ports and digests."""
    ref = ref.strip()
    digest = None
    if "@" in ref:
        ref, digest = ref.split("@", 1)
    last = ref.rsplit("/", 1)[-1]
    if ":" in last:
        name, tag = ref.rsplit(":", 1)
        explicit = True
    else:
        name, tag, explicit = ref, "latest", False
    return {"name": name, "tag": tag, "tag_explicit": explicit, "digest": digest}


def _to_port(text: str | None) -> tuple[int | None, str | None]:
    """'5432' -> (5432, None); '8000-8010' -> (8000, '8000-8010'); '' / '${X}' -> (None, None)."""
    if not text:
        return None, None
    text = text.strip()
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", text)
    if not m:
        return None, None
    return int(m.group(1)), (text if m.group(2) else None)


def parse_port_short(raw: str) -> dict[str, Any]:
    """Short port syntax -> {host_ip, host_port, container_port, protocol}.

    "5432:5432" | "127.0.0.1:9000:9000" | "3000" | "127.0.0.1::80" | "[::1]:8080:80" | "53:53/udp"
    """
    spec = raw.strip().strip("'\"")
    protocol = "tcp"
    if "/" in spec:
        spec, protocol = spec.rsplit("/", 1)
    host_ip = "0.0.0.0"
    if spec.startswith("["):  # IPv6 host ip
        end = spec.find("]")
        host_ip, spec = spec[1:end], spec[end + 2:]
        parts = spec.split(":")
    else:
        parts = spec.split(":")
        if len(parts) >= 3:
            host_ip = ":".join(parts[:-2]) or "0.0.0.0"
            parts = parts[-2:]
    if len(parts) == 1:
        host_txt, cont_txt = None, parts[0]
    else:
        host_txt, cont_txt = parts[0], parts[1]
    host_port, host_range = _to_port(host_txt)
    container_port, _ = _to_port(cont_txt)
    out: dict[str, Any] = {"host_ip": host_ip, "host_port": host_port, "container_port": container_port,
                           "protocol": protocol, "raw": raw, "syntax": "short"}
    if host_range:
        out["host_port_range"] = host_range
    return out


def parse_volume_short(raw: str) -> dict[str, Any]:
    """"./nginx.conf:/etc/nginx/nginx.conf:ro" -> {source, target, mode, type}."""
    parts = raw.strip().strip("'\"").split(":")
    if len(parts) >= 2 and len(parts[0]) == 1 and parts[0].isalpha():  # Windows drive "C:\..."
        parts = [parts[0] + ":" + parts[1], *parts[2:]]
    if len(parts) == 1:
        return {"source": None, "target": parts[0], "mode": None, "type": "anonymous"}
    source, target = parts[0], parts[1]
    mode = parts[2] if len(parts) > 2 else None
    vtype = "bind" if source.startswith((".", "/", "~", "$")) or "\\" in source or ":" in source else "volume"
    return {"source": source, "target": target, "mode": mode, "type": vtype}


def _plain_str(node) -> str:
    value = yl.to_plain(node)
    if isinstance(value, list):
        return " ".join(str(v) for v in value)
    return "" if value is None else str(value)


# ---------- the parser ----------

def parse(rel: str, text: str, lines: list[str], warnings: list[str] | None = None) -> list[Fact]:
    """Parse one compose file. Never raises on bad input: problems go to `warnings`."""
    warnings = warnings if warnings is not None else []
    try:
        root = yl.load(text)
    except yaml.YAMLError as e:
        warnings.append(f"{rel}: invalid YAML, skipped ({e.__class__.__name__})")
        return []
    if not isinstance(root, yl.MappingNode):
        return []

    base = dirname(rel) or "."
    facts: list[Fact] = []

    def add(kind: FactKind, subject: str, lineno: int, **attrs: Any) -> None:
        facts.append(fact(kind, subject, rel, lines, lineno, compose_file=rel, **attrs))

    # top-level networks
    for key, node in yl.items(yl.get(root, "networks")):
        conf = yl.to_plain(node) or {}
        conf = conf if isinstance(conf, dict) else {}
        add(FactKind.NETWORK, f"net:{key.value}", yl.line(key), name=key.value,
            internal=bool(conf.get("internal", False)), external=bool(conf.get("external", False)),
            driver=conf.get("driver"))

    services = yl.get(root, "services")
    if services is None and yl.get(root, "version") is None:
        warnings.append(f"{rel}: no 'services:' key")
    for key, svc in yl.items(services):
        if isinstance(svc, yl.MappingNode):
            _parse_service(key.value, yl.line(key), svc, base, rel, add, warnings)
        else:
            add(FactKind.SERVICE, f"svc:{key.value}", yl.line(key), name=key.value, datastore=False, proxy=False,
                image=None, build_context=None, dockerfile=None, env_files=[])
    return facts


def _parse_service(name: str, svc_line: int, svc, base: str, rel: str, add, warnings: list[str]) -> None:
    subject = f"svc:{name}"

    # image
    image_node = yl.get(svc, "image")
    image_ref = yl.scalar(image_node)
    image = parse_image(image_ref) if image_ref else None
    if image:
        add(FactKind.IMAGE, subject, yl.line(image_node), source="compose", **image)

    # build context (links Dockerfile / deps / code to this service)
    build_context, dockerfile = None, None
    build = yl.get(svc, "build")
    if isinstance(build, yl.ScalarNode):
        build_context = resolve_rel(base, build.value)
    elif isinstance(build, yl.MappingNode):
        ctx = yl.scalar(yl.get(build, "context")) or "."
        build_context = resolve_rel(base, ctx)
        df = yl.scalar(yl.get(build, "dockerfile"))
        if df:
            dockerfile = resolve_rel(build_context, df)
    if build_context and not dockerfile:
        dockerfile = resolve_rel(build_context, "Dockerfile")

    # env_file
    env_files: list[str] = []
    env_node = yl.get(svc, "env_file")
    for item in ([env_node] if isinstance(env_node, yl.ScalarNode) else yl.seq(env_node)):
        path = yl.scalar(item) or yl.scalar(yl.get(item, "path"))
        if path:
            env_files.append(resolve_rel(base, path))

    image_name = (image["name"] if image else "").lower()
    datastore = any(w in image_name for w in DATASTORE_WORDS)
    proxy = any(w in image_name for w in PROXY_WORDS)
    network_mode = yl.scalar(yl.get(svc, "network_mode"))
    add(FactKind.SERVICE, subject, svc_line, name=name, datastore=datastore, proxy=proxy,
        image=image_ref, build_context=build_context, dockerfile=dockerfile, env_files=env_files,
        network_mode=network_mode)

    if yl.get(svc, "extends") is not None:
        warnings.append(f"{rel}: service '{name}' uses 'extends', which is not followed")

    # ports (expose: is NOT published to the host, so it is ignored on purpose)
    for item in yl.seq(yl.get(svc, "ports")):
        if isinstance(item, yl.ScalarNode):
            attrs = parse_port_short(item.value)
        elif isinstance(item, yl.MappingNode):
            conf = yl.to_plain(item) or {}
            host_port, host_range = _to_port(str(conf.get("published", "") or ""))
            container_port, _ = _to_port(str(conf.get("target", "") or ""))
            attrs = {"host_ip": str(conf.get("host_ip") or "0.0.0.0"), "host_port": host_port,
                     "container_port": container_port, "protocol": str(conf.get("protocol", "tcp")),
                     "raw": str(conf), "syntax": "long", "mode": conf.get("mode")}
            if host_range:
                attrs["host_port_range"] = host_range
        else:
            continue
        add(FactKind.PORT_PUBLISHED, subject, yl.line(item), **attrs)

    # networks
    nets = yl.get(svc, "networks")
    if network_mode:
        add(FactKind.SERVICE_NETWORK, subject, yl.line(yl.get(svc, "network_mode")),
            network=network_mode, implicit=False, network_mode=True)
    elif nets is None:
        add(FactKind.SERVICE_NETWORK, subject, svc_line, network="default", implicit=True)
    elif isinstance(nets, yl.SequenceNode):
        for item in yl.seq(nets):
            if yl.scalar(item):
                add(FactKind.SERVICE_NETWORK, subject, yl.line(item), network=item.value, implicit=False)
    else:
        for k, _ in yl.items(nets):
            add(FactKind.SERVICE_NETWORK, subject, yl.line(k), network=k.value, implicit=False)

    # depends_on (list or dict)
    deps = yl.get(svc, "depends_on")
    dep_items = [(i.value, yl.line(i)) for i in yl.seq(deps) if yl.scalar(i)] or \
                [(k.value, yl.line(k)) for k, _ in yl.items(deps)]
    for target, ln in dep_items:
        add(FactKind.DEPENDS_ON, subject, ln, target=f"svc:{target}")

    # user / privileged / capabilities
    user = yl.get(svc, "user")
    if yl.scalar(user) is not None:
        add(FactKind.USER, subject, yl.line(user), user=user.value, has_user=True,
            root=user.value.strip() in ROOT_USERS, source="compose")
    priv = yl.get(svc, "privileged")
    if yl.to_plain(priv) is True:
        add(FactKind.PRIVILEGED, subject, yl.line(priv), reason="privileged")
    for cap in yl.seq(yl.get(svc, "cap_add")):
        if (yl.scalar(cap) or "").upper() in {"ALL", "SYS_ADMIN"}:
            add(FactKind.PRIVILEGED, subject, yl.line(cap), reason=f"cap_add {cap.value}")

    # volumes
    for item in yl.seq(yl.get(svc, "volumes")):
        if isinstance(item, yl.ScalarNode):
            attrs = parse_volume_short(item.value)
        elif isinstance(item, yl.MappingNode):
            conf = yl.to_plain(item) or {}
            attrs = {"source": conf.get("source"), "target": conf.get("target"),
                     "mode": "ro" if conf.get("read_only") else None, "type": conf.get("type", "volume")}
        else:
            continue
        src = str(attrs.get("source") or "")
        attrs["docker_sock"] = "docker.sock" in src
        if attrs["type"] == "bind" and src.startswith("."):
            attrs["source_rel"] = resolve_rel(base, src)
        add(FactKind.VOLUME, subject, yl.line(item), **attrs)

    # environment (list "K=V" / "K", or dict)
    env = yl.get(svc, "environment")
    pairs: list[tuple[str, str | None, int]] = []
    for item in yl.seq(env):
        raw = yl.scalar(item)
        if raw is None:
            continue
        k, sep, v = raw.partition("=")
        pairs.append((k.strip(), v if sep else None, yl.line(item)))
    for k, v in yl.items(env):
        pairs.append((k.value, yl.scalar(v) if v.tag != "tag:yaml.org,2002:null" else None, yl.line(k)))
    for k, v, ln in pairs:
        add(FactKind.ENV_VAR, subject, ln, key=k, value=v, source="compose")
        if is_debug_setting(k, v):
            add(FactKind.DEBUG_FLAG, subject, ln, key=k, value=v, source="compose")

    # deploy.resources.limits / legacy limits
    limits = yl.get(svc, "deploy", "resources", "limits")
    if limits is not None:
        conf = yl.to_plain(limits) or {}
        add(FactKind.RESOURCE_LIMITS, subject, yl.line(yl.get_key(yl.get(svc, "deploy", "resources"), "limits")),
            cpus=conf.get("cpus") if isinstance(conf, dict) else None,
            memory=conf.get("memory") if isinstance(conf, dict) else None, source="deploy")
    for legacy in ("mem_limit", "cpus"):
        node = yl.get(svc, legacy)
        if node is not None:
            add(FactKind.RESOURCE_LIMITS, subject, yl.line(node), **{legacy: yl.scalar(node)}, source="legacy")

    # restart / healthcheck / logging
    restart = yl.get(svc, "restart")
    if yl.scalar(restart):
        add(FactKind.RESTART_POLICY, subject, yl.line(restart), policy=restart.value, source="compose")
    rp = yl.get(svc, "deploy", "restart_policy")
    if rp is not None:
        conf = yl.to_plain(rp) or {}
        add(FactKind.RESTART_POLICY, subject, yl.line(yl.get_key(yl.get(svc, "deploy"), "restart_policy")),
            policy=(conf.get("condition", "any") if isinstance(conf, dict) else "any"), source="deploy")
    hc_key = yl.get_key(svc, "healthcheck")
    if hc_key is not None:
        conf = yl.to_plain(yl.get(svc, "healthcheck")) or {}
        conf = conf if isinstance(conf, dict) else {}
        test = conf.get("test")
        disabled = bool(conf.get("disable")) or test == ["NONE"] or test == "NONE"
        add(FactKind.HEALTHCHECK, subject, yl.line(hc_key), disabled=disabled, source="compose")
    log_key = yl.get_key(svc, "logging")
    if log_key is not None:
        conf = yl.to_plain(yl.get(svc, "logging")) or {}
        driver = conf.get("driver") if isinstance(conf, dict) else None
        driver_node = yl.get(yl.get(svc, "logging"), "driver")
        add(FactKind.LOGGING, subject, yl.line(driver_node) if driver_node is not None else yl.line(log_key), driver=driver,
            configured=(driver or "json-file") != "none", source="compose")

    # backup job (a service that dumps / backs up data)
    command = _plain_str(yl.get(svc, "command")) + " " + _plain_str(yl.get(svc, "entrypoint"))
    haystack = f"{name} {image_ref or ''} {command}".lower()
    hit = next((w for w in BACKUP_WORDS if w in haystack), None)
    if hit:
        add(FactKind.BACKUP_JOB, subject, svc_line, how=hit, source="compose")
