"""Evaluate the read-only auditor on the project's labelled synthetic repositories."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from os import environ
from pathlib import Path
from shutil import copytree, ignore_patterns
from statistics import median
from subprocess import run
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, PositiveInt

from preaudit.config import PROFILES, Settings
from preaudit.detectors import REGISTRY
from preaudit.discovery import discover
from preaudit.models import CouncilRecord, Evidence, Finding
from preaudit.pipeline import run_audit
from preaudit.privacy import redact
from preaudit.verify import citations

BENCHMARK_DIR = Path(__file__).resolve().parent
MODES = ("detectors", "graph", "single", "council")
DETERMINISTIC_MODES = MODES[:2]
HIGH = {"Critique", "Élevée"}
POSITIVE = HIGH | {"Moyenne"}


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    file: str | None = None
    line: PositiveInt | None = None
    note: str | None = None


class Label(Location):
    control: str
    node: str
    kind: Literal["vulnerable", "must_not_flag"]


class CoverageGap(Location):
    file: str
    line: PositiveInt
    note: str


class TargetLabels(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    target: str
    hardened: bool = False
    findings: list[Label]
    coverage_gaps: list[CoverageGap] = []


def target_directories(split: Path) -> list[Path]:
    if not split.is_dir():
        raise ValueError(f"Benchmark split is unavailable: {split}")
    return sorted(path for path in split.iterdir() if path.is_dir() and not path.name.startswith("."))


def load_targets(split: Path) -> list[tuple[Path, TargetLabels]]:
    targets = []
    for target in target_directories(split):
        label_file = target / "labels.yaml"
        try:
            if target.is_symlink() or label_file.is_symlink():
                raise ValueError("target and labels must be local")
            labels = TargetLabels.model_validate(yaml.safe_load(label_file.read_text(encoding="utf-8")))
            if labels.target != target.name:
                raise ValueError("target must be the name of its directory")
            keys = set()
            for label in labels.findings:
                key = (label.control, label.node, label.file)
                if not label.control.strip() or not label.node.strip() or key in keys:
                    raise ValueError("each label needs a distinct control, node and file")
                if labels.hardened and label.kind == "vulnerable":
                    raise ValueError("hardened repositories can only contain must_not_flag labels")
                keys.add(key)
            for location in [*labels.findings, *labels.coverage_gaps]:
                if location.file is None:
                    if location.line is not None:
                        raise ValueError("a line requires a file")
                    continue
                relative = Path(location.file)
                if relative.is_absolute() or ".." in relative.parts or relative.as_posix() != location.file:
                    raise ValueError(f"use target-relative POSIX paths: {location.file}")
                source = (target / relative).resolve()
                if not source.is_relative_to(target.resolve()) or not source.is_file():
                    raise ValueError(f"label path is not a file in the target: {location.file}")
                if location.line is not None and location.line > len(source.read_bytes().splitlines()):
                    raise ValueError(f"label line does not exist: {location.file}:{location.line}")
        except (OSError, ValueError, yaml.YAMLError) as exc:
            raise ValueError(f"{label_file}: {exc}") from exc
        targets.append((target, labels))
    if not targets or not any(label.kind == "vulnerable" for _, target in targets for label in target.findings):
        raise ValueError(f"No labelled vulnerable cases found in {split}")
    return targets


def matches(finding: Finding, label: Label) -> bool:
    return (
        finding.ancs_control == label.control
        and finding.node_id == label.node
        and (label.file is None or any(evidence.file == label.file for evidence in finding.evidence))
    )


def match_positives(findings: list[Finding], labels: list[Label]) -> dict[int, int]:
    """Find a maximum one-to-one match when labels and citations overlap."""
    options = [[i for i, label in enumerate(labels) if matches(finding, label)] for finding in findings]
    label_matches: dict[int, int] = {}

    def assign(finding_index: int, checked: set[int]) -> bool:
        for label_index in options[finding_index]:
            if label_index in checked:
                continue
            checked.add(label_index)
            current = label_matches.get(label_index)
            if current is None or assign(current, checked):
                label_matches[label_index] = finding_index
                return True
        return False

    for index in range(len(findings)):
        assign(index, set())
    return label_matches


def finding_case(finding: Finding) -> dict:
    return {
        "finding_id": finding.finding_id,
        "title": finding.title,
        "control": finding.ancs_control,
        "node": finding.node_id,
        "verdict": finding.verdict,
        "criticality": finding.criticality,
        "locations": [{"file": item.file, "line": item.line} for item in finding.evidence],
    }


def evaluate_findings(findings: list[Finding], labels: TargetLabels) -> dict:
    vulnerable = [label for label in labels.findings if label.kind == "vulnerable"]
    mitigated = [label for label in labels.findings if label.kind == "must_not_flag"]
    positives = [
        finding for finding in findings
        if finding.verdict in {"CONFIRMED", "DOWNGRADED"} and finding.criticality in POSITIVE
    ]
    pairings = match_positives(positives, vulnerable)
    matched_findings = set(pairings.values())
    misses = [label for i, label in enumerate(vulnerable) if i not in pairings]
    false_positives = [finding for i, finding in enumerate(positives) if i not in matched_findings]
    violations = []
    for label in mitigated:
        alerts = [
            finding_case(finding) for finding in positives
            if finding.verdict == "CONFIRMED" and finding.criticality in HIGH and matches(finding, label)
        ]
        if alerts:
            violations.append({"label": label.model_dump(), "findings": alerts})
    return {
        "hardened": labels.hardened,
        "counts": {
            "tp": dict(Counter(vulnerable[i].control for i in pairings)),
            "fp": dict(Counter(finding.ancs_control for finding in false_positives)),
            "fn": dict(Counter(label.control for label in misses)),
        },
        "must_not_flag": {"total": len(mitigated), "violations": violations},
        "false_positives": [finding_case(finding) for finding in false_positives],
        "false_negatives": [label.model_dump() for label in misses],
        "coverage_gaps": [location.model_dump() for location in labels.coverage_gaps],
    }


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def classification(tp: int, fp: int, fn: int) -> dict:
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
    }


def citation_counts(evidence: list[Evidence], files: dict[str, list[str]]) -> dict:
    check = getattr(citations, "check", None)
    return {
        "total": len(evidence),
        "valid": sum(bool(check(item, files)) for item in evidence) if callable(check) else None,
    }


def review_status(mode: str, attempted: int, usable: int) -> str:
    if mode in DETERMINISTIC_MODES:
        return "not_requested"
    if not attempted:
        return "no_records"
    if not usable:
        return "no_usable_reviews"
    return "reviewed" if attempted == usable else "partial"


def audit_target(target: Path, labels: TargetLabels, mode: str, profile: str, out_dir: Path) -> dict:
    settings = Settings(
        target=target, out_dir=out_dir, mode=mode, profile=profile,
        i_own_this=True, offline=True, no_llm=mode in DETERMINISTIC_MODES,
    )
    discovery = discover(target, settings)
    if any(warning.startswith("STUB:") for warning in discovery.warnings):
        raise ValueError("Discovery is still a stub. No evaluation evidence was saved.")
    if not REGISTRY:
        raise ValueError("No deterministic detectors are registered. No evaluation evidence was saved.")
    files = redact(discovery).files

    start = perf_counter()
    audit = run_audit(settings)
    latency = perf_counter() - start
    records = [CouncilRecord.model_validate(data) for data in audit.transcripts.values()]
    if any((record.error or "").startswith("STUB:") for record in records) or any(
        note.startswith("STUB:") for finding in audit.findings for note in finding.verifier_notes
    ):
        raise ValueError(f"Audit for {target.name} hit a stub in {mode} mode. No evaluation evidence was saved.")

    before = [item for record in records if record.auditor for item in record.auditor.evidence]
    before.extend(item for record in records if record.defender for item in record.defender.defender_evidence)
    after = [item for finding in audit.findings for item in [*finding.evidence, *finding.defender_evidence]]
    usage = {}
    record_usage_available = any(record.llm_calls or record.cache_hits for record in records)
    for field in ("llm_calls", "cache_hits"):
        if field in audit.manifest.model_fields_set:
            usage[field] = getattr(audit.manifest, field)
        elif record_usage_available and all(field in record.model_fields_set for record in records):
            usage[field] = sum(getattr(record, field) for record in records)
        else:
            usage[field] = 0 if settings.no_llm else None

    verifier_counts = audit.scoreboard.counts
    if {"citations_checked", "citations_rejected"} <= verifier_counts.keys():
        checked = verifier_counts["citations_checked"]
        rejected = verifier_counts["citations_rejected"]
        if not 0 <= rejected <= checked:
            raise ValueError(f"Inconsistent verifier citation counters in {target.name}")
        before_verifier = {"valid": checked - rejected, "total": checked}
        before_source = "scoreboard"
    else:
        before_verifier = citation_counts(before, files)
        before_source = "retained_review_records"
    usable = sum(not record.error and record.judge is not None for record in records)
    status = review_status(mode, len(records), usable)
    if audit.manifest.mode != mode:
        status = "mode_mismatch"
    return {
        "target": labels.target,
        "run_id": audit.manifest.run_id,
        "reported_mode": audit.manifest.mode,
        "models": audit.manifest.models,
        "kb_version": audit.manifest.kb_version,
        "latency_s": round(latency, 6),
        "stage_timings_s": audit.manifest.timings_s,
        **usage,
        "json_records": {"valid": sum(not record.error for record in records), "total": len(records)},
        "model_review": {
            "status": status,
            "attempted": len(records),
            "usable": usable,
            "errored": sum(bool(record.error) for record in records),
        },
        "citations_before_verifier": before_verifier,
        "citations_before_source": before_source,
        "citations_after_verifier": citation_counts(after, files),
        **evaluate_findings(audit.findings, labels),
    }


def total_rate(valid: int, total: int) -> dict:
    return {"count": valid, "total": total, "rate": ratio(valid, total)}


def summarize(mode: str, profile: str, repos: list[dict]) -> dict:
    counts = {name: Counter() for name in ("tp", "fp", "fn")}
    for repo in repos:
        for name, items in repo["counts"].items():
            counts[name].update(items)
    controls = sorted(set().union(*counts.values()))
    hardened = [repo for repo in repos if repo["hardened"]]
    reviews = [repo["model_review"] for repo in repos]
    attempted = sum(review["attempted"] for review in reviews)
    usable = sum(review["usable"] for review in reviews)
    status = review_status(mode, attempted, usable)
    if any(review["status"] == "mode_mismatch" for review in reviews):
        status = "mode_mismatch"
    rates = {}
    for field in ("json_records", "citations_before_verifier", "citations_after_verifier"):
        total = sum(repo[field]["total"] for repo in repos)
        if any(repo[field]["valid"] is None for repo in repos):
            rates[field] = {"count": None, "total": total, "rate": None}
        else:
            rates[field] = total_rate(sum(repo[field]["valid"] for repo in repos), total)
    return {
        "mode": mode,
        "profile": profile,
        "configured_models": PROFILES[profile] if mode not in DETERMINISTIC_MODES else {},
        "overall": classification(*(sum(counter.values()) for counter in counts.values())),
        "per_control": {
            control: classification(*(counter[control] for counter in counts.values()))
            for control in controls
        },
        "hardened_fp_rate": total_rate(sum(bool(repo["false_positives"]) for repo in hardened), len(hardened)),
        "must_not_flag_fp_rate": total_rate(
            sum(len(repo["must_not_flag"]["violations"]) for repo in repos),
            sum(repo["must_not_flag"]["total"] for repo in repos),
        ),
        **rates,
        "model_review": {
            "status": status,
            "attempted": attempted,
            "usable": usable,
            "errored": sum(review["errored"] for review in reviews),
            "repositories_with_usable_reviews": sum(review["usable"] > 0 for review in reviews),
        },
        "median_latency_s": median(repo["latency_s"] for repo in repos),
        **{
            field: sum(repo[field] for repo in repos) if all(repo[field] is not None for repo in repos) else None
            for field in ("llm_calls", "cache_hits")
        },
        "repositories": repos,
    }


def percent(value: float | None) -> str:
    return f"{value:.1%}" if value is not None else "—"


def cells(*values: object) -> str:
    strings = (str(value).replace("|", r"\|").replace("\n", " ") for value in values)
    return "| " + " | ".join(strings) + " |"


def classification_cells(values: dict) -> tuple:
    return (
        values["tp"], values["fp"], values["fn"],
        percent(values["precision"]), percent(values["recall"]), percent(values["f1"]),
    )


def location_text(location: dict) -> str:
    return ":".join(str(location[field]) for field in ("file", "line") if location.get(field)) or "—"


def measured(value: int | None) -> int | str:
    return value if value is not None else "—"


def render_tables(data: dict) -> str:
    lines = [
        f"# Audito benchmark · {data['set']}",
        "",
        f"Run timestamp (UTC) {data['timestamp_utc']}",
        f"Audit source Git HEAD `{data['audit_source']['head'] or 'unavailable'}`"
        + (" with local changes" if data["audit_source"]["dirty"] else ""),
        f"Fixture SHA-256 `{data['fixture_sha256']}`",
    ]
    if data["warnings"]:
        lines.extend(["", "**Incomplete model evaluation**", "", *(
            f"- {warning}" for warning in data["warnings"]
        )])
    lines.extend([
        "",
        "| Mode | Profile | Model review | Usable / attempted | TP | FP | FN | Precision | Recall | F1 | Hardened FP rate | Mitigation FP rate | Citations before | Citations after | JSON records valid | Median seconds | LLM calls | Cache hits |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for run in data["runs"]:
        review = run["model_review"]
        lines.append(cells(
            run["mode"], run["profile"], review["status"].replace("_", " "),
            f"{review['usable']} / {review['attempted']}", *classification_cells(run["overall"]),
            *(percent(run[field]["rate"]) for field in (
                "hardened_fp_rate", "must_not_flag_fp_rate", "citations_before_verifier",
                "citations_after_verifier", "json_records",
            )),
            f"{run['median_latency_s']:.3f}", measured(run["llm_calls"]), measured(run["cache_hits"]),
        ))
    for run in data["runs"]:
        lines.extend([
            "", f"## {run['mode']} · {run['profile']}", "",
            "| Control | TP | FP | FN | Precision | Recall | F1 |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        lines.extend(cells(control, *classification_cells(values)) for control, values in run["per_control"].items())
        lines.extend([
            "", "| Repository | Seconds | LLM calls | Cache hits | Model review | Usable / attempted / errored |",
            "| --- | ---: | ---: | ---: | --- | ---: |",
        ])
        for repo in run["repositories"]:
            review = repo["model_review"]
            lines.append(cells(
                repo["target"], f"{repo['latency_s']:.3f}", measured(repo["llm_calls"]), measured(repo["cache_hits"]),
                review["status"].replace("_", " "), f"{review['usable']} / {review['attempted']} / {review['errored']}",
            ))
        lines.extend([
            "", "| Case | Repository | Control | Node | File and line | Detail |",
            "| --- | --- | --- | --- | --- | --- |",
        ])
        for repo in run["repositories"]:
            target = repo["target"]
            for finding in repo["false_positives"]:
                lines.append(cells(
                    "FP", target, finding["control"], finding["node"],
                    ", ".join(map(location_text, finding["locations"])) or "—", finding["title"],
                ))
            for label in repo["false_negatives"]:
                lines.append(cells(
                    "FN", target, label["control"], label["node"], location_text(label), label["note"] or "—",
                ))
            for item in repo["must_not_flag"]["violations"]:
                label = item["label"]
                lines.append(cells(
                    "Mitigation violation", target, label["control"], label["node"], location_text(label),
                    ", ".join(finding["finding_id"] for finding in item["findings"]),
                ))
            for gap in repo["coverage_gaps"]:
                lines.append(cells("Coverage gap", target, "—", "—", location_text(gap), gap["note"] or "—"))
    lines.extend(["", "— means there was no measurement or the denominator was zero.", ""])
    return "\n".join(lines)


def audit_source() -> dict:
    root = Path(__file__).resolve().parents[1]
    try:
        commit = run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
        status = run(
            ["git", "--no-optional-locks", "status", "--porcelain", "--", "preaudit", "benchmark/run_eval.py",
             "kb", "pyproject.toml", "requirements.lock"],
            cwd=root, capture_output=True, text=True,
        )
    except OSError:
        return {"head": None, "dirty": None}
    return {
        "head": commit.stdout.strip() if commit.returncode == 0 else None,
        "dirty": bool(status.stdout.strip()) if status.returncode == 0 else None,
    }


def fixture_digest(snapshots: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(snapshots.rglob("*")):
        relative = item.relative_to(snapshots).as_posix()
        if item.is_symlink():
            entry = [relative, "symlink", str(item.readlink())]
        elif item.is_file():
            with item.open("rb") as content:
                entry = [relative, "file", hashlib.file_digest(content, "sha256").hexdigest()]
        else:
            entry = [relative, "directory"]
        digest.update((json.dumps(entry, ensure_ascii=True) + "\n").encode())
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", dest="split", choices=("dev", "unseen"), required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mode", choices=MODES, default="council")
    modes.add_argument("--all-modes", action="store_true")
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--profile", choices=PROFILES, default="standard")
    profiles.add_argument("--all-profiles", action="store_true", help="Compare the lite and standard profiles.")
    args = parser.parse_args(argv)

    selected_modes = MODES if args.all_modes else (args.mode,)
    selected_profiles = ("lite", "standard") if args.all_profiles else (args.profile,)
    if any(environ.get(k) in {"1", "true", "yes"} for k in ("AUDITO_FAKE_LLM", "PREAUDIT_FAKE_LLM")) and any(
        mode not in DETERMINISTIC_MODES for mode in selected_modes
    ):
        parser.exit(1, "Evaluation failed: unset AUDITO_FAKE_LLM / PREAUDIT_FAKE_LLM for a real model evaluation.\n")
    try:
        now = datetime.now(timezone.utc)
        source = audit_source()
        with TemporaryDirectory(prefix="audito-eval-") as temporary:
            work = Path(temporary)
            snapshots = work / "targets"
            snapshots.mkdir()
            for target in target_directories(BENCHMARK_DIR / args.split):
                if target.is_symlink():
                    raise ValueError(f"Benchmark target must be local: {target}")
                copytree(target, snapshots / target.name, symlinks=True, ignore=ignore_patterns(".git"))
            targets = load_targets(snapshots)
            input_hash = fixture_digest(snapshots)
            for target, _ in targets:
                (target / "labels.yaml").unlink()
            runs = []
            for profile in selected_profiles:
                for mode in selected_modes:
                    print(f"Evaluating {len(targets)} repositories with {mode} / {profile}", flush=True)
                    out_dir = work / "audits" / profile / mode
                    repos = [audit_target(target, labels, mode, profile, out_dir) for target, labels in targets]
                    runs.append(summarize(mode, profile, repos))
        failed = {"no_records", "no_usable_reviews", "mode_mismatch"}
        diagnostics = [
            f"{item['mode']} / {item['profile']}: {item['model_review']['status'].replace('_', ' ')}"
            for item in runs if item["model_review"]["status"] in failed
        ]
        data = {
            "set": args.split, "timestamp_utc": now.isoformat(), "audit_source": source,
            "fixture_sha256": input_hash, "status": "diagnostic" if diagnostics else "complete",
            "warnings": diagnostics, "runs": runs,
        }
        mode_name = "all-modes" if args.all_modes else args.mode
        suffix = "_all-profiles" if args.all_profiles else ""
        results_dir = BENCHMARK_DIR / "results"
        output = results_dir / f"{now:%Y-%m-%dT%H%M%S%fZ}_{args.split}_{mode_name}{suffix}"
        results_dir.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=results_dir) as temporary:
            staging = Path(temporary) / "results"
            staging.mkdir()
            (staging / "metrics.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (staging / "tables.md").write_text(render_tables(data), encoding="utf-8")
            staging.rename(output)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Evaluation failed: {exc}\n")
    if diagnostics:
        parser.exit(2, "Evaluation saved diagnostics for incomplete configurations at "
                    f"{output}\n" + "\n".join(diagnostics) + "\n")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
