# Audit Blanc (`preaudit`): the AI mock audit before your ANCS audit

**TuniHack 12.0 · Track: Smart Auditing** · **Single source of truth.** Everything we build, demo, write and pitch comes from this file.
It replaces `IDEA.md`, `ancs_smartauditing_project_context.md`, `auditgraph_ai_complete_project_blueprint.md` and `final.md`.

> **One-liner:** Run one command inside your repository and get the audit report your ANCS auditor would write, before they write it.
> A council of three open-weight AI agents (Auditor · Defender · Judge) inspects a graph of your code and infrastructure.
> Every finding cites the exact line of code and the exact ANCS control, grounded by retrieval over the official ANCS texts.
> The council throws out its own false positives and proposes a fix for each weakness it confirms.
> **The tool never modifies your code.**
>
> **Hook:** *"Like the bac blanc before the bac: an audit blanc before the ANCS audit."*

---

## 1. Legal grounding (every line verified in the official texts)

| Fact | Source |
|---|---|
| A **mandatory, periodic** security audit applies to the information systems and networks of: telecom operators and ISPs; companies whose networks are interconnected through telecom networks; **hosting and cloud providers**; **companies that automatically process their users' personal data while providing services over telecom networks**; vital digital infrastructures. | Decree-Law 2023-17, **Art. 6** |
| The audit is done by authorised experts **at least once every 12 months**. | Art. 7 |
| The audit report must be sent to ANCS **within 10 days**, and the organisation **must implement all recommendations** in it. | Art. 8 |
| Sanctions: organisations classed level 1–2 can be **administratively downgraded** (Art. 24). Organisations classed level 3 face a fine of **50 000 – 100 000 TND** (Art. 25), for not doing the audit **or for not implementing its recommendations within one year**. | Art. 24, 25 |
| The audit criteria are the **ANCS Référentiel d'Audit v3.1** (18/09/2023), aligned with **ISO/IEC 27002:2022**: **93 controls** in 4 domains. They are 5. Organisational (37), 6. People (8), 7. Physical (14) and 8. Technological (34). Each control lists *Description → Vérifications à effectuer → Moyens de vérification → Preuves*. | Référentiel 3.1 |
| The official **Modèle de Rapport d'Audit v2.1** fixes the report structure. It contains:<br>• results per domain (good practices and vulnerabilities);<br>• a **vulnerability sheet**: Référence, Description, Criticité, Preuve(s), Composante(s) impactée(s), Recommandation;<br>• risk scenarios: impact, complexité d'exploitation, probabilité, gravité;<br>• an **action plan**: Projet, Action, Priorité, Responsable, Charge H/J, Planification;<br>• a **maturity grid scored 0–5** per control: N/A, 0 inexistante … 5 optimisée. | Modèle rapport 2.1, §8–11, Annexes 6 & 9 |
| No SME exemption exists in the Référentiel; it does recognise **compensating controls** ("contrôles compensatoires"). | Référentiel 3.1 |

**Market pain:** organisations in scope pay accredited auditors every year. They discover their gaps *during* the audit, then have one year to fix them under threat of sanctions. Nothing today turns a codebase into ANCS-mapped evidence before the auditor arrives.

---

## 2. Who we audit, and for whom

| | |
|---|---|
| **Target audited** | A software system the user owns: source code, infrastructure-as-code, dependencies and configs, plus optional policy documents. |
| **Primary user** | Tech lead or developer of a Tunisian startup or SME in Art. 6 scope (SaaS, e-commerce, fintech, delivery app, hosting) with **no security team**. |
| **Secondary users** | • RSSI (security officer) preparing the annual audit.<br>• Accredited auditors who want a pre-filled evidence pack.<br>• Incubators (Startup Act) running readiness checks for their startups. |
| **Value** | Know your score before the auditor, fix the cheap gaps first, arrive with evidence, and track the one-year remediation deadline. |

---

## 3. Track compliance (Smart Auditing)

| Track verb | How Audit Blanc does it |
|---|---|
| **Examine a target** | `preaudit` runs inside the user's own repository and builds an audit graph of it |
| **Identify defects** | Deterministic detectors propose candidate findings; the AI council confirms, downgrades or dismisses them |
| **Explain the risk** | Every finding carries:<br>• a plain-language explanation (FR/EN);<br>• the exact `file:line`;<br>• the ANCS control and the *Vérification* it fails;<br>• the attack path in the graph;<br>• a transparent score |
| **Remediate (where feasible)** | Every confirmed finding gets a **proposed** fix (config change, code change, missing procedure) and an action-plan line. The user applies it and re-runs `preaudit` to see the gap close. **The tool itself never writes to the repository.** |

- **Proactive:** it runs before deployment and before the audit, never on live traffic.
- **Defensive only:**
  - it is read-only;
  - it never generates exploit code;
  - it asks for an ownership attestation;
  - it audits local repositories the user controls.
- **What it is not:** a live intrusion detector, a firewall, a pentest tool, or a replacement for the accredited auditor (Art. 7 requires authorised experts).

---

## 4. The pipeline (final)

### 4.1 How the user runs it (CLI, no upload)

There is no web upload. Code never leaves the machine unless the user picks the hosted inference tier (§13), and even then only redacted snippets are sent.

```bash
cd my-startup-repo
preaudit doctor                       # detects GPU/RAM, recommends a model profile, checks Ollama
preaudit run .                        # full audit with the recommended profile
preaudit run . --policy docs/PSSI.pdf # + organisational evidence from a policy document
preaudit run . --profile council+     # choose the model profile (lite | standard | council+ | hosted)
preaudit view                         # opens the local dashboard of the last run
preaudit compare <run-A> <run-B>      # before/after: which findings closed, readiness delta
preaudit run . --ci                   # exit code 1 if a CONFIRMED Critique/Élevée finding exists (extension)
```

All outputs go to `preaudit-out/<run-id>/`:

| File | Contents |
|---|---|
| `rapport_preaudit_ANCS.fr.md` / `.pdf` | The report in Modèle 2.1 structure |
| `findings.json` | Machine-readable findings |
| `graph.json` | The audit graph |
| `dashboard.html` | Self-contained, works offline |
| `council_transcripts/` | The full debate for every finding |

### 4.2 Pipeline diagram

