"""Checks on the committed ANCS knowledge base (kb/). Offline: no Ollama needed."""
import hashlib
import json
import re

import numpy as np
import pytest

from preaudit.config import KB_DIR, MVP_CONTROLS
from preaudit.models import ControlRecord

CONTROLS = json.loads((KB_DIR / "controls.json").read_text(encoding="utf-8"))
BY_ID = {r["id"]: r for r in CONTROLS}


def test_93_controls_with_official_domain_counts():
    assert len(CONTROLS) == 93
    counts = {d: sum(r["id"].startswith(d + ".") for r in CONTROLS) for d in "5678"}
    assert counts == {"5": 37, "6": 8, "7": 14, "8": 34}


def test_records_match_schema_and_are_complete():
    for r in CONTROLS:
        ControlRecord(**r)
        assert r["title"] and r["description"], r["id"]
        assert r["verifications"], f"{r['id']} has no verifications"


@pytest.mark.parametrize("cid", MVP_CONTROLS)
def test_mvp_controls_present_with_evidence_fields(cid):
    r = BY_ID[cid]
    assert r["domain"].startswith("8.")
    assert r["moyens"] and r["preuves"], cid


def test_8_22_content():
    r = BY_ID["8.22"]
    assert r["title"] == "Cloisonnement des réseaux"
    assert len(r["verifications"]) >= 3
    assert any("réseau public" in v for v in r["verifications"])


def test_no_broken_words_in_mvp_titles():
    for cid in MVP_CONTROLS:
        assert not re.search(r"\w{4,} (t|ts|nt|on|ment|es|ent)\b", BY_ID[cid]["title"]), BY_ID[cid]["title"]


def test_embeddings_align_with_controls():
    vectors = np.load(KB_DIR / "embeddings.npy")
    assert vectors.shape == (93, 1024)
    assert np.isfinite(vectors).all()


def test_manifest_hash_matches_controls():
    manifest = json.loads((KB_DIR / "manifest.json").read_text(encoding="utf-8"))
    sha = hashlib.sha256((KB_DIR / "controls.json").read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    assert manifest["controls_sha256"] == sha


def test_scales_maturity_0_to_5():
    scales = json.loads((KB_DIR / "scales.json").read_text(encoding="utf-8"))
    assert [k for k in ("0", "1", "2", "3", "4", "5", "N/A") if k in scales["maturity"]] == ["0", "1", "2", "3", "4", "5", "N/A"]
    assert scales["action_plan_fields"] == ["Projet", "Action", "Priorité", "Responsable", "Charge H/J", "Planification"]


def test_every_domain_has_its_full_name():
    names = {r["domain"] for r in CONTROLS}
    assert names == {
        "5. Contrôles de sécurité organisationnels",
        "6. Contrôles de sécurité applicables aux personnes",
        "7. Contrôles de sécurité physique",
        "8. Contrôles de sécurité technologiques",
    }
