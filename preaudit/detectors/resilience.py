"""Detectors D-CAP-01, D-RED-01, D-BAK-01, D-LOG-01: capacity, redundancy, backup, logging
(ANCS 8.6, 8.14, 8.13, 8.15).

Scope per detector (ARCHITECTURE.md §9.5):
  * D-CAP-01 — every compose service without CPU/memory limits;
  * D-RED-01 — critical services (datastores + application services, i.e. not the reverse proxy)
    missing a restart policy and/or a healthcheck; one-shot batch jobs are skipped (a compose
    service that is itself a backup job, or one with `restart: "no"` whose name/image names a
    cron/migration/seed/snapshot job) — they run and exit, so restart/healthcheck do not apply;
  * D-BAK-01 — a datastore with a data volume when no backup job/service/script exists anywhere;
  * D-LOG-01 — application services with no logging configuration (compose driver absent/`none`
    and no logging setup in their code).

Owner: Swizzy (TASKS.md §4 step 14).
"""
from __future__ import annotations

from preaudit.detectors.base import Detector, facts_of, is_app, is_datastore, register, services
from preaudit.models import FactKind


def _for(ctx, kind: FactKind, svc: str) -> list:
    return [f for f in facts_of(ctx, kind) if f.subject == svc or svc in (f.attrs.get("services") or [])]


@register
class NoResourceLimits(Detector):
    id, controls, band = "D-CAP-01", ["8.6"], (25, 40)
    remediation = "Add `deploy.resources.limits` (`cpus`, `memory`) so one service cannot exhaust the host."

    def run(self, ctx):
        for s, f in sorted(services(ctx).items()):
            if not _for(ctx, FactKind.RESOURCE_LIMITS, s):
                yield self.make(ctx, s, f"Service {s[4:]} has no CPU/memory limits", [f.evidence], "limits")


ONESHOT_WORDS = ("cron", "migrat", "seed", "snapshot", "dump", "oneshot", "one-shot", "batch")


def is_oneshot_job(ctx, svc: str) -> bool:
    """A run-and-exit batch job (never a datastore): restart policies and healthchecks do not apply."""
    if is_datastore(ctx, svc):
        return False
    if any(b.subject == svc for b in facts_of(ctx, FactKind.BACKUP_JOB)):
        return True
    no_restart = any(str(r.attrs.get("policy")).strip().lower() in ("no", "false", "none")
                     for r in _for(ctx, FactKind.RESTART_POLICY, svc))
    if not no_restart:
        return False
    names = [svc[4:]] + [str(i.attrs.get("image") or i.attrs.get("name") or "") for i in facts_of(ctx, FactKind.IMAGE, svc)]
    return any(w in n.lower() for n in names for w in ONESHOT_WORDS)


@register
class NoRestartOrHealthcheck(Detector):
    id, controls, band = "D-RED-01", ["8.14"], (30, 45)
    remediation = "Add `restart: unless-stopped` and a `healthcheck:` so failures are detected and recovered."

    def run(self, ctx):
        for s, f in sorted(services(ctx).items()):
            if not (is_datastore(ctx, s) or is_app(ctx, s)) or is_oneshot_job(ctx, s):
                continue
            missing = []
            if not _for(ctx, FactKind.RESTART_POLICY, s):
                missing.append("restart policy")
            if not [h for h in _for(ctx, FactKind.HEALTHCHECK, s) if not h.attrs.get("disabled")]:
                missing.append("healthcheck")
            if missing:
                yield self.make(ctx, s, f"Critical service {s[4:]} has no {' and no '.join(missing)}",
                                [f.evidence], "missing:" + ",".join(missing))


@register
class NoBackup(Detector):
    id, controls, band = "D-BAK-01", ["8.13"], (50, 65)
    remediation = "Add a scheduled dump job (e.g. a `pg_dump` cron container) with an off-host copy, and test restores."

    def run(self, ctx):
        if facts_of(ctx, FactKind.BACKUP_JOB):
            return
        svcs = services(ctx)
        for s, f in sorted(svcs.items()):
            if not is_datastore(ctx, s):
                continue
            vols = [v for v in facts_of(ctx, FactKind.VOLUME, s) if v.attrs.get("type") in ("volume", "bind")]
            if vols:
                yield self.make(ctx, s, f"Datastore {s[4:]} keeps data in a volume but no backup job was found",
                                [v.evidence for v in vols] + [f.evidence], "backup")


@register
class NoLogging(Detector):
    id, controls, band = "D-LOG-01", ["8.15"], (35, 50)
    remediation = "Configure structured application logs and a persistent compose logging driver (not `none`)."

    def run(self, ctx):
        for s, f in sorted(services(ctx).items()):
            if not is_app(ctx, s):
                continue
            logs = _for(ctx, FactKind.LOGGING, s)
            if any(lg.attrs.get("configured") for lg in logs):
                continue
            disabled = [lg for lg in logs if not lg.attrs.get("configured")]
            title = (f"Logging disabled for {s[4:]} (driver: none)" if disabled
                     else f"No logging configuration for {s[4:]}")
            yield self.make(ctx, s, title, [lg.evidence for lg in disabled] or [f.evidence], "logging")