```text
 $ preaudit run .  [--policy PSSI.pdf]  [--profile ...]
        │
 ⓪ ATTESTATION ── "I own or am authorised to audit this repository" (logged with git remote + commit hash)
        │
 ① DISCOVERY ── parser registry: docker-compose.yml, Dockerfile, .env*, requirements.txt,
        │        package.json, nginx.conf, source files (routes, SQL, auth decorators, logging), policy PDF/MD
        ▼
 ② PRIVACY LAYER (local, deterministic) ── secrets detected → value replaced by <REDACTED:type>
        │        (the secret's LOCATION becomes a finding under 8.12; its VALUE never reaches any model)
        ▼
 ③ AUDIT GRAPH (NetworkX, our own code) ─────────────── optional CODE LAYER (Graphify, AST-only edges)
        │   nodes: Internet · services · ports · networks · data stores · dependencies · routes · secrets · policies
        │   edges: EXPOSES · ROUTES_TO · CONNECTS · DEPENDS_ON · READS_SECRET · SHARES_NET · COVERED_BY_POLICY
        ▼
 ④ REACHABILITY & ATTACK PATHS ── every path from "Internet" to a data store / secret / privileged service
        ▼
 ⑤ DETECTORS (deterministic) ── candidate findings, each with evidence file:line + candidate ANCS controls
        │   + dependency CVEs from OSV.dev (free, no key; cached; skipped with a warning when offline)
        ▼
 ⑥ RAG RETRIEVAL (local) ── for each finding: the exact control record(s) from the Référentiel 3.1 knowledge base
        │   + the Modèle 2.1 criticality & maturity scales + matching chunks of the user's policy (if given)
        ▼
 ⑦ AI COUNCIL (open-weight models via Ollama, local)
        │   Auditor ──► Defender (+ graph search tools) ──► Judge  →  strict JSON {verdict, S, W, M, C, …}
        ▼
 ⑧ CITATION VERIFIER + GUARDRAILS (deterministic)
        │   every file:line and quoted snippet exists · every ANCS ID exists in the KB · factor bounds enforced
        ▼
 ⑨ SCORING ── Risk = min(100, S × W × (1 − M) × C) → ANCS criticality → maturity 0–5 → readiness gauge
        ▼
 ⑩ OUTPUTS ── ANCS-format report (FR/EN) · findings.json · dashboard.html · run history for `compare`
```

**Rule: deterministic before probabilistic.** Steps ①–⑤ and ⑧–⑩ are plain code with no model. The models only judge (step ⑦), and their answers are checked by code (step ⑧). This keeps cost and latency under control, makes results reproducible, and is our main defence against hallucination.

### 4.3 Graph engine: NetworkX vs Graphify (decision)

| | **NetworkX** (library) | **Graphify** (`pip install graphifyy`) |
|---|---|---|
| What it is | A Python graph library: we design the node and edge types ourselves | A ready tool that turns a folder into a knowledge graph: tree-sitter AST for code (free, no model), model-based extraction for docs, Leiden community detection, `query` / `path` / `explain` tools, MCP server. Built on NetworkX |
| Security semantics | Ours: ports, networks, exposure, secrets, privilege, reachability from "Internet" | None built in: generic code/doc concepts (modules, functions, calls, imports) |
| Determinism | 100% deterministic | Code edges are deterministic (AST). Doc edges are model-made and tagged EXTRACTED / INFERRED / AMBIGUOUS |
| Sees infra (compose, nginx, ports) | Yes, through our parsers | Not as security facts |
| Sees code structure (route → handler → DB call) | Only what our lightweight scanners extract | Yes, multi-language via tree-sitter |
| Hackathon risk | Low: we control everything | Medium: an external tool to learn and integrate |
| Counts as our contribution | Yes: the typed audit graph and reachability are original work | No: reusing it is fine but must be disclosed |

**Decision: hybrid, NetworkX at the core.**
1. **MVP:** the audit graph is a NetworkX `DiGraph` built by our own parsers. It holds infra, dependencies and routes found by lightweight source scanning. Reachability uses `nx.has_path`, `nx.all_simple_paths` and `nx.descendants` from the `Internet` node.
2. **Code layer (stretch, `--code-graph`):** run Graphify on the repo and import its `graph.json`. Keep **only AST-derived (EXTRACTED) code edges**, map them to `ROUTE → HANDLER → CALLS → DATASTORE` and merge them into the audit graph with `nx.compose`. This is natural because both are NetworkX.
   - It lets the Defender check whether an auth decorator really sits on a route's handler.
   - It is the path to catching IDOR (our honest false negative, §12).
   - We drop the INFERRED edges because a model guessed them, and we need evidence, not guesses.
3. Graphify's own `query` / `path` tools are **not** used as audit evidence. Our verifier only accepts facts traceable to a file line.

### 4.4 RAG: how the agents stay inside the ANCS norms

**Knowledge base** (`kb/`, built once from the official PDFs, French originals kept):

| Source | Record structure |
|---|---|
| Référentiel d'Audit v3.1 | **93 records**, one per control: `{id: "8.22", title, domain, description, verifications[], moyens_de_verification[], preuves[]}` |
| Modèle de Rapport v2.1 | Criticality scale, maturity scale 0–5 (Annexe 6), vulnerability-sheet fields, action-plan fields, risk-scenario fields |
| Compensating controls | Passages of the Référentiel mentioning "contrôles compensatoires" |
| User policy (optional, per run) | `--policy` document split into paragraph chunks; local only; deleted after the run |

**Retrieval (hybrid, local):**
1. **Exact lookup first.** Each detector already maps to candidate control IDs (for example "DB port published" → 8.20, 8.22). Those records are always retrieved. No model is involved, so this cannot hallucinate.
2. **Semantic + keyword search** for everything else and for the policy chunks. It combines `bge-m3` dense embeddings (multilingual, so French control text matches English code facts) with BM25 keyword scores, then takes the top-k.
3. **Role-specific context.** Each agent receives the slice of the norm it needs:

| Agent | What retrieval gives it |
|---|---|
| Auditor | Control description + **"Vérifications à effectuer"** (what the auditor must check) |
| Defender | **"Moyens de vérification" + "Preuves"** (what counts as evidence of compliance) + compensating-control passages + matching policy chunks |
| Judge | Control text + Modèle 2.1 **criticality and maturity scales** + both arguments |

