"""Detectors D-CFG-01..02, D-ENV-01: debug in production, floating images, test data in prod (ANCS 8.9, 8.31).

Files whose name marks them as development/test/example config (`docker-compose.dev.yml`,
`.env.local`, `.env.example`) are not treated as production config.
Owner: Swizzy (TASKS.md §4 step 14, ARCHITECTURE.md §9.5).
"""
from __future__ import annotations

import re

from preaudit.detectors.base import Detector, facts_of, is_dev_file, owner, register, services
from preaudit.models import FactKind


@register
class DebugEnabled(Detector):
    id, controls, band = "D-CFG-01", ["8.9", "8.31"], (45, 65)
    remediation = "Disable debug in the production configuration (`FLASK_DEBUG=0`, `debug=False`, `NODE_ENV=production`)."

    def run(self, ctx):
        groups: dict[str, list] = {}
        for f in facts_of(ctx, FactKind.DEBUG_FLAG):
            if f.attrs.get("example") or is_dev_file(f.evidence.file):
                continue
            groups.setdefault(owner(f), []).append(f)
        for node, flags in sorted(groups.items()):
            keys = sorted({str(f.attrs.get("key")) for f in flags})
            yield self.make(ctx, node, f"Debug mode enabled for {node.split(':', 1)[-1]} ({', '.join(keys)})",
                            [f.evidence for f in flags], "debug:" + ",".join(keys))


@register
class FloatingImageTag(Detector):
    id, controls, band = "D-CFG-02", ["8.9"], (25, 35)
    remediation = "Pin the image to an explicit version (e.g. `redis:7.4.3`) or, better, a digest (`@sha256:…`)."

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.IMAGE):
            a = f.attrs
            if a.get("digest") or a.get("from_stage") or a.get("scratch") or a.get("final") is False:
                continue
            if a.get("tag") != "latest" or is_dev_file(f.evidence.file) or "$" in str(a.get("name", "")):
                continue
            how = "uses the floating `latest` tag" if a.get("tag_explicit") else "has no tag (defaults to `latest`)"
            yield self.make(ctx, owner(f), f"Image {a.get('name')} {how}", [f.evidence],
                            f"{f.evidence.file}|{a.get('name')}")


TEST_PATH = re.compile(r"(?i)(^|/)(fixtures?|seeds?|seed[-_]data|tests?|testdata|mocks?|samples?|demo[-_]data)(/|\.|$)")
TEST_ENV = re.compile(r"(?i)^(SEED|LOAD_FIXTURES|LOAD_TEST_DATA|FIXTURES?|TEST_USER|TEST_PASSWORD|DEMO_DATA)\w*$")


@register
class TestDataInProd(Detector):
    id, controls, band = "D-ENV-01", ["8.31"], (35, 50)
    remediation = "Keep fixtures/seed data and test credentials in a separate dev/test compose file, never in production."

    def run(self, ctx):
        hits: dict[str, list] = {}
        for f in facts_of(ctx, FactKind.VOLUME):
            src = str(f.attrs.get("source_rel") or f.attrs.get("source") or "")
            if src and TEST_PATH.search(src) and not is_dev_file(f.evidence.file):
                hits.setdefault(f.subject, []).append(f)
        for f in facts_of(ctx, FactKind.ENV_VAR):
            if f.attrs.get("source") == "compose" and TEST_ENV.match(str(f.attrs.get("key", ""))) \
                    and str(f.attrs.get("value", "")).lower() not in {"", "0", "false", "no", "none"} \
                    and not is_dev_file(f.evidence.file):
                hits.setdefault(f.subject, []).append(f)
        svcs = services(ctx)
        for s, src in svcs.items():
            for env_file in src.attrs.get("env_files") or []:
                if TEST_PATH.search(env_file) and not is_dev_file(src.evidence.file):
                    hits.setdefault(s, []).append(src)
        for s, facts in sorted(hits.items()):
            yield self.make(ctx, s, f"Production service {s[4:]} references test fixtures / seed data",
                            [f.evidence for f in facts], "testdata")
