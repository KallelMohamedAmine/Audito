# Audit Blanc demo — recording script

The **2:52** cut uses OBS footage of the deterministic demo from `eval-freeze-v1`, a saved Souk Express council review, and measurements from the frozen held-out evaluation. The English voice-over was generated locally with Flite. [Demo video](audit-blanc-demo.mp4) · [Frozen results](../../benchmark/results/2026-11-28T120552137462Z_unseen_all-modes/tables.md)

The Souk Express review was recorded on 29 November at 02:17 Tunis time, from run `2026-11-29T02-17-21_souk-express` on checkout `fcaa80e`. The lite profile made 24 model calls and completed six verified reviews on the demo repository. [Run handoff](https://github.com/MohammedAmine-dev/TuniHack12.0/pull/5#issuecomment-7248843552)

| Time | On screen | Voice-over |
| --- | --- | --- |
| 0:00–0:07 | Project and track | Audit Blanc helps Tunisian software teams prepare audit evidence. |
| 0:07–0:30 | Live terminal command and Souk Express results | The deterministic audit inspects repository files and maps findings to ANCS controls. |
| 0:30–1:06 | Saved Auditor, Defender, Judge and verifier evidence for finding `F-0002` | The Auditor tied the shared network to ANCS control 8.22. The Defender found no database isolation setting and the Judge confirmed the finding. The verifier applied the configured weight of 1.2 for a risk score of 90. |
| 1:06–1:34 | Worker binding and graph, followed by the hardened twin | The worker binds to loopback and is isolated in the graph. The hardened twin returned zero findings. |
| 1:34–2:05 | Pin the Redis tag, re-audit the same copy and compare | The comparison closes the medium 8.9 tag finding, with zero new findings. Readiness stays at 57%. |
| 2:05–2:34 | Frozen results and the hardened-case false positive | All four modes matched 31/31. Council found 34/34 valid citations and missed the hardened false-positive target at 1/5. Two authorization gaps remain outside the score. |
| 2:34–2:52 | French audit export and GitHub link | The export preserves checked evidence and proposed actions for developers to review before an official audit. |

## Recording checklist

1. Run a real baseline and hardened audit in advance. Choose a finding with a valid citation and a remediation you can demonstrate. Choose a legitimate case with a result you can show honestly. Confirm that the selected model really reviewed any verdict you attribute to the council.
2. From the repository root, run `preaudit run targets/souk-express --profile lite --max-council 6 --offline --i-own-this` and keep the printed run ID. Repeat with `targets/souk-express-hardened`. Open a specific result with `preaudit view --run RUN_ID`. After the manual edit, compare the two runs on the edited target using `preaudit compare BASELINE_RUN UPDATED_RUN`.
3. Warm Ollama and verify the available advisory cache, run artifacts, graph and report. If you show a previous real run, say when it was recorded. If the output is deterministic, use “deterministic finding” and omit the council voice-over. Replace any unavailable evidence scene with a factual status statement.
4. Before using the reset helper, run `./scripts/demo_reset.ps1 -WhatIf` from PowerShell. Use a disposable recording checkout. To retain a prior run in the active output directory, run `./scripts/demo_reset.ps1 -KeepRun RUN_ID`.
5. Rehearse in OBS at readable terminal and browser sizes. Check the export duration and keep it at or under 3:00.
