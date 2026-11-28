"""judge_candidate(): the council loop (modes: council | single).

Owner: Kallel. STUB — marks every candidate as not reviewed. Replace (TASKS.md §5.3 step 8).
"""
from preaudit.models import AuditContext, CandidateFinding, CouncilRecord


def judge_candidate(cand: CandidateFinding, ctx: AuditContext, mode: str = "council") -> CouncilRecord:
    return CouncilRecord(candidate=cand, reviewed_by_council=False, error="STUB: council not implemented")
