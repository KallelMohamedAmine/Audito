"""Hardware + Ollama check, profile recommendation.

Owner: Kallel. STUB. Replace (TASKS.md §5.3 step 9).
"""
from preaudit.config import Settings
from preaudit.models import DoctorReport


def diagnose(settings: Settings | None = None) -> DoctorReport:
    return DoctorReport(notes=["STUB: doctor not implemented"])
