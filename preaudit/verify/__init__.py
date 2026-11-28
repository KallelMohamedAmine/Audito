"""Stage ⑧: citation checks + factor guardrails. Owner: Louay."""
from preaudit.verify.guardrails import finding_from_candidate, verify

__all__ = ["verify", "finding_from_candidate"]
