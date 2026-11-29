# Audit Blanc — TuniHack 12.0 submission report

## 1. Team and project title

**Audit Blanc (`preaudit`)** by Swizzy, Kallel, Louay, and Azouz.

## 2. Track

Smart Auditing.

## 3. Threat and affected parties

Configuration and dependency weaknesses can accumulate as a small software team ships changes. A team preparing for a cybersecurity audit needs to know which findings the repository actually supports, where to find the evidence, and which change to make first. Audit Blanc is designed for Tunisian software teams that have to prepare an evidence pack with limited security staff. Articles 6 and 7 of Tunisia's Decree-Law 2023-17 define the scope and frequency of mandatory audits. [Official text](https://www.ancs.tn/sites/default/files/D%C3%A9cret-loi2023_17-fr.pdf)

## 4. Objective

The team set the objective before the held-out run. On an independently labelled set of **14 unseen synthetic repositories**, including **five hardened twins**, Audit Blanc aims for at least **80% recall** on labelled weaknesses within the 14 MVP ANCS controls, at most **15% of hardened repositories with an unmatched positive finding**, and **100% validity among checked output citations**. The verifier checks cited source lines and ANCS controls. A positive finding is confirmed or downgraded with criticality of Moyenne or higher.

## 5. Solution and role of AI

The CLI parses repository files, redacts secret values, and builds a graph of services, networks, configuration, code facts, and dependencies. Deterministic rules nominate findings. Retrieval supplies the relevant ANCS control text to the council. The Auditor makes the case for a finding, the Defender looks for supporting evidence of a mitigation, and the Judge explains the decision and proposes a change. A deterministic verifier checks citations and bounds the factors in `min(100, S × W × (1 − M) × C)`. The developer can inspect the evidence and re-audit after applying a change.

The team's work includes the file-to-graph pipeline, the proposed finding rules, the council workflow, evidence verification, scoring, ANCS-shaped outputs, and the labelled evaluation. The benchmark tests whether the Defender and Judge improve outcomes relative to a single model given the same labelled targets.

## 6. Data, models, and tools

