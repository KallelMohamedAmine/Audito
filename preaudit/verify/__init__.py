"""Stage ⑧: citation checks + factor guardrails. Owner: Louay."""
from preaudit.verify.citations import check, normalize
from preaudit.verify.guardrails import criticality_of, domain_of, finding_from_candidate, risk_of, verdict_of, verify

__all__ = ["verify", "finding_from_candidate", "check", "normalize", "risk_of", "criticality_of", "verdict_of",
           "domain_of"]