4. **Grounding check.** Every agent output lists the `rag_sources` it relied on (control ID + section). The citation verifier rejects any control ID or quoted control text that is not in the KB.

**Why RAG here is substantive and not decoration:** it makes the AI argue with the regulator's own words and its own verification steps. That is what makes the output read like an ANCS audit sheet and not like a generic scanner warning.

---

## 5. The AI council: 3 agents + 1 deterministic referee

| Role | Job | Hard rules |
|---|---|---|
| **Auditor** (prosecutor) | Argues that the finding is a real gap against a specific Référentiel 3.1 control | • Must cite `file:line`, the quoted snippet, the ANCS control ID and the *Vérification à effectuer* it fails.<br>• Explains impact in words and **never writes exploit code**. |
| **Defender** (defence) | Tries to disprove the finding by **searching** the graph and the policy for a compensating control: internal-only network, port bound to 127.0.0.1, non-root user, TLS terminator, documented procedure… | • May only defend with evidence found in the repo or policy (`file:line` or policy paragraph).<br>• No evidence means it must concede.<br>• No invented exemptions (none exist for SMEs). |
| **Judge** | Weighs both arguments and issues the verdict and the four scoring factors | • Strict JSON only (§6).<br>• Gives a justification for each factor.<br>• Plain-language summary.<br>• Proposed remediation. |
| **Citation Verifier** (code, not AI) | Checks that every cited line exists and matches, every control ID is real, and every factor is within its allowed bounds | • An invalid citation discards the verdict and flags it "unverified".<br>• Zero hallucinated citations reach the report. |

**Defender's tools.** These are deterministic functions the Defender can call; small models get at most 2 tool rounds:
- `find_paths(node)`: is this node reachable from Internet, and through what?
- `neighbors(node, edge_type)`: what networks is it on, and what proxies it?
- `search_config(key)`: is there a `user:`, `127.0.0.1:`, `ssl_certificate`, `limits:` or `restart:` anywhere?
- `search_policy(query)`: the RAG query over the policy chunks.

**Why three agents and not one prompt:** a single model tends to agree with whatever alert it is handed. Splitting prosecution and defence, and forcing evidence on both sides, turns the AI into a precision filter. We **prove** it with an ablation (§12): single model vs council, on the same unseen set.

### 5.1 Models: open-weight, local first

All models below are open-weight and served locally through **Ollama**. Every call uses Ollama structured outputs (`format` = the Pydantic JSON schema) and `temperature = 0`, so answers always parse and runs are repeatable.

| Model | Licence | Local footprint (Q4, approx.) | Why it is in the line-up |
|---|---|---|---|
| **Qwen3.5-9B** (`qwen3.5:9b`), **recommended default** | Apache 2.0 | ~6.6–7.6 GB; 262K native context | Best quality for its size class. Strongly multilingual, so it reads the French Référentiel natively. Fits an 8 GB GPU or 16 GB RAM |
| **gpt-oss-20b** (`gpt-oss:20b`) | Apache 2.0 | ~14 GB download; runs within 16 GB memory (MoE, MXFP4) | Strongest reasoning that still fits a 16 GB machine. Judge on bigger laptops |
| **Foundation-Sec-8B-Reasoning** (Cisco, Llama 3.1 8B base) | Open weights (check card terms before shipping) | ~5–9 GB depending on quantisation (community GGUF builds) | Security-specialised reasoning model. Auditor in the heterogeneous council |
| **Ministral 3 8B** (`ministral-3:8b`) | Apache 2.0 | ~6.0 GB; 256K context | Mistral (French company): very good French. Alternative Defender or French report writer |
| **Gemma 4 26B-A4B** (`gemma4:26b`) | Open weights (Google) | ~16–18 GB total at 4-bit | MoE: fast for its quality. Candidate for our **hosted** tier |
| **bge-m3** (`bge-m3`), embeddings | MIT | 567M params, ~1.2 GB, 8K context | Multilingual dense + sparse retrieval for the RAG |

**Profiles** (`preaudit doctor` picks one from the detected hardware; the user can override):

| Profile | Hardware | Auditor | Defender | Judge |
|---|---|---|---|---|
| `lite` | CPU only, 8–16 GB RAM | Qwen3.5 small model (4B class) | same | same |
| **`standard`** (default, used in the demo) | 8 GB VRAM or 16 GB RAM | **Qwen3.5-9B** | **Qwen3.5-9B** | **Qwen3.5-9B** |
| `council+` | 16–24 GB VRAM / unified memory | Foundation-Sec-8B-Reasoning | Qwen3.5-9B | gpt-oss-20b |
| `hosted` | Any laptop (paid tier, §13) | Our server: larger open-weight models (e.g. Gemma 4 26B-A4B, gpt-oss-120b) | same | same |

**Why one model for all three roles by default:** on one GPU, swapping models between roles costs a reload every call. The roles are separated by **prompts, retrieved context, tools and evidence rules**, not by weights. The heterogeneous `council+` profile, with a different model family per role, reduces correlated errors. We measure whether it is worth the latency in the model benchmark (§12).

**Latency budget.** Only findings that survive the deterministic stage with S ≥ 30 go to the council. Low-severity, unreachable items get a templated explanation. Latency per audit is measured and reported, not promised. The demo video uses a real run; for the live pitch we pre-run and keep a cached result as a fallback.

---

## 6. Judge output and scoring method

### 6.1 The four scoring factors (returned by the Judge, checked by code)

| Factor | Symbol | Scale | What the Judge evaluates | Guardrail enforced by code (step ⑧) |
|---|---|---|---|---|
| Technical Severity | **S** | 0–100 | Base impact if exploited (≈90 RCE / exposed DB, ≈60 missing auth or logging, ≈30 minor header misconfig) | Must stay within the detector's rule band (±15). If the node is **unreachable from Internet** in the graph, S is capped at 40 |
| ANCS Regulatory Weight | **W** | 1.0 or 1.2 | 1.2 if it violates a core control (access, authentication, encryption, network security/segmentation, data leakage, backups, vulnerability management, secure coding); 1.0 for the others | Must match our fixed table: **1.2** = 8.2, 8.5, 8.8, 8.12, 8.13, 8.20, 8.22, 8.24, 8.28 · **1.0** = 8.6, 8.9, 8.14, 8.15, 8.31. *This core/secondary split is our documented choice, not an ANCS category.* |
| Defender Mitigation | **M** | 0.0–1.0 | How much the Defender proved a real compensating control: 0.0 conceded · 0.3 partial / policy-only · 0.7 strong technical mitigation · 1.0 proven false positive | Forced to **0.0** if the Defender's evidence fails verification. Capped at **0.3** if the only evidence is policy text with no matching config |
| Evidence Confidence | **C** | 0.6–1.0 | 1.0 if the Auditor cited an exact config line or deterministic scan result; 0.6–0.8 if inferred from vague policy text | Forced to ≤ 0.8 if no verified `file:line` evidence exists |

