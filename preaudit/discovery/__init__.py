"""Stage ①: walk the target and turn files into Facts.

Owner: Swizzy. STUB — replace with the real implementation (TASKS.md §4 step 15).
"""
from pathlib import Path

from preaudit.config import Settings
from preaudit.models import DiscoveryResult


def discover(root: Path | str, settings: Settings) -> DiscoveryResult:
    return DiscoveryResult(root=str(root), files=[], facts=[], raw_lines={},
                           warnings=["STUB: discovery not implemented yet"])
