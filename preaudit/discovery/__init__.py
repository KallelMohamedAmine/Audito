"""Stage ①: walk the target and turn files into Facts with exact file:line evidence.

`discover(root, settings)` = walker -> classify -> parser per file type -> facts + raw_lines + warnings.

Linking files to compose services (so later stages know *whose* code/config it is):
  * Dockerfile      -> the service whose `build:` points at it;
  * nginx config    -> the service that mounts it as a volume (default `svc:nginx`);
  * `.env` files    -> services listing it in `env_file:`, or using `${KEY}` from it;
  * code & manifests-> the service whose build context contains the file (deepest wins).
Every non-compose fact gets `attrs["services"]` (list of owning `svc:` ids). With no compose
file at all, everything belongs to one implicit service `svc:app` (`attrs["implicit_app"]=True`).

The target is only READ: nothing is imported, executed or written. Raw text is returned in
`raw_lines` and must be dropped by the redactor (stage ②) right after.
Owner: Swizzy (TASKS.md §4 step 15).
"""
from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from preaudit.config import Settings
from preaudit.discovery import compose, deps_js, deps_py, dockerfile, envfile, js_source, nginx, py_source
from preaudit.discovery.common import fact, is_under, read_text, rel_posix, split_lines
from preaudit.discovery.walker import classify, walk
from preaudit.models import DiscoveryResult, Fact, FactKind

__all__ = ["discover"]

MAX_FILES = 5000
TEXT_EXTS = {".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".json", ".sh", ".bash", ".properties",
             ".xml", ".tf", ".service", ".cron", ".txt", ".sql", ".pem", ".key", ".env"}
TEXT_NAMES = {"makefile", "procfile", "crontab", "jenkinsfile"}
LOCK_FILES = {
    "PyPI": ("poetry.lock", "Pipfile.lock", "uv.lock", "pdm.lock", "requirements.lock"),
    "npm": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "npm-shrinkwrap.json"),
}
_BACKUP = re.compile(r"\b(pg_dump(?:all)?|mysqldump|mongodump|restic|borg\s+create|duplicity|velero\s+backup)\b")

Parser = Callable[..., list[Fact]]
PARSERS: dict[str, Parser] = {
    "dockerfile": dockerfile.parse, "env": envfile.parse, "req_py": deps_py.parse,
    "pyproject": deps_py.parse_pyproject, "package_json": deps_js.parse, "nginx": nginx.parse,
    "py": py_source.parse, "js": js_source.parse,
}


def _wants_text(rel: str, kind: str | None) -> bool:
    if kind:
        return True
    name = rel.rsplit("/", 1)[-1].lower()
    return name in TEXT_NAMES or Path(name).suffix in TEXT_EXTS


def _owners(rel: str, kind: str, services: dict[str, dict], compose_facts: list[Fact],
            env_keys: list[str]) -> list[str]:
    """Which compose services does this file belong to?"""
    if kind == "dockerfile":
        hit = [n for n, a in services.items() if a.get("dockerfile") == rel]
        if hit:
            return hit
    if kind == "nginx":
        hit = [f.subject[4:] for f in compose_facts if f.kind == FactKind.VOLUME
               and f.attrs.get("source_rel") and (f.attrs["source_rel"] == rel or is_under(rel, f.attrs["source_rel"]))]
        if hit:
            return sorted(set(hit))
        proxies = [n for n, a in services.items() if a.get("proxy")]
        if len(proxies) == 1:
            return proxies
    if kind == "env":
        hit = [n for n, a in services.items() if rel in (a.get("env_files") or [])]
        for f in compose_facts:  # compose `${KEY}` substitution from a .env next to the compose file
            if f.kind == FactKind.ENV_VAR and isinstance(f.attrs.get("value"), str):
                if any(re.search(r"\$\{?" + re.escape(k) + r"\b", f.attrs["value"]) for k in env_keys):
                    hit.append(f.subject[4:])
        if hit:
            return sorted(set(hit))
    # build context containing the file: the deepest context wins
    best, depth = [], -1
    for n, a in services.items():
        ctx = a.get("build_context")
        if ctx and is_under(rel, ctx):
            d = 0 if ctx == "." else ctx.count("/") + 1
            if d > depth:
                best, depth = [n], d
            elif d == depth:
                best.append(n)
    return best


