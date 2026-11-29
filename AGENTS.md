# TuniHack 12.0 — Project Brief (OSSEC @ ENSI)

> Read this file before doing anything on this project. Every idea, feature, line of code,
> slide and sentence of the report must comply with what follows.
> **Any drift away from the Smart Auditing track means immediate disqualification.**

---

## 0. TL;DR (the non-negotiables)

1. **Track = Smart Auditing.** The product must *inspect a target, find its weaknesses, explain why each one is a risk, and (where feasible) propose or apply a fix*. Not a detector of live attacks, not a fraud filter, not a deepfake classifier: an **auditor**.
2. **Defensive only.** It protects/detects/prevents/recovers. Nothing whose primary purpose is offensive.
3. **No real victims.** Only public, open or synthetic data. Only audit systems **we own** (our own demo app, our own model, our own configs, public intentionally-vulnerable benchmarks run locally).
4. **AI must do substantive work** — not a thin wrapper around an existing scanner or a single LLM prompt.
5. **Interpretable** — every finding comes with a human-readable "why".
6. **Evidence on unseen cases** — metrics on held-out data, with **false positives** and **at least one concrete false negative** explained.
7. **Three deliverables by 29/11 10:00** — GitHub repo + demo video (≤ 3 min) + written report (official template). Missing any one = not evaluated.
8. **List every external model, API and dataset** (README + report).
9. **Candour wins**: an honestly stated limitation scores higher than an overstated claim.

---

## 1. Event

| Item | Value |
|---|---|
| Event | OSSEC TuniHack 12.0 — 24-hour hackathon |
| Venue | ENSI, Tunisia (on-site, mandatory) |
| Dates | Day 1: 28 Nov 2026 · Day 2: 29 Nov 2026 |
| Main theme | **"Smart Threats, Smarter Defense"** — *Harnessing Artificial Intelligence to Defend a Digital World Under Attack* |
| Our track | **Smart Auditing** |
| Contact / submission email | ossec@ensi-uma.tn |
| Expected output | **One functional prototype** addressing a genuine digital threat. Format, architecture and tooling are free. |

---

## 2. Main Theme (applies to all tracks)

### 2.1 Scope
Design and build an AI-powered solution that enables individuals, organisations or systems to
**detect, anticipate, neutralise or recover from digital threats**, with particular emphasis on
threats that are **themselves produced or amplified by artificial intelligence**.

### 2.2 Problem statement
- Cyber threats are faster, more automated and harder to detect.
- Misused AI enables fraud, content manipulation, impersonation, circumvention of security controls, data exfiltration.
- Attacks now target **end users, applications, data assets and AI models themselves**, not just networks/servers.
- Conventional security mechanisms are no longer sufficient on their own.

### 2.3 Challenge objective
Use AI / ML / advanced data analysis to shift security from **reactive → proactive**:
understand a threat, anticipate it, intervene before it becomes critical, and recover quickly when it does.

A strong solution must:
- address a **real and clearly defined** threat;
- employ AI **substantively**, not as a superficial add-on;
- stay **usable for legitimate users** without unnecessary friction;
- be **interpretable** — users understand *why* something is flagged or acted upon.

### 2.4 Local relevance (encouraged, not required)
Grounding in the **Tunisian context** is explicitly encouraged: local languages and dialects
(Tunisian Darija / Arabic / French code-switching), local services, local businesses, and the threats
people in Tunisia actually face. This is a bonus lever for *Relevance & Impact*.

---

## 3. Our Track — Smart Auditing (official definition)

> This track focuses on **identifying weaknesses before an adversary does**. Applications, networks,
> systems and AI models all contain flaws arising from the way they are **written, configured or trained**.
>
> Solutions in this track leverage AI to **automate inspection**: examining a target, identifying
> defects, explaining why each constitutes a risk and, where feasible, proposing remediation.
> **AI models are themselves a legitimate subject of audit**, as they may be manipulated, misled or
> induced to leak information.

### 3.1 The four verbs our product MUST perform
| # | Verb | What it means for us |
|---|---|---|
| 1 | **Examine a target** | Takes a target as input (code, config, infra, network description, an AI model/agent/prompt, a dataset…) |
| 2 | **Identify defects** | Produces a list of concrete weaknesses / vulnerabilities / misconfigurations |
| 3 | **Explain the risk** | For each finding: why it is dangerous, how it could be exploited (conceptually), severity, evidence |
| 4 | **Remediate (where feasible)** | Proposes and ideally applies / verifies a fix (patch, config change, guardrail, retraining hint) |