### 6.2 The formula (computed by the backend, never by the model)

$$\text{Risk Score (\%)} = \min\Big(100,\; S \times W \times (1 - M) \times C\Big)$$

**Mapping:**

| Risk / M | ANCS criticality | Dashboard |
|---|---|---|
| ≥ 75 | **Critique** | red |
| 50–74 | **Élevée** | red |
| 25–49 | **Moyenne** | amber |
| < 25 | **Faible** | green |
| M ≥ 0.9 | Verdict **DISMISSED** | green; stays visible with the Defender's evidence |
| 0.3 ≤ M < 0.9 | Verdict **DOWNGRADED** | — |

Otherwise the verdict is **CONFIRMED**.

**Worked examples (the demo targets):**

| Finding | S | W | M | C | Risk | Result |
|---|---|---|---|---|---|---|
| Postgres published on `0.0.0.0:5432`, same network as public API | 90 | 1.2 | 0.0 | 1.0 | min(100, 108) = **100** | CONFIRMED · Critique |
| Old library in `worker`, worker on internal network only, bound to 127.0.0.1 (S capped at 40, unreachable) | 40 | 1.2 | 1.0 | 1.0 | **0** | DISMISSED (false positive killed) |
| No logging config; policy says "logs are centralised" but no config proves it | 60 | 1.0 | 0.3 | 0.8 | **33.6** | DOWNGRADED · Moyenne |

### 6.3 Other scores in the report

- **Maturity 0–5 per control** on the official ANCS scale (Annexe 6). Code can only evidence technical practice, so any level above 2 is shown as **"requires documentary evidence"** unless a policy document proves it.
- **Readiness gauge** = share of in-scope controls with no CONFIRMED Critique/Élevée finding, shown per domain. A coverage map always shows the controls we do **not** assess.

### 6.4 Judge JSON (strict schema, Pydantic-validated)

The Judge returns this:

```json
{
  "finding_id": "F-007",
  "node_id": "svc:postgres",
  "verdict": "CONFIRMED",
  "ancs_control": "8.22",
  "ancs_control_title": "Cloisonnement des réseaux",
  "ancs_domain": "8. Mesures technologiques",
  "failed_verification": "Vérifier que les réseaux sont cloisonnés selon les besoins de sécurité…",
  "factors": {
    "S": 90, "S_reason": "Customer database directly reachable; full data exposure if credentials leak.",
    "W": 1.2, "W_reason": "8.22 is a core segmentation control.",
    "M": 0.0, "M_reason": "Defender searched networks, nginx.conf and policy: no allowlist, no internal-only network.",
    "C": 1.0, "C_reason": "Exact line cited and confirmed by deterministic detector D-NET-03."
  },
  "maturity_estimate": 0,
  "evidence": [{"file": "docker-compose.yml", "line": 31, "snippet": "- \"5432:5432\""}],
  "defender_evidence": [],
  "attack_path": ["internet", "svc:nginx", "net:default", "svc:postgres"],
  "auditor_argument": "Database port published on all interfaces; reachable from the Internet node via path P-01; fails the segmentation check of 8.22.",
  "defender_argument": "No compensating control found in config or policy. Conceding.",
  "judge_summary_fr": "Votre base de données clients est joignable depuis Internet. Un auditeur relèvera une vulnérabilité au titre de 8.22.",
  "judge_summary_en": "Your customer database is reachable from the Internet. An auditor will record this as a vulnerability under 8.22.",
  "remediation": {
    "summary": "Remove the public port mapping and attach postgres to an internal-only network.",
    "proposed_patch": "--- a/docker-compose.yml\n+++ b/docker-compose.yml\n@@ -29,4 +29,4 @@\n-    ports:\n-      - \"5432:5432\"\n+    networks:\n+      - backend_internal",
    "priority": "P1",
    "effort_hj": 0.5
  },
  "rag_sources": [{"control": "8.22", "section": "verifications"}, {"control": "8.20", "section": "description"}]
}
```

After step ⑧ the backend adds these fields to the record:

```json
{
  "risk_score": 100,
  "criticality": "Critique",
  "verified": true
}
```

`proposed_patch` is **text in the report only**. It is never applied by the tool.

---

## 7. What the user sees

### 7.1 Dashboard (`preaudit view`, local, offline)
- **Audit graph:** nodes pulse **red** (confirmed), **amber** (downgraded) or **green** (clean / dismissed). Attack paths are drawn from the Internet node.
- **ANCS readiness gauge** plus a **coverage map of the 93 controls**: assessed from code / assessed from policy / requires on-site audit.
- **Finding drawer** (click a node):
  - the council debate (Auditor → Defender → Judge);
  - the cited code lines highlighted;
  - the retrieved ANCS control text;
  - the S/W/M/C factors with their reasons and the formula result;
  - the **proposed fix** as a diff to copy.
- **Compare view** (`preaudit compare`): after the developer applies fixes and re-runs, it shows which findings closed and how the gauge moved.

### 7.2 Report (the deliverable a company keeps)
A pre-filled draft in the **Modèle de Rapport v2.1** structure, in French with an English toggle:

| Report part | Contents |
|---|---|
| §8 | Synthesis |
| §9 | Results per domain: good practices + vulnerabilities with the official sheet fields |
| §10 | Risk scenarios |
| §11 / Annexe 9 | Action plan: Projet, Action, Priorité, Responsable, Charge H/J, Planification, filled from each finding's remediation |
| Annexe 6 | Maturity grid 0–5 |

Every page is watermarked **"Pré-audit — ne remplace pas l'audit réglementaire"**.