The team created the Souk Express examples and benchmark repositories as synthetic static evidence. ANCS Référentiel d’Audit v3.1 supplies the control catalog and Modèle de Rapport d’Audit v2.1 supplies the report structure. OSV.dev supplies dependency advisories when available. [ANCS control catalog](https://www.ancs.tn/sites/default/files/2024-04/Referentiel_Audit%203.1.pdf) · [ANCS report model](https://www.ancs.tn/sites/default/files/2024-04/Modele%20rapport%202.1.pdf) · [OSV.dev](https://google.github.io/osv.dev/)

The configured standard and lite council models are Qwen3.5 9B and 4B (Apache 2.0), served by Ollama (MIT). The retrieval layer uses BGE-M3 (MIT). `council+` lists gpt-oss-20b (Apache 2.0) and Cisco Foundation-Sec-8B-Reasoning (see publisher terms) as optional models. Record the exact tags and versions that the evaluation actually uses alongside the run results. [Full dependency and resource disclosure](../../README.md#external-models-apis-and-datasets)

## 7. Evidence

### Method

The benchmark owner authored the held-out targets independently of detector and prompt development. The `eval-freeze-v1` tag points to code revision `2fd8511`. The data-only merge `fcaa80e` adds the original sealed tree from `a1fc5e3` alongside that exact code. The prepared laptop launched one offline evaluation across the detectors, graph, single-model, and council modes. It used the lite profile, Qwen3.5 4B via Ollama, the fast Defender setting, and a disabled model-response cache. [Benchmark protocol](../../benchmark/README.md) · [Sealed data merge](https://github.com/MohammedAmine-dev/TuniHack12.0/pull/7) · [Run handoff](https://github.com/MohammedAmine-dev/TuniHack12.0/pull/5#issuecomment-7247958630)

The evaluator matches findings by ANCS control, node, and cited file when the label supplies one. The frozen verifier treats secrets committed in the repository as repository-level exposure under 8.12 and exempts those findings from the network-reachability cap. It also checks whether isolation is relevant before accepting it as a mitigation. [Committed-secret scoring rule](https://github.com/MohammedAmine-dev/TuniHack12.0/commit/1405a5e) · [Isolation guardrail](https://github.com/MohammedAmine-dev/TuniHack12.0/commit/e663b69)

### Development check

On integrated revision `39a7c82`, the detectors and graph modes each matched 12 of 12 labelled weaknesses across four development repositories. Each had zero unmatched positive findings, zero flagged mitigation labels out of six, and 12 valid output citations out of 12. The offline advisory cache was empty for the dependencies in these fixtures, so the runs skipped the advisory lookup rule. The two modes used deterministic findings. [Detectors results](../../benchmark/results/2026-11-28T221748329744Z_dev_detectors/tables.md) · [Graph results](../../benchmark/results/2026-11-28T221748336906Z_dev_graph/tables.md)

The first real-model development comparison used the lite profile on revision `ebed89d`. The single model matched all 12 labels. The council matched 4 of 12, with eight false negatives, zero unmatched positive findings, 33.3% recall, and 50% F1. Those four fixtures were available during development. [Initial development comparison](https://github.com/MohammedAmine-dev/TuniHack12.0/pull/5#issuecomment-7247427466)

The `clinic-sync` transcripts showed why four findings fell below the scoring threshold. The Defender treated network isolation as a mitigation for missing resource limits, restart policy, and logging, and for an unpinned image tag. The Judge also reduced confidence in findings with direct file evidence. Revision `0d449a7` restricts isolation-based mitigation to relevant controls and directs the Judge to retain full confidence in direct detector evidence. A targeted real-model rerun recovered all four findings on that fixture. [Diagnosis and targeted rerun](https://github.com/MohammedAmine-dev/TuniHack12.0/pull/5#issuecomment-7247427466)

The full corrected development comparison on `0d449a7` used the lite profile and offline advisory lookup, with zero model-cache hits. All four modes matched 12 of 12 labels and returned zero unmatched positive findings. Each AI mode logged zero false positives across six mitigation labels and one hardened twin. Both AI modes reported 100% structured-record validity and 100% citation validity before and after verification. The single-model mode made 12 model calls with a median audit time of 265 seconds. The council made 36 calls with a median of 397 seconds. The council recovered its eight missed labels after the correction. [Corrected development comparison](https://github.com/MohammedAmine-dev/TuniHack12.0/pull/5#issuecomment-7247814571)

The verifier also enforces the isolation rule in revision `18b4d83`. [Verifier guardrail](https://github.com/MohammedAmine-dev/TuniHack12.0/commit/e663b69)

### Results on unseen targets

The frozen run is pending. The held-out comparison will report observed false positives and false negatives with their evidence locations. [Benchmark results](../../benchmark/results/)

### Expected gaps to check

Authorization at the level of individual records depends on the relationships between an authenticated user and the application object they may access. File-level configuration checks and syntactic route heuristics cannot establish that relationship. Treat this as an unmeasured scope limit. Use an actual missed label from the frozen run as the reported false-negative example.

## 8. Limitations and responsible AI

The prototype targets 14 technical controls from a catalog of 93. A clean result covers only checked evidence. Review organization-wide practices, runtime state, and application authorization separately as part of an accredited assessment. Check the citations and compensating controls behind high-severity findings. The intended local workflow redacts secrets before inference and sends only the package name, ecosystem, and version for online advisory lookup. A human approves and applies remediation. French control references and English summaries make the evidence usable by both auditors and developers.

## 9. Future work

Expand technical coverage with evidence-preserving parsers for common infrastructure formats. Add authorization-aware analysis and separately measure how it performs against application-specific access policies. Assess organizational controls using policy documents with explicit retention rules. Track remediation across audits and validate that the report structure helps authorized auditors reuse evidence.
