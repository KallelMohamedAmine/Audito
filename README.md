# Audito

*An audit blanc before the ANCS audit, like the bac blanc before the bac.*

Audito (`audito`) helps Tunisian development teams prepare for a cybersecurity audit. It reads a local repository, maps findings to the ANCS Référentiel d’Audit v3.1, and proposes changes with source citations. A local AI council reviews the evidence and looks for compensating controls before a deterministic verifier checks the verdict.

## Audit scope

Use it on a repository you own or have authorization to audit. It reads supported source, configuration, infrastructure, and dependency files as static evidence. The tool leaves your files intact. Audito is a readiness aid. An authorized auditor performs the official assessment.

## Install

Install Git and Python 3.11. For AI review, install and start Ollama. The steps below pull `qwen3.5:4b` and `bge-m3` for the `lite` profile used in the demo. [Ollama download](https://ollama.com/download)

### Windows PowerShell

```powershell
git clone https://github.com/MohammedAmine-dev/Audito.git
cd Audito
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
ollama pull qwen3.5:4b
ollama pull bge-m3
audito doctor
```

### Linux or macOS

```bash
git clone https://github.com/MohammedAmine-dev/Audito.git
cd Audito
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
ollama pull qwen3.5:4b
ollama pull bge-m3
audito doctor
```

For the `standard` profile, also run `ollama pull qwen3.5:9b`. For deterministic audits, install the Python package and use `--no-llm`. To run the tests, install with `python -m pip install -e '.[dev]'` and run `python -m pytest -q`.

## Run the demo

Souk Express is a fictional Tunisian online shop. The baseline and hardened twin are file-only samples for static inspection.

```bash
audito run targets/souk-express --no-llm --offline --i-own-this
audito run targets/souk-express-hardened --no-llm --offline --i-own-this
```

With the `lite` models installed, run the baseline with up to six model reviews.

```bash
audito run targets/souk-express --profile lite --max-council 6 --offline --i-own-this
audito view
```

The CLI prints each run ID. Pass two actual run IDs to `audito compare RUN_A RUN_B` to compare the baseline and the re-audit. `--offline` uses cached dependency advisories when present and can still use a running local Ollama instance.

The recorded demo follows the frozen prototype through an audit, a configuration fix, and the held-out results. [Demo video (2:52)](docs/video/audit-blanc-demo.mp4)

## Outputs

Runs go to `audito-out/<run-id>/` by default. The output includes a run manifest, machine-readable findings, and a serialized graph. The integrated renderers add a self-contained HTML dashboard, ANCS-format report exports in French and English, and transcripts for findings the council reviewed. Add `audito-out/` to the audited repository's `.gitignore` if you run from inside it. During development, renderer and council availability depend on the branch you check out.

## Evaluation

```bash
python -m benchmark.run_eval --set dev --mode detectors
python -m benchmark.run_eval --set dev --all-modes --profile lite
```

Run from the checkout root. The development split is for iteration. The independently authored unseen split is evaluated at the evaluation freeze. Completed evaluations write `metrics.json` and `tables.md` under `benchmark/results/<UTC timestamp>_<set>_<mode>/`. The submission report documents the objective and the measured results. [Benchmark protocol](benchmark/README.md) · [Results directory](benchmark/results/) · [Submission report PDF](docs/report/submission.pdf) · [Report source](docs/report/submission.md)

The integrated development check matched all 12 labelled weaknesses in both deterministic modes. Each mode produced no unmatched positive findings and had 12 of 12 valid output citations. The offline advisory cache had no entries for the four fixtures' dependencies. [Detectors results](benchmark/results/2026-11-28T221748329744Z_dev_detectors/tables.md) · [Graph results](benchmark/results/2026-11-28T221748336906Z_dev_graph/tables.md)

The frozen held-out run matched 31 of 31 labelled weaknesses across 14 repositories in all four modes. The council produced 34 valid checked citations out of 34. One of five hardened targets received an unmatched finding, so the 20% hardened false-positive rate missed the 15% target. The tables identify the code as `eval-freeze-v1`, with the held-out fixtures added in `fcaa80e`. [Frozen tables](benchmark/results/2026-11-28T120552137462Z_unseen_all-modes/tables.md) · [Metrics](benchmark/results/2026-11-28T120552137462Z_unseen_all-modes/metrics.json)

## External models, APIs, and datasets

| Resource | Role | Terms |
| --- | --- | --- |
| [Qwen3.5 9B and 4B](https://ollama.com/library/qwen3.5) | Default and lite council models | Apache 2.0 |
| [BGE-M3](https://huggingface.co/BAAI/bge-m3) | Multilingual embeddings for ANCS retrieval | MIT |
| [Ollama](https://github.com/ollama/ollama) | Local inference runtime | MIT |
| [OSV.dev API](https://google.github.io/osv.dev/) | Dependency advisory lookup by package and version | Public API, no key |
| [ANCS Référentiel d’Audit v3.1](https://www.ancs.tn/sites/default/files/2024-04/Referentiel_Audit%203.1.pdf) and [Modèle de Rapport d’Audit v2.1](https://www.ancs.tn/sites/default/files/2024-04/Modele%20rapport%202.1.pdf) | Control catalog and report structure | Public ANCS documents |
| [Tunisian Decree-Law 2023-17](https://www.ancs.tn/sites/default/files/D%C3%A9cret-loi2023_17-fr.pdf) | Audit context | Public law |
| [gpt-oss-20b](https://ollama.com/library/gpt-oss:20b) | Optional `council+` judge | Apache 2.0 |
| [Foundation-Sec-8B-Reasoning](https://huggingface.co/fdtn-ai/Foundation-Sec-8B-Reasoning) | Optional `council+` auditor | See Cisco’s model card and `NOTICE.md` |

The dashboard UI bundles [Astryx](https://github.com/facebook/astryx) by Meta (MIT), [React](https://react.dev) (MIT), [Cytoscape.js](https://js.cytoscape.org) (MIT) and the [Manrope](https://fonts.google.com/specimen/Manrope) font (SIL Open Font License); see [dashboard-ui/README.md](dashboard-ui/README.md).

The architecture also lists Ministral 3 8B as a candidate model, Graphify as an optional code layer, and Trivy and Checkov as possible scanner baselines. The demo and benchmark are team-authored synthetic fixtures. See [the architecture](ARCHITECTURE.md#19-external-models-apis-and-datasets-disclosure-list) and [dependency pins](requirements.lock) for the tooling inventory and reproducible environment.

## Limitations

The MVP targets 14 of 93 controls. Static inspection cannot establish facts about a live deployment, a team's procedures, or every application-level authorization rule. Results depend on the evidence available, including the local advisory cache during offline runs. Model latency varies with the profile and hardware. Review every proposed change before applying it, then re-audit the changed files.

## Team

- Swizzy — discovery, privacy, graph, intel, detectors.
- Kallel — knowledge base, retrieval, AI council, integration.
- Louay — verification, scoring, CLI, outputs and comparison.
- Azouz — demo targets, benchmark, report and video.

## Licence

Audito is available under the MIT Licence. Third-party components and dependencies retain their own licence terms. [Licence](LICENSE)