### 3.2 Legitimate audit targets (from the track text)
- **Applications** — flaws in how they are *written* (source code, dependencies, APIs).
- **Networks** — flaws in how they are *configured*.
- **Systems** — flaws in configuration (cloud/IaC, OS, containers, access control, secrets).
- **AI models** — flaws in how they are *trained* or deployed: prompt injection, jailbreaks, being misled (adversarial inputs), data/PII leakage, bias, poisoning, insecure agent tool use.

### 3.3 Track compliance test — ask before every design decision
- [ ] Is the core loop *inspect → find weaknesses → explain → fix*? (If it is "watch traffic and block attacks in real time", that is detection/response, **not** auditing.)
- [ ] Is the weakness found **before** an adversary exploits it (proactive)?
- [ ] Is the target something **we own** or a public/synthetic benchmark run locally?
- [ ] Does every finding carry an explanation a non-expert can follow?
- [ ] Is there a remediation path for at least some findings?
- [ ] Does AI do the hard part (not just reformat a third-party scanner's output)?
- [ ] Bonus: is the threat AI-produced/amplified, and/or grounded in Tunisia?

---

## 4. Rules of Participation

| Rule | Meaning / consequence |
|---|---|
| **On-site presence** | All members physically at ENSI for the whole hackathon. Leaving the premises or being absent → **disqualification**. |
| **Defensive purpose only** | Must protect, detect, prevent or recover. Tools whose *primary* purpose is offensive are **prohibited**. → Any attack simulation (e.g. red-teaming an LLM) must be framed and built as an *audit step* serving defence, against our own targets. |
| **No real victims** | Public, open or synthetic data only. No real personal data without consent. **No testing against systems the team does not own.** |
| **Verifiable evidence** | Every performance claim must be demonstrable. We define our own problem, data and metrics, but **must report performance on previously unseen cases and where it fails**. |
| **Disclosure of tools** | All external models, APIs and datasets must be listed. |
| **Pre-trained models permitted** | Fine-tuning, combining or building on existing models is fine **if our own contribution is clearly identifiable**. |
| **One project per team** | Single submission. |
| **Pitch language** | French or English only. |
| **Presentation submission** | Slides emailed to ossec@ensi-uma.tn **before the pitch**, with GitHub link + demo video link. |

**Rules in one line (official):** *"Demonstrate a threat that matters, and an AI that genuinely makes it harder to succeed."*

---

## 5. Competition Phases

| Phase | Who | Evaluated on | Outcome |
|---|---|---|---|
| **1. Pre-selection** | All teams | GitHub repo + demo video (≤ 3 min) + written report | **8 finalists** |
| **2. Final** | The finalists | Live pitch + presentation before the jury (FR or EN) + jury Q&A | **2 winners** |

- Finalists are selected **solely** on the three pre-selection deliverables.
- Any submission missing one or more deliverables **is not evaluated**.

---

## 6. Phase 1 — Pre-selection Deliverables (deadline 29/11 · 10:00)

### 6.1 GitHub repository
- Complete source code of the prototype.
- **README**: project purpose + exact procedure to run it.
- **List of all external models, APIs and datasets** used.
- (Our own additions for Technical Quality: clean structure, reproducible setup, evaluation script + results folder, sample targets.)

### 6.2 Demo video — max 3 minutes
- Anything after 3:00 is **ignored**.
- Must show the **actual prototype running**. Staged or simulated results are **rejected**.
- Should present, in this order where possible:
  1. **The threat in action** (the weakness exists / what an attacker could do with it);
  2. **The solution detecting, neutralising or responding** to it (our audit finding it, and fixing it);
  3. **A legitimate case processed without interference** — proves we don't flag everything;
  4. **The rationale behind the decision** — the explanation shown to the user.

### 6.3 Written report — official template (organisers will supply it)
Required structure:
1. Team and project title
2. Track selected (**Smart Auditing**)
3. The threat addressed and the parties affected
4. The objective — stated **precisely enough to be verified** (e.g. "detect ≥ X% of OWASP-LLM-Top-10 weaknesses on an unseen set of N targets with ≤ Y% false positives")
5. The solution — operating principle and **role of AI**
6. Data, models and tools employed
7. **Evidence** (*mandatory — a report without it is deemed incomplete*):
   - testing methodology and datasets used;
   - results on **previously unseen** cases;
   - **false positives**: legitimate cases incorrectly flagged;
   - **false negatives**: **at least one concrete case** where the solution fails, with explanation.
8. Limitations and responsible-AI considerations
9. Future work

---

## 7. Phase 2 — Final Pitch (29/11 · 13:00–17:00)

- Duration: pitch + presentation combined, **strictly timed**, followed by jury questions.
- Language: French or English.
- Slides must be **emailed to ossec@ensi-uma.tn before the pitch**, including the GitHub link and demo video link. Slides not received in advance **will not be loaded** on the jury's equipment.
- **All team members must be present** at ENSI for the pitch.
- A **live demo is strongly encouraged**.
- Jury picks **2 winners**.

Final pitch is judged on:
- quality and clarity of the pitch within the time limit;
- originality of the solution;
- the live demonstration;
- answers to the jury's questions;
- overall impact and feasibility.

> ⚠️ **Inconsistencies in the specification book** — plan for the stricter value:
> - Pitch length is stated as **5 min** (phase table, §6 rules, §9.3) and **6 min** (§8). → **Rehearse for 5:00.**
> - Finalists stated as **8** (phase table, key dates) and **"ten"** (§8). → Irrelevant to us; aim for top 8.

---

## 8. Evaluation Criteria

### 8.1 Comparative methodology
- Projects are **not** compared feature-by-feature across different problems.
- Each project is judged **against the objective it set for itself**: significance of the chosen threat + how far the solution achieves what the team committed to.
- **An ambitious objective partially achieved and candidly reported beats a trivial objective fully met.**

### 8.2 Pre-selection scoring (100 pts)
| Criterion | Pts | What the jury looks for |
|---|---|---|
| **Relevance & Impact** | 25 | Genuine, clearly articulated threat. Real potential benefit to users / organisations / institutions, in Tunisia and beyond. |
| **Innovation** | 25 | Original problem, approach or combination of techniques. **Far beyond a thin wrapper around an existing tool.** Creative use of AI that a competent team would *not* arrive at by default. |
| **Technical Quality & Evidence** | 20 | AI used appropriately and effectively. Code well organised and runs correctly. Results on unseen cases incl. FP and FN. |
| **Demonstration & Clarity** | 15 | Prototype works as shown in the video. Report follows the template and is easy to read. |
| **Responsible AI** | 15 | Limitations and failure cases acknowledged. **Privacy, fairness and risk of false accusations** addressed. |

### 8.3 Characteristics of a strong submission (official list)
- Well-defined threat and a clearly identified **target user**.
- Objective stated precisely enough to be **verified**.
- AI that performs **substantive** work.
- Demo video showing the **prototype in operation**, not slides.
- **Honest evidence**, including what does not yet work.
- A **realistic pathway to real-world deployment**.

> **A note on candour (official):** A limitation stated honestly and explained clearly scores higher than an overstated claim.

---

## 9. Key Dates & Timeline

| Milestone | When |
|---|---|
| Theme reveal + start of 24-hour build | **28/11 · 09:30** |
| **Pre-selection submission deadline** (repo + video + report) | **29/11 · 10:00** |
| Announcement of the 8 finalists | 29/11 · TBC |
| Presentation file emailed to ossec@ensi-uma.tn | 29/11 · before our pitch |
| Final pitches + winners announced | **29/11 · 13:00–17:00** |

Submission link and official report template: **to be provided by the organisers** (watch for them).

### Suggested internal schedule (adjust as we go)
| Window | Goal |
|---|---|
| 28/11 09:30–12:00 | Idea locked, objective + metrics written, architecture agreed |
| 28/11 12:00–22:00 | Core audit pipeline working end-to-end on one target type |
| 28/11 22:00–02:00 | Remediation step, UI/report output, evaluation set + script |
| 29/11 02:00–05:00 | Run evaluation on unseen set, collect FP/FN cases, freeze features |
| 29/11 05:00–08:00 | Record demo video (≤ 3:00), write report in template, README + tool list |
| 29/11 08:00–09:30 | Buffer: re-check everything against §11 checklist, submit **early** |
| 29/11 10:00–13:00 | Build slides, rehearse 5-min pitch + live demo, email slides |

---

## 10. Strategic Implications (how to win, derived from the rubric)

- **Innovation (25) + Relevance (25) = half the score.** The idea matters as much as the code. Avoid "LLM reads code and lists vulnerabilities" — every team will think of it.
- **"Not a thin wrapper"**: our own contribution must be identifiable — e.g. our own pipeline/agent design, our own trained/fine-tuned classifier, our own benchmark/dataset, a verify-the-fix loop, a novel combination of techniques.
- **Close the loop**: audit → explain → fix → **re-audit to verify the fix**. Remediation that is *proven* is a strong differentiator in this track.
- **AI auditing AI** is explicitly endorsed by the track text and aligns with the main theme's emphasis on AI-amplified threats — a strong angle.
- **Tunisian grounding** (Darija/Arabic/French, local businesses, local services, e-government, fintech, SMEs without security teams) boosts Relevance & Impact.
- **Evidence is scored, not optional**: build the evaluation set early; keep a held-out "unseen" split we never tune on; log FP and FN cases as they appear.
- **Responsible AI (15)**: address false accusations (a wrong finding = wasted effort or false sense of security), privacy of audited code/data (local models? redaction?), human-in-the-loop before auto-fixes are applied, dual-use risk and how we prevent misuse (only audit owned targets, no exploit generation).
- **Demo must be real**: every scene in the video must be the prototype actually running. Include a clean target that passes without false alarms.
- **Target user must be crisp**: e.g. "Tunisian SME developers without a security team", "teams deploying LLM chatbots", etc.

---

## 11. Final Compliance Checklist (run before submitting)

**Track & rules**
- [ ] Solution is clearly a **Smart Auditing** tool (inspect → identify → explain → remediate).
- [ ] Defensive purpose only; no offensive primary function.
- [ ] Only public / open / synthetic data; no real personal data.
- [ ] All audited targets are owned by us or are public benchmarks run locally.
- [ ] Our own contribution is clearly identifiable vs. pre-trained models used.

**Repo**
- [ ] Full source code pushed.
- [ ] README: purpose + run instructions (tested from a clean clone).
- [ ] List of **all** external models, APIs, datasets (README + report).
- [ ] No secrets / API keys committed.

**Video (≤ 3:00)**
- [ ] Real prototype, no staged results.
- [ ] Threat in action → solution responding → legitimate case untouched → rationale shown.
- [ ] Length checked ≤ 3:00.

**Report (official template)**
- [ ] All 9 sections present, in template format.
- [ ] Verifiable objective with numbers.
- [ ] Evidence: methodology, datasets, results on unseen cases, FP list, ≥ 1 concrete FN with explanation.
- [ ] Limitations + responsible AI (privacy, fairness, false accusations).
- [ ] Future work + realistic deployment path.

**Final**
- [ ] Slides emailed to ossec@ensi-uma.tn **before** pitch, with repo link + video link.
- [ ] Pitch rehearsed to ≤ 5:00, in French or English.
- [ ] Live demo ready (with offline fallback).
- [ ] Whole team present at ENSI.

---

## 12. Project Status

- **Idea locked (28/11):** *Audito* (`audito` CLI) — local AI pre-audit of a repository against the ANCS Référentiel d'Audit v3.1: NetworkX audit graph (+ optional Graphify code layer), RAG over the 93 controls, 3-agent council on local open-weight models (default Qwen3.5-9B via Ollama), S×W×(1−M)×C scoring, report in the ANCS Modèle de rapport v2.1 structure. **The tool proposes fixes but never modifies code.** **Single source of truth: [FINAL_IDEA.md](FINAL_IDEA.md) — read it before any work.** (IDEA.md is superseded.)
- Team: 4 people, ~17 h left at idea lock, **no paid API keys** (local open-weight models only).
- Verified legal facts to reuse (do not invent others): Decree-Law 2023-17 Art. 6 (scope), Art. 7 (≥ once every 12 months), Art. 8 (report to ANCS within 10 days, implement all recommendations), Art. 24–25 (downgrade levels 1–2; 50 000–100 000 TND fine for level 3). Référentiel 3.1 = 93 controls (37/8/14/34), ISO 27002:2022 numbering. Modèle rapport 2.1 = maturity scale 0–5.
- **Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md) — requirements, components, shared Pydantic contract (`preaudit/models.py`, freeze first), project tree, team split, milestones M0–M4.
- Demo laptop measured (28/11 11:10, Kallel): RTX 3050 Laptop 4 GB VRAM, ~24 GB RAM. Generation speed: qwen3.5:9b 4.2 tok/s (73% CPU, too slow); qwen2.5:7b 8.5 tok/s; **qwen3.5:4b 16.6 tok/s** (58% GPU). Real council (`scripts/council_smoke.py`, fast defender, 3 calls): 4B ≈ 100 s per candidate, DB exposure CONFIRMED S90/W1.2/M0/C1 (risk 100), unreachable worker DOWNGRADED M0.7 with the 127.0.0.1 line cited. → **Demo profile on this laptop = `lite` (qwen3.5:4b)**, keep council candidates ≤ 8, pre-run before recording.
- **Task split:** [TASKS.md](TASKS.md) — Swizzy = core & graph (stages 1–5), Kallel = AI & RAG (6–7) + integrator, Louay = verify/score/outputs/CLI (0, 8–10), Azouz = targets/benchmark/README/report/video. Branches `<name>/<area>` → PR into `dev` → `main` at M4 (tag `v1.0-submission`). Milestones: M0 11:00, M1 15:00, M2 21:00, M3 02:00, M4 05:00, submit by 09:30.
- **Next step:** M0 — Kallel pushes skeleton + `models.py` on `dev`, everyone pushes stubs.
- **Dashboard (v1.1.0, locked):** React + Astryx in `dashboard-ui/`, see [dashboard-ui/README.md](dashboard-ui/README.md). The Astryx block below applies to `dashboard-ui/` only; change the dashboard only through a PR Kallel approves.

