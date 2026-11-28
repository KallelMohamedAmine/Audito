"""Detectors D-PRIV-01..02: containers running as root / with host-level privileges (ANCS 8.2).

Owner: Swizzy (TASKS.md §4 step 14, ARCHITECTURE.md §9.5).
"""
from __future__ import annotations

from preaudit.detectors.base import Detector, facts_of, register, services
from preaudit.models import FactKind


@register
class RunsAsRoot(Detector):
    id, controls, band = "D-PRIV-01", ["8.2"], (40, 60)
    remediation = ("Add a non-root user in the Dockerfile (`RUN useradd -r app` + `USER app`) or set "
                   "`user: \"10001:10001\"` on the service.")

    def run(self, ctx):
        svcs = services(ctx)
        users = facts_of(ctx, FactKind.USER)
        subjects = sorted(set(svcs) | {u.subject for u in users if u.subject == "svc:app"})
        for s in subjects:
            compose_user = next((u for u in users if u.subject == s and u.attrs.get("source") == "compose"), None)
            df_user = next((u for u in users if u.subject == s and u.attrs.get("source") == "dockerfile"), None)
            if compose_user is not None:
                if not compose_user.attrs.get("root"):
                    continue
                evidence, why = [compose_user.evidence], f"user: {compose_user.attrs.get('user')}"
            elif df_user is not None:
                if not df_user.attrs.get("root"):
                    continue
                why = "Dockerfile has no USER" if not df_user.attrs.get("has_user") else f"USER {df_user.attrs.get('user')}"
                evidence = ([svcs[s].evidence] if s in svcs else []) + [df_user.evidence]
            elif s in svcs:
                why = "no `user:` and no Dockerfile USER (image default is root)"
                evidence = [svcs[s].evidence]
            else:
                continue
            yield self.make(ctx, s, f"Service {s[4:]} runs as root ({why})", evidence, "root")


@register
class HostPrivileges(Detector):
    id, controls, band = "D-PRIV-02", ["8.2"], (75, 90)
    remediation = ("Remove `privileged: true` / broad `cap_add`, and never mount `/var/run/docker.sock` "
                   "into an application container.")

    def run(self, ctx):
        for f in facts_of(ctx, FactKind.PRIVILEGED):
            reason = f.attrs.get("reason", "privileged")
            yield self.make(ctx, f.subject, f"Service {f.subject[4:]} has host-level privileges ({reason})",
                            [f.evidence], f"priv:{reason}")
        for f in facts_of(ctx, FactKind.VOLUME):
            if f.attrs.get("docker_sock"):
                yield self.make(ctx, f.subject, f"Service {f.subject[4:]} mounts the Docker socket (host takeover)",
                                [f.evidence], "docker.sock")
