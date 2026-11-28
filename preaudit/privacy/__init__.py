"""Stage ②: redact secret values before anything reaches a model. Owner: Swizzy.

See `redactor.redact` (TASKS.md §4 step 9).
"""
from preaudit.privacy.redactor import redact

__all__ = ["redact"]
