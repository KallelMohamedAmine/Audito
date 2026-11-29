"""Tests for the outputs side (render/): the sample fixture, graph colours, dashboard, report."""
import json
import re
from pathlib import Path

import networkx as nx

from preaudit.config import MVP_CONTROLS, W_TABLE
from preaudit.models import AttackPath, Finding, NodeType, RunManifest, RunResult, ScoreBoard
from preaudit.render import graph_json, write_outputs
from preaudit.render.dashboard import render_dashboard

FIXTURE = Path(__file__).parent / "fixtures" / "outputs" / "sample_findings.json"


def load_sample() -> tuple[list[Finding], ScoreBoard]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return [Finding(**f) for f in data["findings"]], ScoreBoard(**data["scoreboard"])


def sample_graph() -> nx.DiGraph:
    """The souk-express shape from ARCHITECTURE §13.1 (hand-made until Swizzy's graph builder lands)."""
    g = nx.DiGraph()
    g.add_node("internet", type="internet")
    for n, t in [("port:80", "port"), ("svc:nginx", "service"), ("net:default", "network"), ("svc:api", "service"),
                 ("svc:db", "datastore"), ("port:5432", "port"), ("svc:redis", "datastore"),
                 ("net:backend_internal", "network"), ("svc:worker", "service")]:
        g.add_node(n, type=t)
    for a, b, t in [("internet", "port:80", "EXPOSES"), ("port:80", "svc:nginx", "ROUTES_TO"),
                    ("svc:nginx", "net:default", "SHARES_NET"), ("net:default", "svc:api", "SHARES_NET"),
                    ("net:default", "svc:db", "SHARES_NET"), ("internet", "port:5432", "EXPOSES"),
                    ("port:5432", "svc:db", "ROUTES_TO"), ("net:default", "svc:redis", "SHARES_NET"),
                    ("svc:api", "net:backend_internal", "SHARES_NET"), ("net:backend_internal", "svc:worker", "SHARES_NET")]:
        g.add_edge(a, b, type=t)
    return g


def sample_result() -> RunResult:
    findings, board = load_sample()
    g = sample_graph()
    paths = [AttackPath(path_id="P-01", nodes=["internet", "port:80", "svc:nginx", "net:default", "svc:db"],
                        target_type=NodeType.DATASTORE),
             AttackPath(path_id="P-02", nodes=["internet", "port:5432", "svc:db"], target_type=NodeType.DATASTORE)]
    manifest = RunManifest(run_id="2026-11-28T14-05-11_souk-express", product="Audito",
                           target_root="targets/souk-express", attested_by_user=True, profile="standard")
    return RunResult(manifest=manifest, findings=findings, scoreboard=board, graph=graph_json(g, findings),
                     attack_paths=paths)


def test_sample_findings_match_contract_and_formula():
    findings, board = load_sample()
    assert [f.verdict for f in findings] == ["CONFIRMED", "DISMISSED", "DOWNGRADED", "CONFIRMED"]
    assert [f.reviewed_by_council for f in findings] == [True, True, True, False]
    for f in findings:
        x = f.factors
        assert x.W == W_TABLE[f.ancs_control]
        assert f.risk_score == round(min(100, x.S * x.W * (1 - x.M) * x.C), 2)
    assert [f.risk_score for f in findings[:3]] == [100.0, 0.0, 33.6]  # FINAL_IDEA §6.2 worked examples
    assert len(board.coverage) == 93
    assert sum(v == "assessed_code" for v in board.coverage.values()) == len(MVP_CONTROLS)
    assert board.readiness_pct == round(13 / 14 * 100, 2)


def test_graph_colours_follow_worst_finding():
    nodes = {n["id"]: n for n in sample_result().graph["nodes"]}
    assert nodes["svc:db"]["color"] == "red" and nodes["svc:db"]["worst_finding"] == "F-001"
    assert nodes["svc:worker"]["color"] == "green"      # dismissed false positive stays green
    assert nodes["svc:api"]["color"] == "amber"         # downgraded logging finding
    assert nodes["svc:redis"]["color"] == "amber"       # Moyenne, not reviewed
    assert nodes["net:default"]["color"] == "green" and nodes["net:default"]["findings"] == []


def test_dashboard_is_self_contained_and_carries_the_story():
    html = render_dashboard(sample_result())
    assert "Cytoscape Consortium" in html                              # library inlined (offline)
    assert not re.search(r"<script[^>]+src=", html)                    # no CDN
    assert not re.search(r"<link[^>]+href=\"https?:", html)
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert {f["finding_id"] for f in data["findings"]} == {"F-001", "F-002", "F-003", "F-004"}
    assert data["findings"][0]["remediation"]["proposed_patch"].startswith("--- a/docker-compose.yml")
    assert "Audito does not replace the regulatory audit" in html       # English UI; the French watermark lives in the reports


def test_write_outputs_writes_every_file(tmp_path):
    write_outputs(sample_result(), tmp_path)
    for name in ("manifest.json", "findings.json", "graph.json", "dashboard.html"):
        assert (tmp_path / name).is_file(), name
    text = (tmp_path / "findings.json").read_text(encoding="utf-8")
    assert "Contrôles de sécurité technologiques" in text  # accents kept (ensure_ascii=False)


def test_reports_fr_en_and_pdf(tmp_path):
    import pymupdf

    write_outputs(sample_result(), tmp_path)
    fr = (tmp_path / "rapport_audito_ANCS.fr.md").read_text(encoding="utf-8")
    en = (tmp_path / "audito_report.en.md").read_text(encoding="utf-8")
    for heading in ("## 8. Synthèse", "## 9. Résultats par domaine", "## 10. Scénarios de risque",
                    "## 11. Plan d'action (Annexe 9)", "## Annexe 6"):
        assert heading in fr
    assert fr.count("**Fiche de vulnérabilité V-") == 3 and en.count("**Vulnerability sheet V-") == 3  # CONFIRMED + DOWNGRADED
    assert "9.3 Faux positifs écartés" in fr and "docker-compose.yml:44" in fr  # dismissed FP kept with its evidence
    assert "| V-01 | 8.22" in fr and "à désigner" in fr                        # action plan row
    assert "\n\n\n" not in fr                                                   # tables not broken by blank lines
    doc = pymupdf.open(tmp_path / "rapport_audito_ANCS.fr.pdf")
    assert doc.page_count >= 2
    for page in doc:
        assert "Pré-audit" in page.get_text()                                   # watermark on every page
    assert "Contrôles de sécurité technologiques" in "".join(p.get_text() for p in doc)  # accents survive
