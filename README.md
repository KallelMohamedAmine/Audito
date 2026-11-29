# Audito

*An audit blanc before the ANCS audit, like the bac blanc before the bac.*

Audito helps Tunisian development teams prepare for an ANCS cybersecurity audit. It inspects a repository, maps findings to the **ANCS Référentiel d’Audit v3.1**, and proposes fixes with citations to the source files. When model review is enabled, an Auditor, Defender, and Judge review candidate findings before a deterministic verifier checks the cited evidence and verdict.

## Audit scope

Audito uses supported source, configuration, infrastructure, and dependency files as static evidence. Use it only on repositories you own or are authorized to audit. An accredited auditor performs the official assessment.

## Privacy and security

Repository inspection is read-only and static. Audito redacts detected secret values before passing evidence to the analysis pipeline, model, and reports. The default Ollama endpoint is `127.0.0.1:11434`, so model review runs on your machine with that configuration.

The optional OSV.dev advisory lookup sends dependency names, versions, and package ecosystems. Use `--offline` to read advisories from the local cache only. Treat run folders as sensitive because they can contain file paths, service names, and redacted excerpts. Review proposed fixes before applying them. [Security and trust](docs/security-and-trust.md) · [Security policy](SECURITY.md)

## Install

Install Git and Python 3.11 or newer. The checked-in dashboard bundle comes with the Python package.

### Windows PowerShell

```powershell
git clone https://github.com/MohammedAmine-dev/Audito.git
cd Audito
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

### Linux or macOS

```bash
git clone https://github.com/MohammedAmine-dev/Audito.git
cd Audito
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

## Run the demo

Souk Express is a fictional Tunisian online shop. Start with the baseline and hardened samples to see how configuration changes affect the findings. These commands run the deterministic audit.

```bash
audito run targets/souk-express --no-llm --offline --i-own-this
audito run targets/souk-express-hardened --no-llm --offline --i-own-this
```

Use the run IDs printed by the CLI to open a saved dashboard or compare the two audits. Replace `RUN_A` and `RUN_B` with the baseline and hardened run IDs.

```bash
audito view --run RUN_A
audito compare RUN_A RUN_B
```

The 2:52 submission video shows the frozen Audit Blanc prototype, the same project under its earlier name. [Submission demo](docs/video/audit-blanc-demo.mp4)

### Try the live AI council

