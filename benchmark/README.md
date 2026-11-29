# Benchmark protocol

The benchmark evaluates Audit Blanc's static repository audit against Azouz's
synthetic fixtures and hand-written labels. The fixtures contain synthetic data.
The evaluator audits file snapshots with the labels removed and puts audit
outputs in a temporary directory. File snapshots have no Git index, so they
do not exercise findings that depend on whether a file is Git-tracked.

## Splits and ownership

- `dev/` is available to the whole team for development and tuning.
- `unseen/` is written and committed in one change by Azouz, who owns the
  benchmark and does not edit the detectors or prompts. It stays on
  `azouz/unseen` until Kallel announces the M3 evaluation freeze.
- After the freeze, merge the sealed split and run the planned configurations
  together in one evaluation. Publish the measured tables, including misses.
  Use the dev split for any subsequent tuning or reruns.

## Labels

Each repository has one `labels.yaml` in its root. Use the repository folder
name as `target`. Set `hardened: true` for a repository with only
`must_not_flag` cases.

```yaml
target: sample-shop
hardened: false
findings:
  - control: "8.9"
    node: "svc:catalogue"
    file: docker-compose.yml
    line: 4
    kind: vulnerable
  - control: "8.20"
    node: "svc:catalogue"
    file: docker-compose.yml
    line: 9
    kind: must_not_flag
    note: The published port binds to loopback.
coverage_gaps:
  - file: notes/access-review.md
    line: 3
    note: Account ownership is outside the scope of the static configuration checks.
```

Use quoted ANCS control IDs and canonical graph node IDs. The optional `file`
narrows a match to the finding's cited paths. Use target-relative POSIX file
paths and one-based line numbers. The line and optional note show where to
inspect a missed case. Separate `coverage_gaps` describe out-of-scope cases
and do not enter the precision or recall counts.

## Running

From the repository root with the project installed:

```sh
python -m benchmark.run_eval --set dev --mode detectors
python -m benchmark.run_eval --set dev --all-modes --profile lite
python -m benchmark.run_eval --set dev --mode council --all-profiles
```

`--all-modes` compares detectors, graph reachability, single-model review and
council review. `--all-profiles` compares `lite` and `standard`; individual
runs also accept the configured `council+` profile. AI modes use the configured
model profile through local Ollama and stop if `PREAUDIT_FAKE_LLM` is active.
External advisory lookups are offline and
use the existing OSV cache. Profiles and modes reuse the local cache, so later
configurations may see a warmer cache. Record cache conditions when reporting
latency and vulnerability coverage.

For the sealed evaluation, switch to `--set unseen` only after the freeze.
The evaluator writes `metrics.json` and `tables.md` under
`benchmark/results/<UTC timestamp>_<set>_<mode>/`. Ablation directories use
`all-modes` in place of the mode, and profile comparisons add `_all-profiles`.
Each result includes per-repository latency, usage counts and available model
metadata, plus every scored false positive and false negative. It records the
source Git commit, whether relevant code has local changes, and a SHA-256 of
the fixture snapshots including the original labels. The runner stops on a
pipeline stub without saving results. If a requested AI configuration
produces no usable judge review or reports a different mode, the runner saves
the counts as diagnostics and exits with status 2. Use the recorded model
review status when interpreting a partial model run.

## Metrics

- A positive is a `CONFIRMED` or `DOWNGRADED` finding of `Moyenne`,
  `Élevée` or `Critique` criticality. Match positives to `vulnerable` labels
  one-to-one on control and node, and on cited file when supplied. Unmatched
  positives are false positives and unmatched vulnerable labels are false
  negatives. Overall numbers pool those counts across repositories before
  calculating precision, recall and F1. Per-control scores use the same rules.
- The hardened FP rate is the share of hardened repositories with at least
  one false positive. The mitigation FP rate counts `must_not_flag` labels
  matched by at least one `CONFIRMED` `Critique` or `Élevée` finding, divided
  by the number of these labels. Both rates include their denominators in JSON.
- Before-verifier citation validity uses the verifier's checked and rejected
  citation counters when available. Otherwise it checks Auditor and Defender
  evidence retained in council records against redacted file lines.
  After-verifier validity independently checks evidence in the returned
  findings. The two pools can differ. The benchmark does not recover raw
  citations dropped before transcription, validate KB source citations, or
  test proposed patch correctness.
- JSON validity is the share of recorded council transcripts without a
  `CouncilRecord.error`. This is a review-record success measure and can
  include transport errors as failures. It does not measure individual
  model responses or count parse failures recovered by retries.
- Per-repository latency is the wall-clock time spent inside `run_audit`,
  including its output generation. LLM calls and cache hits come from the
  run manifest or the retained records when the manifest does not supply them
  and the records show usage. Missing telemetry in an AI run is unmeasured.
- Model review status includes the number of recorded attempts, usable judge
  outputs and errored records. An attempt is usable when it retains a
  structured Judge output and records no error. If the pipeline keeps no
  records, the model evaluation is unavailable, even when fallback findings
  are present.
- A missing measurement or a zero denominator is `null` in JSON and shown
  as an em dash in the table. In particular, deterministic modes have no
  model-response denominator.