---

## 8. Features: MVP / nice-to-have / cut

### MVP (must exist in the demo video)
1. `preaudit run .` CLI with ownership attestation, plus `preaudit doctor` profile detection.
2. Local secret detection and redaction.
3. Audit graph (NetworkX) from:
   - `docker-compose.yml`, `Dockerfile`, `.env`;
   - `requirements.txt` / `package.json`;
   - `nginx.conf`;
   - lightweight source scanning: routes, raw SQL, hardcoded secrets, debug flags, missing auth decorators, missing logging.
4. Reachability and attack paths.
5. Deterministic detectors for the **MVP control set** (§9), plus OSV.dev dependency CVEs.
6. RAG knowledge base of the 93 controls + Modèle 2.1 scales; hybrid retrieval (exact ID + bge-m3 + BM25).
7. Three-agent council on a local open-weight model (`standard` profile), plus the citation verifier and factor guardrails.
8. S/W/M/C scoring, criticality, maturity, readiness gauge.
9. Dashboard: graph, debate drawer, gauge, proposed fixes.
10. ANCS-format report export (Markdown → PDF, FR/EN).
11. `preaudit compare` (before/after two runs).
12. Benchmark script producing the evidence numbers (§12).

### Nice-to-have (only if the MVP is done)
- `--policy` PDF ingestion to evidence a few organisational controls (5.x) with documents.
- Graphify code layer (`--code-graph`).
- `council+` heterogeneous profile.
- Debate streamed live in the dashboard.
- `--ci` mode.
- Remediation tracker against the one-year deadline.

### Cut (out of scope for the hackathon)
- **Applying fixes automatically:** by design, the tool only proposes.
- People (6.x) and Physical (7.x) controls: they need an on-site audit, so they are shown as N/A.
- Live scanning of running systems or networks.
- Full business-logic flaw detection (see the honest false negative).

---

## 9. MVP control set (technological controls auditable from a codebase)

All IDs and titles are verified in Référentiel 3.1.

| ANCS | Title (FR) | What the code/infra can show | W |
|---|---|---|---|
| 8.2 | Droits d'accès privilégiés | Containers running as root, `privileged: true`, shared admin creds | 1.2 |
| 8.5 | Authentification sécurisée | Missing auth on routes, weak JWT secret, no rate limiting on login | 1.2 |
| 8.6 | Dimensionnement | No resource limits, single worker, no autoscaling hints: the **"scalability" weaknesses** | 1.0 |
| 8.8 | Gestion des vulnérabilités techniques | Dependencies with known CVEs (OSV.dev), unpinned versions | 1.2 |
| 8.9 | Gestion des configurations | Debug mode on, default configs, `latest` image tags | 1.0 |
| 8.12 | Prévention de la fuite de données | Secrets committed in repo/.env, PII in logs | 1.2 |
| 8.13 | Sauvegarde des informations | No backup job or volume for data stores | 1.2 |
| 8.14 | Redondance des moyens de traitement | Single instance for critical services, no healthcheck/restart policy | 1.0 |
| 8.15 | Journalisation | No logging config, logs not persisted | 1.0 |
| 8.20 | Sécurité des réseaux | Ports published on 0.0.0.0, no TLS | 1.2 |
| 8.22 | Cloisonnement des réseaux | DB on the same network as public services: the **"design" weaknesses** | 1.2 |
| 8.24 | Utilisation de la cryptographie | Plain HTTP, weak hashing (MD5/SHA1 for passwords) | 1.2 |
| 8.28 | Codage sécurisé | SQL string concatenation, `eval`, unsafe deserialisation | 1.2 |
| 8.31 | Séparation des environnements | Dev/test settings or test data in production configs | 1.0 |

That is **14 of 93 controls** (15%), and we say so openly: this is the slice a machine can audit from code; the rest needs humans.

---

## 10. Use cases

1. **Pre-audit readiness:** a startup runs it 2 months before its annual ANCS audit and fixes the critical items.
2. **Remediation follow-up:** after the official audit, it re-runs monthly and uses `compare` to show progress on the recommendations (Art. 8 obligation, Art. 25 one-year deadline).
3. **Auditor evidence pack:** an accredited auditor imports `findings.json` to pre-fill evidence and save days of work.
4. **CI gate:** block a merge that re-opens a critical gap (extension).
5. **Incubator screening:** an incubator runs it across its portfolio of startups.

---

## 11. Wow factor and 3-minute demo storyboard

**Hook (first 10 s):** *"Every year, Tunisian companies that handle their users' data are legally required to pass a security audit. Most discover their failures on audit day. We built the audit blanc."*

| Time | Scene (all real prototype, nothing staged) | Spec requirement covered |
|---|---|---|
| 0:00–0:20 | Problem: Art. 6/7/25 on screen. A fictional Tunisian e-commerce startup repo (ours) | Threat & parties affected |
| 0:20–1:00 | Terminal: `preaudit run .` → dashboard opens. DB and API pulse red, attack path drawn from Internet, readiness gauge **low** | Threat in action + detection |
| 1:00–1:35 | Click DB → debate: the Auditor cites `docker-compose.yml:31` + the retrieved text of ANCS 8.22. The Defender searches and concedes. The Judge returns S/W/M/C → **Risk 100 · Critique**. The proposed fix is shown as a diff | Rationale behind the decision |
| 1:35–2:05 | **False positive killed live:** the worker's old library is flagged. The Defender finds that it is internal-only and bound to 127.0.0.1, M = 1.0, verdict **DISMISSED**, node stays green. Then a hardened repo runs clean with no alarms | Legitimate case not flagged |
| 2:05–2:35 | The developer applies the proposed fixes **by hand**, re-runs, then `preaudit compare`: nodes turn green and the gauge rises. Export of the French ANCS-format report | Remediation path, verified by re-audit |
| 2:35–3:00 | Evidence numbers (precision, FP rate, council vs single model, local model vs larger model) + one honest failure case | Evidence & candour |

*(The gauge values are whatever the real run produces; we do not script numbers.)*

---

## 12. Evidence plan (report §7)

