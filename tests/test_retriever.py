"""Retriever: exact-first, hybrid extras, role slicing. Offline (no embeddings call)."""
import pytest

from preaudit.config import KB_DIR
from preaudit.models import CandidateFinding, Evidence
from preaudit.rag.kb import KB
from preaudit.rag.retriever import Retriever, tokenize


@pytest.fixture(scope="module")
def retriever():
    return Retriever(KB.load(KB_DIR))


def cand(controls, title="Database port published on all interfaces", snippet='- "5432:5432"'):
    return CandidateFinding(candidate_id="C-0001", detector_id="D-NET-01", node_id="svc:db", title=title,
                            candidate_controls=controls, severity_band=(80, 95),
                            evidence=[Evidence(file="docker-compose.yml", line=31, snippet=snippet)],
                            reachable_from_internet=True, remediation_hint="Remove the public port mapping",
                            fingerprint="f")


def test_kb_loads_with_vectors():
    kb = KB.load(KB_DIR)
    assert len(kb) == 93 and kb.vectors.shape == (93, 1024) and kb.version


def test_exact_controls_always_first(retriever):
    ctx = retriever.context_for(cand(["8.20", "8.22"]), "auditor")
    assert [c.id for c in ctx.controls][:2] == ["8.20", "8.22"]


def test_unknown_control_ids_are_dropped(retriever):
    ctx = retriever.context_for(cand(["9.99", "8.22"]), "auditor")
    assert "9.99" not in [c.id for c in ctx.controls]


def test_role_slicing(retriever):
    c = cand(["8.22"])
    aud = retriever.context_for(c, "auditor").controls[0]
    dfd = retriever.context_for(c, "defender").controls[0]
    jdg = retriever.context_for(c, "judge")
    assert aud.verifications and aud.description and not aud.preuves and not aud.moyens
    assert dfd.moyens and dfd.preuves and not dfd.verifications
    assert jdg.controls[0].verifications and "maturity" in jdg.scales


def test_sources_list_sections(retriever):
    ctx = retriever.context_for(cand(["8.22"]), "auditor")
    assert {"control": "8.22", "section": "verifications"} in ctx.sources


def test_defender_gets_compensating_controls(retriever):
    ctx = retriever.context_for(cand(["8.22"]), "defender")
    assert any(s.get("section") == "compensating" for s in ctx.sources)


@pytest.mark.parametrize("query,expected", [
    ("SQL query built with an f-string from user input", "8.28"),
    ("container runs as root user", "8.2"),
    ("no backup of the database volume", "8.13"),
    ("postgres port 5432 published on 0.0.0.0 same network as nginx", "8.22"),
])
def test_bm25_glossary_finds_the_right_control(retriever, query, expected):
    assert expected in retriever.search(query, k=3)


def test_tokenize_folds_accents_and_expands():
    assert "securite" in tokenize("Sécurité")
    assert "sauvegarde" in tokenize("backup", expand=True)
