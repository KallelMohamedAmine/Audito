"""Hybrid retrieval over the ANCS KB, sliced per council role.

Owner: Kallel (TASKS.md §5.3 step 3, ARCHITECTURE.md §9.6).

1. Exact: the candidate's own control ids (from the detector) are ALWAYS included.
2. Hybrid extras: BM25 (with an EN->FR security glossary) + bge-m3 cosine, fused with
   Reciprocal Rank Fusion; at most `extra_k` extra technological (8.x) controls.
3. Role slicing: each role sees only the fields it needs, within a character budget.

Measured on our KB (28/11): embeddings alone mis-rank code-style queries
("SQL f-string" -> 5.13), which is why exact lookup comes first.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence

import numpy as np
from rank_bm25 import BM25Okapi

from preaudit.models import CandidateFinding, ControlRecord, Evidence, RetrievedContext
from preaudit.rag.kb import KB

EmbedFn = Callable[[list[str]], np.ndarray]

# English code/infra words -> French words used in the Référentiel (our glossary).
GLOSSARY: dict[str, str] = {
    "backup": "sauvegarde copies", "dump": "sauvegarde", "restore": "sauvegarde restauration",
    "log": "journalisation journaux", "logging": "journalisation journaux", "logs": "journaux",
    "password": "mot passe authentification", "auth": "authentification", "login": "authentification connexion",
    "authentication": "authentification", "jwt": "authentification", "session": "authentification",
    "md5": "cryptographie", "sha1": "cryptographie", "hash": "cryptographie", "bcrypt": "cryptographie",
    "tls": "cryptographie chiffrement", "ssl": "cryptographie chiffrement", "https": "cryptographie chiffrement",
    "http": "réseaux chiffrement", "encryption": "chiffrement cryptographie",
    "port": "réseaux", "network": "réseaux", "networks": "réseaux", "firewall": "réseaux filtrage",
    "exposed": "réseaux public", "public": "public", "internet": "réseau public", "segmentation": "cloisonnement",
    "internal": "cloisonnement domaines", "database": "informations", "db": "informations",
    "root": "privilégiés", "privileged": "privilégiés", "admin": "privilégiés administrateur", "sudo": "privilégiés",
    "secret": "fuite données", "secrets": "fuite données", "token": "fuite authentification", "key": "clés",
    "leak": "fuite", "env": "configuration", "debug": "configuration", "config": "configuration",
    "configuration": "configuration", "latest": "configuration", "default": "configuration",
    "sql": "codage sécurisé", "injection": "codage sécurisé", "eval": "codage sécurisé",
    "pickle": "codage sécurisé", "deserialization": "codage sécurisé", "code": "codage",
    "cve": "vulnérabilités techniques", "vulnerability": "vulnérabilités techniques",
    "dependency": "vulnérabilités techniques", "outdated": "vulnérabilités correctifs", "patch": "correctifs",
    "limits": "dimensionnement ressources", "memory": "dimensionnement ressources", "cpu": "dimensionnement ressources",
    "scaling": "dimensionnement", "capacity": "dimensionnement",
    "redundancy": "redondance disponibilité", "healthcheck": "redondance disponibilité",
    "restart": "redondance disponibilité", "replica": "redondance",
    "test": "environnements test", "dev": "environnements développement", "staging": "environnements",
    "production": "opérationnels environnements",
}
STOPWORDS = set(
    "le la les de des du un une et ou en au aux a à l d s si sont est doit doivent pour par sur dans avec "
    "que qui ce ces cette son sa ses leur leurs ne pas the of and or to in on for with is are be by".split()
)
ROLE_FIELDS: dict[str, tuple[str, ...]] = {
    "auditor": ("description", "verifications"),
    "defender": ("moyens", "preuves"),
    "judge": ("verifications",),
}
ROLE_BUDGET_CHARS = {"auditor": 4800, "defender": 6000, "judge": 6000}


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokenize(text: str, expand: bool = False) -> list[str]:
    tokens = [t for t in re.findall(r"[a-z0-9]+", _fold(text)) if t not in STOPWORDS and len(t) > 1]
    if expand:
        extra: list[str] = []
        for t in tokens:
            if t in GLOSSARY:
                extra.extend(tokenize(GLOSSARY[t]))
        tokens += extra
    return tokens


def ollama_embedder(host: str = "http://127.0.0.1:11434", model: str = "bge-m3") -> EmbedFn:
    from ollama import Client

    client = Client(host=host)

    def embed(texts: list[str]) -> np.ndarray:
        return np.array(client.embed(model=model, input=texts).embeddings, dtype="float32")

    return embed


class Retriever:
    def __init__(self, kb: KB, embed_fn: EmbedFn | None = None, extra_k: int = 1,
                 policy_chunks: Sequence[Evidence] = ()):
        self.kb = kb
        self.embed_fn = embed_fn
        self.extra_k = extra_k
        self.policy_chunks = list(policy_chunks)
        self._ids = kb.ids
        corpus = [tokenize(self._doc_text(kb.controls[i])) for i in self._ids]
        self._bm25 = BM25Okapi(corpus) if corpus else None
        self._policy_bm25 = BM25Okapi([tokenize(e.snippet) for e in self.policy_chunks]) if self.policy_chunks else None
        self._vectors = None
        if kb.vectors is not None:
            v = kb.vectors
            self._vectors = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        self._embed_cache: dict[str, np.ndarray | None] = {}
        self.compensating = [
            (c.id, s) for c in kb.controls.values()
            for s in c.verifications + c.moyens if "compensat" in s.lower()
        ]

    # ---------- public ----------
    def context_for(self, cand: CandidateFinding, role: str) -> RetrievedContext:
        exact = [c for c in cand.candidate_controls if c in self.kb]
        extras = [c for c in self.search(self.query_for(cand), k=self.extra_k + len(exact)) if c not in exact]
        ids = exact + extras[: self.extra_k]
        controls, sources = self._slice(ids, role)
        ctx = RetrievedContext(role=role, controls=controls, sources=sources)
        if role == "judge":
            ctx.scales = {k: self.kb.scales.get(k) for k in ("maturity", "criticality") if k in self.kb.scales}
        if role == "defender":
            ctx.policy_chunks = self.search_policy(self.query_for(cand))
            for cid, text in self.compensating:
                ctx.sources.append({"control": cid, "section": "compensating", "text": text})
        return ctx

    def query_for(self, cand: CandidateFinding) -> str:
        snippets = " ".join(e.snippet for e in cand.evidence[:3])
        return f"{cand.title} {snippets} {cand.remediation_hint}"

    def search(self, query: str, k: int = 5, domain: str = "8") -> list[str]:
        """Hybrid BM25 + cosine with Reciprocal Rank Fusion, restricted to one domain."""
        if not self._ids:
            return []
        rankings: list[list[str]] = []
        if self._bm25 is not None:
            scores = self._bm25.get_scores(tokenize(query, expand=True))
            rankings.append([self._ids[i] for i in np.argsort(-scores)[:10] if scores[i] > 0])
        qv = self._embed(query)
        if qv is not None and self._vectors is not None:
            sims = self._vectors @ qv
            rankings.append([self._ids[i] for i in np.argsort(-sims)[:10]])
        fused: dict[str, float] = {}
        for ranking in rankings:
            for rank, cid in enumerate(ranking):
                fused[cid] = fused.get(cid, 0.0) + 1.0 / (60 + rank)
        ordered = sorted(fused, key=fused.get, reverse=True)
        return [c for c in ordered if c.startswith(domain + ".")][:k]

    def search_policy(self, query: str, k: int = 3) -> list[Evidence]:
        if not self._policy_bm25:
            return []
        scores = self._policy_bm25.get_scores(tokenize(query, expand=True))
        return [self.policy_chunks[i] for i in np.argsort(-scores)[:k] if scores[i] > 0]

    # ---------- internals ----------
    @staticmethod
    def _doc_text(c: ControlRecord) -> str:
        return " ".join([c.id, c.title, c.description, *c.verifications, *c.moyens])

    def _embed(self, query: str) -> np.ndarray | None:
        if self.embed_fn is None:
            return None
        if query not in self._embed_cache:
            try:
                v = np.asarray(self.embed_fn([query])[0], dtype="float32")
                self._embed_cache[query] = v / max(float(np.linalg.norm(v)), 1e-9)
            except Exception:  # Ollama down: BM25 + exact lookup still work
                self._embed_cache[query] = None
        return self._embed_cache[query]

    def _slice(self, ids: list[str], role: str) -> tuple[list[ControlRecord], list[dict]]:
        fields = ROLE_FIELDS.get(role, ("description", "verifications"))
        budget = ROLE_BUDGET_CHARS.get(role, 5000)
        out: list[ControlRecord] = []
        sources: list[dict] = []
        for cid in ids:
            c = self.kb.controls[cid]
            data = {"id": c.id, "title": c.title, "domain": c.domain, "description": "",
                    "verifications": [], "moyens": [], "preuves": [], "source_pages": c.source_pages}
            used = len(c.title) + 20
            for f in fields:
                value = getattr(c, f)
                if isinstance(value, str):
                    take = value[: max(budget - used, 0)]
                    data[f] = take
                    used += len(take)
                else:
                    kept = []
                    for item in value:
                        if used + len(item) > budget:
                            break
                        kept.append(item)
                        used += len(item)
                    data[f] = kept
                if data[f]:
                    sources.append({"control": cid, "section": f})
            budget = max(budget - used, 0)
            if any(data[f] for f in fields):
                out.append(ControlRecord(**data))
            if budget <= 0:
                break
        return out, sources