Install and start Ollama, then pull the model for the `lite` profile. `audito doctor` reports your GPU, RAM, Ollama connection, and model availability. [Ollama download](https://ollama.com/download)

```bash
ollama pull qwen3.5:4b
audito doctor
audito run targets/souk-express --mode council --profile lite --max-council 6 --offline --i-own-this
```

The `standard` profile uses `qwen3.5:9b`. Pull that model and select `--profile standard` to use it. `--offline` still allows model review through your configured Ollama endpoint. If the council is unavailable, Audito displays a warning and keeps the deterministic findings. Check the dashboard or the saved transcripts for findings that received model review.

### Audit your repository

Replace `path/to/repo` with the location of an authorized checkout. The CLI prompts you to confirm authorization.

```bash
audito run path/to/repo --profile lite
```

Use `--no-llm` for rules-only results, `--no-open` for a headless run, or `--out PATH` to choose the output directory. Pass the same `--out PATH` when using `audito view` or `audito compare` with run IDs from that directory.

## Outputs

Runs go to `audito-out/<run-id>/` by default. Add `audito-out/` to the target repository’s `.gitignore` if you run from inside that checkout.

| Output | What it shows |
| --- | --- |
| `dashboard.html` | Offline dashboard with a system map, findings, ANCS coverage, and an action plan |
| French and English reports | Markdown, HTML, and PDF exports available in the run folder |
| `manifest.json`, `findings.json`, `graph.json` | Run settings, findings, and the repository graph |
| `council_transcripts/` and `warnings.json` | Recorded model reviews when available, plus any audit or rendering warnings |

## Evaluation

```bash
python -m benchmark.run_eval --set dev --mode detectors
python -m benchmark.run_eval --set dev --all-modes --profile lite
```

Run from the checkout root. The four-mode command includes live model review and needs Ollama with the selected profile installed. The runner uses cached dependency advisories and writes `metrics.json` and `tables.md` under `benchmark/results/<UTC timestamp>_<set>_<mode>/`. Use the development split for iteration. The published held-out results come from the single frozen run. [Benchmark protocol](benchmark/README.md) · [Results directory](benchmark/results/) · [Submission report PDF](docs/report/submission.pdf) · [Report source (LaTeX)](docs/report/kabout_treffel/kabout_treffel.tex)

The integrated development check matched all 12 labelled weaknesses in both deterministic modes. Each mode produced no unmatched positive findings and had 12 of 12 valid output citations. The offline advisory cache had no entries for the four fixtures' dependencies. [Detectors results](benchmark/results/2026-11-28T221748329744Z_dev_detectors/tables.md) · [Graph results](benchmark/results/2026-11-28T221748336906Z_dev_graph/tables.md)

The frozen held-out run matched 31 of 31 labelled weaknesses across 14 repositories in all four modes. The council produced 34 valid checked citations out of 34. One of five hardened targets received an unmatched finding, so the 20% hardened false-positive rate missed the 15% target. The tables identify the code as `eval-freeze-v1`, with the held-out fixtures added in `fcaa80e`. [Frozen tables](benchmark/results/2026-11-28T120552137462Z_unseen_all-modes/tables.md) · [Metrics](benchmark/results/2026-11-28T120552137462Z_unseen_all-modes/metrics.json)

## Run the tests

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
```

## External models, APIs, and datasets

| Resource | Role | Terms |
| --- | --- | --- |
| [Qwen3.5 9B and 4B](https://ollama.com/library/qwen3.5) | Default and lite council models | Apache 2.0 |
| [BGE-M3](https://huggingface.co/BAAI/bge-m3) | ANCS index embeddings and the optional council smoke test. The regular CLI uses keyword retrieval. | MIT |
| [Ollama](https://github.com/ollama/ollama) | Local inference runtime | MIT |
| [OSV.dev API](https://google.github.io/osv.dev/) | Dependency advisory lookup by package and version | Public API, no key |
| [ANCS Référentiel d’Audit v3.1](https://www.ancs.tn/sites/default/files/2024-04/Referentiel_Audit%203.1.pdf) and [Modèle de Rapport d’Audit v2.1](https://www.ancs.tn/sites/default/files/2024-04/Modele%20rapport%202.1.pdf) | Control catalog and report structure | Public ANCS documents |
| [Tunisian Decree-Law 2023-17](https://www.ancs.tn/sites/default/files/D%C3%A9cret-loi2023_17-fr.pdf) | Audit context | Public law |
| [gpt-oss-20b](https://ollama.com/library/gpt-oss:20b) | Optional `council+` judge | Apache 2.0 |
| [Foundation-Sec-8B-Reasoning](https://huggingface.co/fdtn-ai/Foundation-Sec-8B-Reasoning) | Optional `council+` auditor | See Cisco’s model card |

The dashboard bundles Astryx, React, and Cytoscape.js under MIT, and the Manrope font under the SIL Open Font License. [Dashboard build notes](dashboard-ui/README.md) · [Astryx](https://github.com/meta/astryx) · [React](https://react.dev) · [Cytoscape.js](https://js.cytoscape.org) · [Manrope](https://fonts.google.com/specimen/Manrope)

The architecture also lists Ministral 3 8B as a candidate model, Graphify as an optional code layer, and Trivy and Checkov as possible scanner baselines. The demo and benchmark are team-authored synthetic fixtures. See [the architecture](ARCHITECTURE.md#19-external-models-apis-and-datasets-disclosure-list) and [dependency pins](requirements.lock) for the tooling inventory and reproducible environment.

## Limitations

Readiness is the share of the 14 in-scope controls without a confirmed, verified critical or high finding. Medium findings can still need attention when readiness is 100%. The ANCS catalogue has 93 controls, including controls that require evidence beyond a repository. Live deployment, team procedures, and application-level authorization require further review. Advisory coverage depends on the local cache during offline runs, and model latency varies with the selected profile and hardware.

## Team

- Swizzy — discovery, privacy, graph, intel, detectors.
- Kallel — knowledge base, retrieval, AI council, integration.
- Louay — verification, scoring, CLI, outputs and comparison.
- Azouz — demo targets, benchmark, report and video.

## Licence

Audito is available under the MIT Licence. Third-party components and dependencies retain their own licence terms. [Licence](LICENSE)