def discover(root: Path | str, settings: Settings | None = None) -> DiscoveryResult:
    root_path = Path(root)
    warnings: list[str] = []
    paths = walk(root_path, max_files=MAX_FILES)
    if len(paths) >= MAX_FILES:
        warnings.append(f"file limit reached ({MAX_FILES}); the rest of the repository was not scanned")

    rels: list[str] = []
    raw_lines: dict[str, list[str]] = {}
    texts: dict[str, str] = {}
    kinds: dict[str, str | None] = {}
    for p in paths:
        rel = rel_posix(p, root_path)
        rels.append(rel)
        kind = classify(rel)
        kinds[rel] = kind
        if _wants_text(rel, kind):
            try:
                text = read_text(p)
            except OSError as e:
                warnings.append(f"{rel}: unreadable ({e.__class__.__name__})")
                continue
            texts[rel] = text
            raw_lines[rel] = split_lines(text)

    facts: list[Fact] = []

    # 1. compose files first: they define the services everything else attaches to
    compose_facts: list[Fact] = []
    for rel in rels:
        if kinds[rel] == "compose" and rel in texts:
            compose_facts.extend(compose.parse(rel, texts[rel], raw_lines[rel], warnings))
    facts.extend(compose_facts)
    services: dict[str, dict] = {}
    for f in compose_facts:
        if f.kind == FactKind.SERVICE:
            services.setdefault(f.attrs["name"], f.attrs)
    implicit_app = not services

    # 2. every other parsed file, linked to its owning service(s)
    for rel in rels:
        kind = kinds[rel]
        if rel not in texts or kind in (None, "compose"):
            continue
        env_keys: list[str] = []
        if kind == "env":
            env_keys = [m.group(1) for ln in raw_lines[rel] if (m := re.match(r"\s*(?:export\s+)?(\w+)\s*=", ln))]
        owners = ["app"] if implicit_app else _owners(rel, kind, services, compose_facts, env_keys)
        subject = f"svc:{owners[0]}" if owners else None
        if kind == "nginx" and not subject:
            subject = "svc:nginx"
        try:
            kw = {"subject": subject} if subject else {}
            new = PARSERS[kind](rel, texts[rel], raw_lines[rel], warnings=warnings, **kw)
        except Exception as e:  # a parser bug must never stop the audit
            warnings.append(f"{rel}: {kind} parser failed ({e.__class__.__name__}: {e})")
            continue
        for f in new:
            f.attrs["services"] = [f"svc:{o}" for o in owners]
            if implicit_app:
                f.attrs["implicit_app"] = True
            if f.kind == FactKind.DEPENDENCY:
                folder = root_path / (rel.rsplit("/", 1)[0] if "/" in rel else "")
                f.attrs["locked"] = any((folder / lock).exists() for lock in LOCK_FILES.get(f.attrs["ecosystem"], ()))
        facts.extend(new)

    # 3. backup jobs in scripts / crontabs / CI files (compose backup services are found by compose.py)
    for rel in rels:
        if rel not in texts or kinds[rel] in ("py", "js", "compose"):
            continue
        for lineno, line in enumerate(raw_lines[rel], start=1):
            if m := _BACKUP.search(line):
                owners = ["app"] if implicit_app else _owners(rel, "other", services, compose_facts, [])
                facts.append(fact(FactKind.BACKUP_JOB, f"svc:{owners[0]}" if owners else f"file:{rel}", rel,
                                  raw_lines[rel], lineno, how=m.group(1).split()[0], source="script",
                                  services=[f"svc:{o}" for o in owners]))
                break

    if not any(kinds.values()):
        warnings.append(f"No supported files found in {root_path}: readiness is not meaningful for this run")
    return DiscoveryResult(root=str(root_path), files=rels, facts=facts, raw_lines=raw_lines, warnings=warnings)
