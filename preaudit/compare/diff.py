"""Match findings across runs by fingerprint.

Owner: Louay. STUB. Replace (TASKS.md §6.3 step 10).
"""
from preaudit.models import CompareResult, RunResult


def compare_runs(a: RunResult, b: RunResult) -> CompareResult:
    return CompareResult(run_a=a.manifest.run_id, run_b=b.manifest.run_id,
                         readiness_a=a.scoreboard.readiness_pct, readiness_b=b.scoreboard.readiness_pct)
