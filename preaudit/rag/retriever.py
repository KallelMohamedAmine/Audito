"""Exact + BM25 + embedding retrieval, role-sliced.

Owner: Kallel. STUB — returns exact control records only. Replace (TASKS.md §5.3 step 3).
"""
from preaudit.models import CandidateFinding, RetrievedContext
from preaudit.rag.kb import KB


class Retriever:
    def __init__(self, kb: KB, embed_fn=None):
        self.kb, self.embed_fn = kb, embed_fn

    def context_for(self, cand: CandidateFinding, role: str) -> RetrievedContext:
        controls = [self.kb.controls[c] for c in cand.candidate_controls if c in self.kb.controls]
        return RetrievedContext(role=role, controls=controls,
                                sources=[{"control": c.id, "section": "description"} for c in controls])