- **Benchmark set**, split **before** any prompt tuning:

  | Set | Size | Purpose |
  |---|---|---|
  | **Seeded repos** | 8–10 | Small realistic stacks with labelled weaknesses, written by one teammate who never touches the prompts or detectors. The labels are the ground truth |
  | **Hardened twins** | 4–5 | The same stacks fixed, plus tricky mitigations. Measures false positives |
  | **Public intentionally vulnerable projects** | 1–2 | Run locally; candidates to verify: OWASP Juice Shop and similar |

- **Metrics:**
  - precision and recall per control;
  - false-positive rate on the hardened repos;
  - citation validity rate (before and after the verifier);
  - JSON validity;
  - proposed-fix correctness: a blind review of a sample, plus "re-run after the human applies it clears the finding";
  - latency per audit;
  - model calls per audit.
- **Ablation:** detectors only → + graph reachability → + single model → + full council. It shows exactly what each layer adds.
- **Model benchmark:** the same unseen set on `lite` / `standard` / `council+` (and one larger hosted model). It reports F1, FP rate, JSON validity, citation accuracy and median latency. This table also justifies the pricing tiers (§13).
- **Baseline (optional):** the open-source scanners Trivy (`trivy config`) and/or Checkov, run on the same set, to compare false positives and show what ANCS mapping and reachability add.
- **Honest false negative (required):** an IDOR / business-logic flaw, e.g. `/orders/<id>` returns any user's order, that no config or pattern reveals. We explain why the graph cannot see authorisation logic, and how the Graphify code layer plus data-flow analysis would address it.

---

## 13. Responsible AI and limits

- **Not a certification.** A watermark and disclaimer position it as a readiness tool; the legal audit stays with accredited experts.
- **False accusations:**
  - every finding carries verifiable evidence;
  - the Defender, the Judge and the citation verifier exist precisely to avoid flagging innocent code;
  - dismissed findings stay visible with the reason.
- **False reassurance.** A green dashboard does not mean compliant: the coverage map shows the 79 controls we do not assess.
- **Privacy:**
  - local by default: open-weight models on the user's machine;
  - secrets redacted before any model call, even locally;
  - policy documents deleted after the run;
  - hosted tier: only redacted snippets are sent, with no retention.
- **Dual use:** read-only, no exploit generation, ownership attestation, local repositories only.
- **No silent changes.** The tool never modifies the codebase; a human applies every fix.
- **Language fairness.** The report is in French (the language of ANCS documents) with an English toggle, and plain-language summaries for non-experts.
- **Transparency of the score.** The formula and the factor reasons are shown. W's core/secondary split is our own documented choice.

---

## 14. Extensions (future work)

1. Policy and document audit with OCR, to cover organisational controls 5.x.
2. Advisory-to-rule agent: a fresh tunCERT/GHSA advisory becomes a self-tested detection rule ("zero-minute" coverage).
3. Code-level data-flow graph (Graphify code layer + taint analysis) to find business-logic flaws and IDOR.
4. **AI-feature audit:**
   - detect LLM integrations in the codebase (prompt-injection sinks, exposed LLM keys, RAG over personal data);
   - map them to ANCS controls + OWASP LLM Top 10;
   - this links to the main theme's AI-amplified threats.
5. Remediation tracker against the Art. 25 one-year deadline; multi-audit history (Annexe 5, "évaluation du dernier plan d'action").
6. Mapping to ISO 27001 / NIST CSF for export beyond Tunisia.
7. On-prem appliance for banks and administrations.

---

## 15. Stack (decided in detail at the architecture stage)

| Job | Choice |
|---|---|
| CLI | Python, Typer + Rich |
| Pipeline & models | Pydantic v2, PyYAML, asyncio |
| Audit graph | NetworkX (+ Graphify import, stretch) |
| Local LLM serving | Ollama, structured outputs, temperature 0 |
| Council models | Qwen3.5-9B (default); gpt-oss-20b, Foundation-Sec-8B-Reasoning, Ministral 3 8B (profiles) |
| RAG | `kb/controls.json` (93 records) + bge-m3 embeddings + BM25 (e.g. `rank-bm25`) |
| Dependency CVEs | OSV.dev API (free, no key), cached |
| Dashboard | Self-contained HTML + a JS graph library (picked at architecture stage) |
| Report | Jinja2 → Markdown/HTML → PDF |

---

## 16. Business model

### 16.1 Market drivers (Tunisia, verified; caveats stated)

