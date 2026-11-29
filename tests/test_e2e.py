"""Check Souk Express evidence and run Audit Blanc end to end as stages land."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from shutil import copytree

import pytest
import yaml

from preaudit.config import Settings
from preaudit.detectors import REGISTRY
from preaudit.discovery import discover
from preaudit.llm import client
from preaudit.models import Evidence, FactKind, Factors, Finding, Remediation, RunResult
from preaudit.pipeline import run_audit
from preaudit.privacy import redact

TARGETS = Path(__file__).resolve().parents[1] / "targets"
BASELINE = TARGETS / "souk-express"
HARDENED = TARGETS / "souk-express-hardened"
COMPOSE = "docker-compose.yml"


def _settings(target: Path, output: Path, *, use_council: bool = False) -> Settings:
    return Settings(
        target=target,
        out_dir=output,
        no_llm=not use_council,
        offline=True,
        i_own_this=True,
        profile="lite",
    )


def _require_discovery(settings: Settings) -> None:
    scanned = discover(settings.target, settings)
    if any(warning.startswith("STUB: discovery") for warning in scanned.warnings):
        pytest.skip("The integration branch still uses the discovery stub")
    assert any(fact.kind == FactKind.SERVICE for fact in scanned.facts), (
        "The fixture's Compose service declarations must reach the audit pipeline"
    )


@pytest.fixture(scope="module")
def baseline_audit(tmp_path_factory: pytest.TempPathFactory) -> RunResult:
    settings = _settings(BASELINE, tmp_path_factory.mktemp("souk-baseline-audit"))
    _require_discovery(settings)
    return run_audit(settings)


def _planted(
    detector: str,
    control: str | tuple[str, ...],
    node: str,
    evidence_paths: tuple[str, ...] = (COMPOSE,),
) -> object:
    mark = pytest.mark.xfail(
        detector not in {rule.id for rule in REGISTRY},
        reason=f"{detector} is not registered on this branch",
        run=False,
    )
    controls = (control,) if isinstance(control, str) else control
    return pytest.param(detector, controls, node, evidence_paths, marks=mark, id=f"{detector}-{node}")


@pytest.mark.parametrize(
    "detector,controls,node,evidence_paths",
    [
        _planted("D-NET-02", "8.22", "svc:db"),
        _planted("D-NET-02", "8.22", "svc:redis"),
        _planted("D-NET-03", ("8.20", "8.24"), "svc:nginx", ("nginx/nginx.conf",)),
        _planted("D-PRIV-01", "8.2", "svc:api", (COMPOSE, "api/Dockerfile")),
        _planted("D-CFG-01", ("8.9", "8.31"), "svc:api"),
        _planted("D-CFG-02", "8.9", "svc:redis"),
        _planted("D-CAP-01", "8.6", "svc:nginx"),
        _planted("D-CAP-01", "8.6", "svc:api"),
        _planted("D-CAP-01", "8.6", "svc:db"),
        _planted("D-CAP-01", "8.6", "svc:redis"),
        _planted("D-CAP-01", "8.6", "svc:worker"),
        _planted("D-RED-01", "8.14", "svc:api"),
        _planted("D-RED-01", "8.14", "svc:db"),
        _planted("D-RED-01", "8.14", "svc:redis"),
        _planted("D-RED-01", "8.14", "svc:worker"),
        _planted("D-BAK-01", "8.13", "svc:db"),
        _planted("D-LOG-01", "8.15", "svc:api"),
        _planted("D-LOG-01", "8.15", "svc:worker"),
    ],
)
def test_souk_express_planted_found(
    baseline_audit: RunResult,
    detector: str,
    controls: tuple[str, ...],
    node: str,
    evidence_paths: tuple[str, ...],
) -> None:
    matching = [
        finding
        for finding in baseline_audit.findings
        if finding.detector_id == detector and finding.node_id == node
        and finding.ancs_control in controls
    ]
    assert matching, f"{detector} was absent for {node} on controls {controls}"

    citations = [
        evidence
        for finding in matching
        for evidence in finding.evidence
        if evidence.file in evidence_paths
    ]
    assert citations, f"{detector} did not cite any of {evidence_paths}"
    for evidence in citations:
        lines = (BASELINE / evidence.file).read_text(encoding="utf-8").splitlines()
        assert 1 <= evidence.line <= len(lines)
        assert evidence.snippet.strip() == lines[evidence.line - 1].strip()


def test_hardened_clean(tmp_path: Path, baseline_audit: RunResult) -> None:
    settings = _settings(HARDENED, tmp_path / "audit")
    _require_discovery(settings)
    if not REGISTRY:
        pytest.skip("No deterministic detector is registered on this branch")
    if any(
        note.startswith("STUB:")
        for finding in baseline_audit.findings
        for note in finding.verifier_notes
    ):
        pytest.skip("The verifier still assigns placeholder criticality")

    result = run_audit(settings)
    high = [
        (finding.detector_id, finding.node_id)
        for finding in result.findings
        if finding.verdict == "CONFIRMED" and finding.criticality in {"Critique", "Élevée"}
    ]
    assert not high


def _tree_digest(root: Path) -> dict[Path, str]:
    return {
        path.relative_to(root): sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file() and "preaudit-out" not in path.relative_to(root).parts
    }


def test_target_untouched(tmp_path: Path) -> None:
    target = tmp_path / "souk-express"
    copytree(BASELINE, target)
    before = _tree_digest(target)
    output = tmp_path / "audit"
    result = run_audit(_settings(target, output))
    assert (output / result.manifest.run_id / "findings.json").is_file()
    assert _tree_digest(target) == before


def test_demo_environment_sentinel_is_redacted(tmp_path: Path) -> None:
    settings = _settings(BASELINE, tmp_path / "audit")
    _require_discovery(settings)
    scanned = discover(settings.target, settings)
    key, value = scanned.raw_lines[".env"][1].split("=", 1)

    result = redact(scanned)

    assert result.files[".env"][1] == f"{key}=<REDACTED:password>"
    assert value not in result.model_dump_json()


def test_council_fake_llm(tmp_path: Path) -> None:
    settings = _settings(BASELINE, tmp_path / "audit", use_council=True)
    use_fake_llm = getattr(client, "use_fake_llm", None)
    if use_fake_llm is None:
        pytest.skip("The council's FakeLLM context manager has not landed")
    _require_discovery(settings)
    if not REGISTRY:
        pytest.skip("No deterministic detector is registered on this branch")

    with use_fake_llm():
        result = run_audit(settings)
    if any(
        note.startswith("STUB:")
        for finding in result.findings
        for note in finding.verifier_notes
    ):
        pytest.skip("The verifier still returns placeholder decisions")
    assert result.transcripts, "No candidates reached the council"
    assert any(finding.reviewed_by_council for finding in result.findings), (
        "No candidate completed the council with the fake model"
    )


def test_souk_express_snapshots() -> None:
    vulnerable = yaml.safe_load((BASELINE / COMPOSE).read_text(encoding="utf-8"))
    mitigated = yaml.safe_load((HARDENED / COMPOSE).read_text(encoding="utf-8"))
    baseline_services = vulnerable["services"]
    hardened_services = mitigated["services"]

    for target, compose in ((BASELINE, vulnerable), (HARDENED, mitigated)):
        for service in compose["services"].values():
            assert service["image"].startswith("fixture.invalid/")
        for dockerfile in target.rglob("Dockerfile"):
            assert any(
                line.startswith("FROM fixture.invalid/")
                for line in dockerfile.read_text(encoding="utf-8").splitlines()
            )
        worker = compose["services"]["worker"]
        assert worker["ports"] == ["127.0.0.1:9000:9000"]
        assert compose["networks"][worker["networks"][0]]["internal"] is True

    assert baseline_services["redis"]["image"].endswith(":latest")
    assert not hardened_services["redis"]["image"].endswith(":latest")
    assert hardened_services["db"]["ports"][0]["host_ip"] == "127.0.0.1"
    assert set(hardened_services["db"]["networks"]).isdisjoint(hardened_services["nginx"]["networks"])
    for service in hardened_services.values():
        assert service["healthcheck"] and service["restart"]
        assert service["deploy"]["resources"]["limits"]
        assert service["logging"]["driver"] == "json-file"

    catalogs = [
        json.loads((target / "api" / "catalog.json").read_text(encoding="utf-8"))
        for target in (BASELINE, HARDENED)
    ]
    assert catalogs[0] == catalogs[1]
    assert all(item["currency"] == "TND" and item["price_millimes"] > 0 for item in catalogs[0])


def test_benchmark_matches_overlapping_labels_and_checks_mitigations() -> None:
    from benchmark.run_eval import Label, TargetLabels, evaluate_findings

    def finding(identifier: str, control: str, file: str, criticality: str, verdict: str) -> Finding:
        return Finding(
            finding_id=identifier,
            fingerprint=identifier,
            detector_id="test-rule",
            node_id="svc:api",
            title=identifier,
            ancs_control=control,
            ancs_control_title="",
            ancs_domain="",
            failed_verification="",
            verdict=verdict,
            factors=Factors(
                S=60,
                S_reason="Fixture",
                W=1.0,
                W_reason="Fixture",
                M=0.0,
                M_reason="Fixture",
                C=1.0,
                C_reason="Fixture",
            ),
            risk_score=60,
            criticality=criticality,
            evidence=[Evidence(file=file, line=1, snippet="fixture")],
            remediation=Remediation(summary="Review the declaration"),
        )

    labels = TargetLabels(
        target="shop",
        findings=[
            Label(control="8.9", node="svc:api", kind="vulnerable"),
            Label(control="8.9", node="svc:api", kind="vulnerable", file="Dockerfile"),
            Label(control="8.20", node="svc:api", kind="must_not_flag"),
            Label(control="8.6", node="svc:api", kind="vulnerable"),
        ],
    )
    cases = [
        finding("first", "8.9", "Dockerfile", "Élevée", "CONFIRMED"),
        finding("second", "8.9", COMPOSE, "Moyenne", "DOWNGRADED"),
        finding("mitigation", "8.20", COMPOSE, "Élevée", "CONFIRMED"),
        finding("dismissed", "8.6", COMPOSE, "Moyenne", "DISMISSED"),
    ]

    result = evaluate_findings(cases, labels)

    assert result["counts"] == {"tp": {"8.9": 2}, "fp": {"8.20": 1}, "fn": {"8.6": 1}}
    assert result["must_not_flag"]["violations"][0]["findings"][0]["finding_id"] == "mitigation"
    assert result["false_negatives"][0]["control"] == "8.6"


def test_benchmark_development_labels_agree_with_fixture_paths() -> None:
    from benchmark.run_eval import BENCHMARK_DIR, load_targets

    targets = load_targets(BENCHMARK_DIR / "dev")

    assert len(targets) == 4
    assert sum(labels.hardened for _, labels in targets) == 1
    assert all(labels.findings for _, labels in targets)
