"""OSV.dev batch lookup with a 24 h cache.

Owner: Swizzy. STUB — no lookups. Replace (TASKS.md §4 step 13).
"""
from preaudit.models import Fact


def lookup_vulns(deps: list[Fact], offline: bool = False) -> dict[str, list[dict]]:
    return {}
