"""Stage ②: redact secret values before anything reaches a model.

Owner: Swizzy. STUB — returns text unredacted. Replace (TASKS.md §4 step 9).
"""
from preaudit.models import DiscoveryResult, RedactionResult


def redact(discovery: DiscoveryResult) -> RedactionResult:
    return RedactionResult(files=dict(discovery.raw_lines), facts=list(discovery.facts), secrets_found=0)