<!-- ASTRYX:START -->
Astryx v0.7.17 · 90+ components
CLI: run every command as `npx @astryxdesign/cli@0.7.17 <cmd>` (shown below as `astryx ...`).

SETUP (once, in app entry e.g. main.tsx) — without these, components render unstyled:
  import "@astryxdesign/core/reset.css";
  import "@astryxdesign/core/astryx.css";

WORKFLOW — start every page from a template, never from scratch:
1. `astryx build "<idea>"` — names the template to scaffold from and the parts it lacks.
2. `astryx template <name> <path>` — scaffold it; keep its frame, gap and padding; replace the content.
3. `astryx component <Name>` to read props before using one; `astryx template <Block>` prints a block example to read for a part it lacks. Astryx names differ from other libraries: buttons, badges, tokens and tabs take their text in `label` (Text, Heading and Link take children), booleans start with `is` or `has` (`isOpen`, `isDisabled`), and every input takes `value` and `onChange`.
Changing an existing page? Keep it: skip step 2 and add components inside its sections; read a block example when it helps.

RULES:
- No <div> — components handle all layout and spacing.
- Read `astryx docs layout` before changing a template's frame.
- Dense data = rows (Table, List/Item), not Card-wrapped lists. Badge = counts only.
- Style with component props first, then tokens (var(--color-*|--spacing-*|--radius-*)). No raw hex/px. No StyleX/Tailwind compiler here — don't use xstyle/utility classes directly. Some templates use StyleX and need a compiler plugin; see `astryx docs styling-overview`.
- THEMES: palettes and custom colors go through the theme, never :root overrides; so does a denser or roomier app (`editor set <name> spacing tight`), never gap and padding changes page by page. A change to one kind of part (the sidebar, its selected item, the gaps in a form) is a theme change too, not props on one page: `editor how "<ask>"` names the `set … --on <part>` line. No app yet: `astryx experimental theme preview app <dir>` makes a starter app that shows the theme. To make or change a theme (colors, fonts, corners, spacing, a look from a picture), prefer the experimental theme editor over hand-written theme files: `astryx experimental theme editor new <name> --like neutral`, then `editor set <name> <thing> <value>` or `editor how "<what you want>"`; wire it with `astryx theme add <name>`; after each change look at it with `astryx experimental theme editor show <name> --png` (takes pictures of real components) and open the PNGs it writes; a theme change is not done until you have looked at the pictures. In code, extend an imported theme to customize it; `theme eject <slug>` only forks source. See `astryx docs theme`.
- SELF-CHECK: re-read the file; replace any raw <div>/<span>, imported .css/@apply, or hardcoded #hex/px with the component or a token.

`astryx help` lists every command. Key ones beyond the workflow:
  search "<query>"   find any component / hook / doc / template
  discover <words>   integrations you could add
  docs <topic>       getting-started, principles, tokens, theme … (`astryx docs` lists all)
  docs cli           commands and API reference
  docs authoring     build an integration package, and every field it holds
  upgrade --from <old version> --apply   run after a dependency bump
To remove this block, run `astryx init --remove-agents`, which removes it from the agent files at the project root and in the folder you run it in; from any other file it leaves, delete everything from ASTRYX:START to ASTRYX:END.
<!-- ASTRYX:END -->