- **Digital base:** the ICT sector weighs about **11% of GDP** (this figure includes telecoms; without telecoms one source says just over 3%). It has about **2,200 active companies** ([Trade Commissioner Service of Canada](https://www.tradecommissioner.gc.ca/fr/infos-marche-industrie/recherche-pays-region/pays/canada-tunisie-exportation/marche-technologies-information-communications.html)). One source cites 40,000+ direct jobs, but job figures vary widely between sources.
- **E-commerce and digital payments:** BCT bulletin n°18, data at **30/09/2026** ([Managers](https://managers.tn/2026/11/10/les-tunisiens-ont-de-plus-en-plus-le-reflexe-du-paiement-digital-selon-la-bct/), [Business News](https://businessnews.com.tn/2026/11/11/paiements-en-tunisie-le-cheque-poursuit-son-recul-les-lettres-de-change-creusent-lecart/1428218/)):
  - **1,552 active merchant sites** (+27.6%);
  - **18 million e-payment transactions** in nine months (+27%) worth **1.23 billion TND** (+24.1%);
  - **719,000 mobile wallets** (+53.3%).

  Every one of these merchants processes customer data over networks, which is Art. 6 scope.
- **Ecosystem momentum vs. scarce cash:**
  - StartupBlink 2026 ranks Tunisia **2nd in North Africa** (84th globally), with the region's highest growth, reported as **36.6%** ([L'Économiste Maghrébin](https://www.leconomistemaghrebin.com/?p=670208), [Morocco World News](https://www.moroccoworldnews.com/2026/06/323884/morocco-ranks-90th-globally-in-startup-ecosystem-index-2026/)).
  - Tunisian startups raised only **$39M across 17 deals in 2025** ([African Manager](https://en.africanmanager.com/?p=261332); another report says $42M).
  - Expensive manual compliance consulting is out of reach for most early teams.
- **Startup Act reform:**
  - On **19/11/2026** the ICT ministry reported a review of ~**1,400 Startup Labels** granted since 2018 ([Mosaïque FM](https://www.mosaiquefm.net/fr/national-tunisie/1537379/startups-seuls-160-labels-maintenus-sur-1-400-attribues-depuis-2018), [Tustex](https://www.tustex.com/economie-actualites-des-societes/startup-162-labels-retires-vers-une-revision-du-cadre-et-de-l-acces-aux-marches-publics)).
  - The press **conflicts** on the outcome: "~160 kept" vs "162 withdrawn".
  - The ministry is preparing a revision of the Startup Act and of the public-procurement decree so startups can deal directly with administrations. **It is not adopted yet.**
  - *Our hypothesis:* startups selling to the public sector will be asked to show security readiness.
- **Fintech regulation:**
  - **BCT Circular 2026-10** (25/09/2026) on payment institutions replaces circular 2018-16 ([La Presse](https://www.lapresse.tn/2026/09/27/bct-de-nouvelles-regles-pour-les-etablissements-de-paiement/), [Managers](https://managers.tn/2026/09/28/circulaire-sur-les-etablissements-de-paiement-la-bct-publie-une-version-rectifiee/)).
  - It consolidates governance, risk management and internal control, and separates client funds from own funds.
  - It is a demand driver for fintech readiness. *(It does not, per press coverage, prescribe network segmentation; we do not claim it does.)*
- **Funding channel:** ANAVA (fund of funds) targets **230 beneficiary startups by 2027** through its portfolio funds ([The Condia](https://thecondia.com/anava-fund-tunisia-startup-investment); single source).
- **Cybersecurity market size:** estimates **disagree**. One source gives **US$42.5M** (2025 forecast, [PowerDMARC](https://powerdmarc.com/tunisia-dmarc-adoption-report/)); another gives US$39.5M (2024) → US$53.8M (2029) at 6.4% CAGR ([Nucamp](https://www.nucamp.co/blog/coding-bootcamp-tunisia-tun-tunisia-cybersecurity-job-market-trends-and-growth-areas-for-2025)). We use **US$40–54M** as a range, not a point figure.

### 16.2 Market segments

| # | Segment | Role | Why they buy |
|---|---|---|---|
| 1 | **Young & early-stage startups** (active Startup Labels, incubator cohorts) | Acquisition engine: **free tier** | Cash-strapped; adopt the free local CLI as a dev habit; convert when they scale, raise funds or bid on public contracts |
| 2 | **Revenue-generating e-commerce, SaaS & digital SMEs** (the 1,552 active merchant sites, the ~2,200 ICT firms) | **Primary paying market** | They process customer data and payments over networks, so they are in Art. 6 scope. A yearly licence is cheap insurance against a failed audit and Art. 24–25 sanctions |
| 3 | **Fintechs, payment institutions, funded scale-ups** | **High-value market** | New BCT Circular 2026-10 governance/risk requirements + ANCS 8.22 segmentation. They need on-prem, CI gating and remediation tracking |
| 4 | **Channel partners:** ANCS-accredited audit firms, incubators, VC funds | **Force multipliers** (B2B2B) | Auditors use `findings.json` as a pre-filled evidence pack; incubators and funds buy portfolio licences, which lowers our customer-acquisition cost |

### 16.3 Pricing: open-core, priced by **who runs the AI**

The core idea is that the customer chooses where the models run:
- **Customers with the hardware** (a GPU with ≥ 8 GB VRAM, or 16+ GB RAM / unified memory) run the open-weight council **on their own machine**. We bear no inference cost, so the price is **lower** and their code never leaves the building.
- **Customers without strong hardware** use **our hosted open-weight models**, which are larger and faster. We pay for the GPUs, so the price is **higher**.
- `preaudit doctor` recommends the right option from the detected hardware.

| Tier | Who | Where the AI runs | Price (TND / year) | Included |
|---|---|---|---|---|
| **Community** | Students, solo devs, young startups | **Local** (their hardware) | **0** | CLI, audit graph, OSV.dev CVEs, local council (`lite` / `standard`), dashboard, basic report |
| **Pro Local** | SMEs / startups **with** capable hardware | **Local** (their hardware) | **1,200** | Everything in Community, plus:<br>• full ANCS Modèle 2.1 report export (FR/EN);<br>• `compare` history;<br>• CI gate (`--ci`);<br>• `council+` profile;<br>• policy ingestion;<br>• remediation tracker;<br>• updates of the control KB and detectors |
| **Pro Hosted** | SMEs / startups **without** capable hardware | **Our servers** (larger open-weight models) | **1,800** | Everything in Pro Local, plus:<br>• hosted inference with a fair-use quota of audits per month;<br>• faster audits;<br>• no GPU needed.<br>Only redacted snippets leave the machine, with no retention |
| **Enterprise On-prem** | Fintechs, hosting providers, banks | **Customer infrastructure** | **6,000** (up to 15 repos) | Multi-repo portfolio dashboard, on-prem deployment support, custom policy ingestion, white-label auditor evidence pack |
| **Enterprise Hosted / Partner** | Incubators, VC portfolios, audit firms | **Our dedicated instance** | **9,000** (up to 15 repos) | Same as Enterprise On-prem, on a dedicated hosted instance, with portfolio licences for partner cohorts |

Hosted prices are set so that GPU cost per audit stays well below the margin. **Cost per audit is measured** from the benchmark's tokens-per-audit figure before prices are final.

### 16.4 TAM / SAM / SOM (Tunisia, bottom-up; the counts are our estimates)

| Metric | Scope (Tunisia) | Volume | Avg. annual value | Annual market |
|---|---|---|---|---|
| **TAM** | All organisations plausibly in Art. 6 scope: ICT firms, active e-commerce sites, startups, hosting providers, fintechs, banks, telecoms, digitised SMEs | ~5,500 orgs *(estimate)* | ~2,500 TND | **~13.75M TND** (~US$4.4M, ≈10% of the US$40–54M cyber market range) |
| **SAM** | Tech-enabled organisations maintaining their own repositories / containerised infra (de-duplicated) | ~2,500 orgs *(estimate)* | ~2,000 TND | **~5.0M TND** (~US$1.6M) |
| **SOM (Y1–Y2)** | The paying accounts below + 300+ free Community teams, through 2–3 incubators/funds and 2–3 accredited audit firms | 95 paying accounts | ~2,305 TND blended | **~219K TND ARR** (~US$70K) |

The 95 paying accounts in the SOM break down as follows:

| Tier | Accounts | Price (TND / year) | ARR (TND) |
|---|---|---|---|
| Pro Local | 50 | 1,200 | 60,000 |
| Pro Hosted | 30 | 1,800 | 54,000 |
| Enterprise On-prem | 10 | 6,000 | 60,000 |
| Enterprise Hosted | 5 | 9,000 | 45,000 |
| **Total** | **95** | | **219,000** |

**Growth path:** 500K+ TND ARR in year 3, then regional expansion through ISO/IEC 27002:2022 mapping (North and Francophone Africa), since the Référentiel already follows ISO 27002 numbering.

### 16.5 30-second jury pitch (market and business model)

> *"Tunisia's digital economy is growing fast: 1,552 active merchant sites processed 1.23 billion dinars of e-payments in nine months, and every one of them handles customer data, so the law requires a yearly security audit. Yet startups raised only 39 million dollars in all of 2025, and they cannot pay consultants to prepare. Audit Blanc is open-core. It's free when you run our open-weight AI on your own machine, 1,200 dinars a year for the full ANCS report on your own hardware, and 1,800 if you'd rather use our hosted models. Fintechs, auditors and incubators get enterprise and partner packs. That's a 5-million-dinar market in Tunisia today, and an ISO 27002 path to the rest of Africa."*

---

## Appendix A: Decisions that changed from the earlier drafts

| Topic | Before | **Final** |
|---|---|---|
| Entry point | Web upload / zip | **CLI inside the repo** (`preaudit run .`), local dashboard; no upload |
| Graph engine | NetworkX (one draft), unspecified (other) | **NetworkX core**; Graphify as an optional AST code layer (EXTRACTED edges only) |
| Models | Groq/Gemini free cloud tiers | **Open-weight, local via Ollama**; default Qwen3.5-9B; hardware profiles; hosted open-weight tier for paying users |
| RAG | "RAG on controls" | **Hybrid retrieval** (exact ID + bge-m3 + BM25), **role-specific** context, `rag_sources` verified |
| Score | Reachability formula / LLM % | **S × W × (1−M) × C**, factors from the Judge, **bounded by code**; reachability caps S |
| Fixing | Apply fix + re-audit in sandbox | **No direct fixing**: proposed patch in the report; human applies it; `compare` verifies on re-run |
| Defender evidence | Policy **or SME exemption** | **Repo/policy evidence only**: no SME exemption exists |

## Appendix B: Claims checked

| Claim | Status |
|---|---|
| Audit "annual", "for banks, telecoms…" | Annual ✅ (Art. 7); scope = exact Art. 6 list (§1) |
| Fines 50,000–100,000 TND | ✅ **level 3 only**; levels 1–2 → downgrade |
| 93 controls, ISO 27002:2022, 4 domains | ✅ 37 + 8 + 14 + 34 |
| BCT Circular 2026-10 | ✅ **exists** (25/09/2026, payment institutions). ⚠️ The earlier "not found" in IDEA.md was wrong. ❌ Its link to *network* segmentation is not supported by press coverage |
| 38.95% intrusions H1 2026 | ❌ not found: removed |
| 336 tunCERT advisories "H1 2026" | ⚠️ the source says **H1 2025** |
| 558,000 cyberattacks in 2025 | ⚠️ press citing ANCS; other official figures differ (57,430 for H1 2025) |
| ICT 11% GDP / 2,200 firms | ✅ (11% includes telecoms) |
| BCT data 1,552 sites / 18M e-payments / 1.23bn TND / 719,000 wallets | ✅ BCT bulletin n°18, 30/09/2026 |
| "TikTak PRO 3M orders" | ❌ not found: removed |
| StartupBlink 2nd in North Africa, +36.6% | ✅ (84th globally); ❌ "26.6% global average" and "$2.75B ecosystem value" not found: removed |
| $39M across 17 deals in 2025 | ✅ (another report: $42M); ❌ "funding froze in H1 2026" not found: removed |
| "Startup Act 2.0" announced 19/11/2026 | ⚠️ a revision is **being prepared**, not adopted; "2.0" is not an official name; label counts conflict in the press |
| Cyber market $42.5M, 10% CAGR 2025–2031 | ⚠️ $42.5M is a single-source 2025 forecast; 10% CAGR not found → range US$40–54M |
| ANAVA 230 startups by 2027 | ⚠️ single source |
| 53 Startup Support Organisations | ❌ not verified: removed |

## Sources

**Legal and ANCS:**
- [Decree-Law 2023-17](https://www.ancs.tn/sites/default/files/D%C3%A9cret-loi2023_17-fr.pdf)
- [ANCS Référentiel d'Audit v3.1](https://www.ancs.tn/sites/default/files/2024-04/Referentiel_Audit%203.1.pdf)
- [ANCS Modèle de Rapport v2.1](https://www.ancs.tn/sites/default/files/2024-04/Modele%20rapport%202.1.pdf)

**Models:**
- [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)
- [gpt-oss-20b on Ollama](https://ollama.com/library/gpt-oss:20b)
- [Foundation-Sec-8B-Reasoning](https://huggingface.co/fdtn-ai/Foundation-Sec-8B-Reasoning)
- [Ministral 3 on Ollama](https://ollama.com/library/ministral-3)
- [Gemma 4 docs](https://ai.google.dev/gemma/docs/core)
- [bge-m3 on Ollama](https://ollama.com/library/bge-m3)

**Data:**
- [OSV.dev](https://osv.dev)

**Market:** see the links inline in §16.1.

**Threat context:**
- [558,000 attacks (press citing ANCS)](https://www.webmanagercenter.com/2026/06/05/567792/leconomie-tunisienne-sous-le-feu-des-hackers-lancs-sonne-lalarme-face-a-550-000-cyberattaques/)
- [57,430 attacks H1 2025 & 336 advisories](https://www.lapresse.tn/2025/10/08/57-430-cyberattaques-ont-ete-enregistres-en-tunisie-au-premier-semestre-2025/)
- [Veracode 2025: 45% of AI-generated code flawed](https://www.veracode.com/press-release/ai-generated-code-poses-major-security-risks-in-nearly-half-of-all-development-tasks-veracode-research-reveals/)
