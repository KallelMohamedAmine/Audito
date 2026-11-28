# Audit Blanc demo — recording script

Target duration **2:55**, including titles and end frame. Voice-over in English. Record actual commands and run artifacts from the integrated build. The shots below are conditional on what the prototype produces.

| Time | On screen | Voice-over |
| --- | --- | --- |
| 0:00–0:18 | Souk Express catalog and static configuration in the editor. Show one baseline difference, such as an unpinned image or absent resource limits. | “Before an official audit, a small team needs to see what its repository can already tell it. This is Souk Express, our fictional Tunisian shop. We’ll audit its configuration files with Audit Blanc.” |
| 0:18–0:55 | Run the audit in the terminal. Open the generated dashboard and select a surfaced finding. Show the actual run identifier if the wait is cut. | “Audit Blanc reads local files, builds a graph of services and networks, and maps findings to the Tunisian ANCS controls.” |
| 0:55–1:31 | Open the finding's source citation, control, and any recorded council reasoning. Show the evidence and remediation. | “Here is the exact file and line behind this finding. The Auditor argues for the finding, the Defender looks for a mitigation, and the Judge scores it. The verifier checks the evidence before a verdict reaches the report.” |
| 1:31–1:58 | Show the loopback-bound worker configuration and its actual audit outcome. Open the hardened twin's result and show the same evidence if appropriate. | “This worker is bound to loopback. Its configuration gives us a legitimate case to check. Here is how this run treated it.” |
| 1:58–2:27 | In a disposable recording checkout, apply one defensive change to the baseline, re-run it, open the comparison and a real French report if generated. | “I’ve applied a defensive change. The second audit shows how that finding changed. The exported report keeps the evidence and the proposed action together.” |
| 2:27–2:55 | Show the frozen evidence table and an observed failed case if available. End on the repo name and track. | “We measured the result on repositories held back during development. This is what the tool caught and where it missed a case. Audit Blanc helps prioritize fixes and assemble evidence before the official audit.” |

## Recording checklist

1. Run a real baseline and hardened audit in advance. Choose a finding with a valid citation and a remediation you can demonstrate. Choose a legitimate case with a result you can show honestly. Confirm that the selected model really reviewed any verdict you attribute to the council.
2. From the repository root, run `preaudit run targets/souk-express --profile lite --offline --i-own-this` and keep the printed run ID. Repeat with `targets/souk-express-hardened`. Open a specific result with `preaudit view --run RUN_ID`. After the manual edit, compare the two runs on the edited target using `preaudit compare BASELINE_RUN UPDATED_RUN`.
3. Warm Ollama and verify the available advisory cache, run artifacts, graph and report. If you show a previous real run, say when it was recorded. If the output is deterministic, use “deterministic finding” and omit the council voice-over. Replace any unavailable evidence scene with a factual status statement.
4. Before using the reset helper, run `./scripts/demo_reset.ps1 -WhatIf` from PowerShell. Use a disposable recording checkout. To retain a prior run in the active output directory, run `./scripts/demo_reset.ps1 -KeepRun RUN_ID`.
5. Rehearse in OBS at readable terminal and browser sizes. Check the export duration and keep it at or under 3:00.
