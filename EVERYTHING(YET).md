# Audit Blanc (`preaudit`) — Locked Final Specification

> **Status:** LOCKED — Single source of truth for teammates and AI coding assistants (Claude Code).
>
> **Hackathon:** TuniHack 12.0 (ENSI, Tunisia) · **Track 4.3: Smart Auditing** (Strictly defensive, pre-deployment, read-only).
>
> **Pitch Hook:** *"Like the bac blanc before the bac — an **Audit Blanc** before the ANCS audit."*
>
> **One-Liner:** `cd` into your codebase, run `preaudit`, and get the exact audit report your ANCS auditor would write—before they write it. A deterministic attack-surface graph plus a 3-agent AI Council (**Auditor · Defender · Judge**) grounded in **ANCS Référentiel v3.1** and real-time threat intelligence exposes chained flaws, kills its own false positives, and verifies every citation.

## 1. Legal Grounding & Verified 2026 Tunisian Market Context

### 1.1 Official Legal Framework (Verified in Official Texts)

| Fact | Legal / Official Source |
| ----- | ----- |
| Mandatory, periodic security audit applies to: telecom operators & ISPs; companies with networks interconnected through telecom networks; **hosting & cloud providers**; **companies automatically processing users' personal data while providing services over telecom networks**; vital digital infrastructures. | Decree-Law 2023-17, **Art. 6** |
| Audit must be performed by authorised experts **at least once every 12 months**. | Decree-Law 2023-17, **Art. 7** |
| Audit report must be sent to ANCS **within 10 days**, and the organisation **must implement all recommendations**. | Decree-Law 2023-17, **Art. 8** |
| Sanctions for failing to conduct the audit or implement recommendations within one year: **administrative downgrade** for Level 1–2 organisations (**Art. 24**); **50,000 – 100,000 TND fine** for Level 3 organisations (**Art. 25**). | Decree-Law 2023-17, **Art. 24–25** |
| Audit criteria: **ANCS Référentiel d'Audit v3.1** (18/09/2023), aligned with **ISO/IEC 27002:2022** — **93 controls** across 4 domains: Organisational (37), People (8), Physical (14), Technological (34). No SME exemption exists, but **compensating controls** (*contrôles compensatoires*) are recognised. | ANCS Référentiel v3.1 |
| Official report template: **Modèle de Rapport d'Audit v2.1** — domain results, structured vulnerability sheets (*Référence, Description, Criticité, Preuve(s), Composante(s) impactée(s), Recommandation*), risk scenarios, action plan, and **0–5 maturity grid** (Annexe 6). | ANCS Modèle de Rapport v2.1 |

### 1.2 Verified 2026 Tunisian Cyber-Threat & Regulatory Reality

* **Intrusion & Unsecure Access Is #1 in Tunisia (H1 2026):** Official ANCS statistics (*1er Semestre 2026*, published July 20, 2026 on `ancs.tn`) record **657,540 cyber incidents** in H1 2026, with **intrusion / unsecure access (`intrusion/accès non sécurisé`) at 38.95%**—surpassing phishing (**33.98%**) as the top handled incident category.
* **The tunCERT Advisory Gap:** ANCS/tunCERT published **336 security advisories** in H1 2026 (following **557,793 declared incidents** and 563 advisories across full-year 2025). Small Tunisian dev teams lack a security analyst to manually map daily bulletins to their Docker and package stacks.
* **Fintech & Payment Segregation (BCT Circular n° 2026-10, Sept 25, 2026):** The Central Bank of Tunisia mandates an **annual ANCS-certified cybersecurity audit** for payment institutions and **strict IT system segregation** (*"Assurer un cloisonnement strict entre les systèmes d'information"*) with third-party partners.

## 2. Locked Architectural Decisions

1. **Hybrid Auditing Scope (Paths + Standalone ANCS Compliance):** Run deterministic `NetworkX` reachability and multi-hop attack-path discovery first to catch chained exploits and prune unreachable false positives; evaluate standalone ANCS compliance gaps (logging, backups, TLS) deterministically and batch ambiguous policy checks.
2. **Strictly Read-Only Detection (No Auto-Patching):** Focus on uncovering, proving, and explaining flaws before exploitation. Never auto-modify user configs; provide concise, copyable read-only remediation recommendations aligned with *Modèle de Rapport v2.1*.
3. **Real-Time Threat Intel + Official ANCS Ground Truth:** Combine live **OSV.dev**, **FIRST EPSS**, **CISA KEV**, and the **Zero-Minute Advisory URL Hook** (`preaudit ingest <URL>`) with the **14 verified ANCS Référentiel v3.1** technological controls.
4. **CLI-First (`preaudit`) + Auto-Opened Interactive HTML Report:** Zero-config Python CLI (`Typer` + `Rich`) run inside the user's repo, auto-launching a self-contained `preaudit_report.html` (`PyVis` topology graph + collapsible Council Debate cards), exporting an ANCS v2.1 Markdown report (FR/EN), and supporting `--ci` exit codes.
5. **Universal Config Auto-Discovery + Local Secret Redaction:** An extensible Parser Registry auto-discovers containers, dependencies, web/cloud configs, and optional `policy.txt`/`.md`. Local regex redaction strips raw passwords/keys into `<REDACTED_SECRET_DETECTED>` *before* any LLM call (the secret's *location* becomes a finding; its *value* never leaves the machine).
6. **3 Separate AI Council Agents + Deterministic Citation Verifier (Latency-Safe):** Keep **Auditor**, **Defender**, and **Judge** strictly separate to prevent confirmation bias, kept fast (<6s per path) via deterministic reachability pruning, compact scoped JSON packets, `asyncio.gather`, and **heterogeneous model routing** across rate-limit buckets / local Ollama.

## 3. End-to-End Pipeline Architecture

```text
================================================================================
        LAYER 1: AUTO-DISCOVERY, PARSING & LOCAL SECRET REDACTION
================================================================================
  [CLI: `cd my-repo && preaudit`]               [CLI: `preaudit ingest <URL>`]
  Extensible Parser Registry discovers:         Fetches fresh advisory text:
  • Tier 1: docker-compose.yml, Dockerfile,     • tunCERT / GHSA / CVE URL
            .env, requirements.txt,             • httpx + BeautifulSoup4
            package.json, composer.json,
            optional policy.txt/.md
  • Tier 2: nginx.conf, iam_policy.json,
            K8s YAML, Terraform (*.tf)
               │                                            │
               ▼                                            ▼
     ┌─────────────────────┐                      ┌───────────────────┐
     │ Local Secret        │                      │ Advisory Fetcher  │
     │ Redaction (Regex)   │                      │ (httpx + BS4)     │
     │ Location -> Finding │                      └─────────┬─────────┘
     │ Value -> <REDACTED> │                                │
     └─────────┬───────────┘                                │
===============│============================================│===================
               │    LAYER 2: REAL-TIME INTEL + ANCS KB      │
===============│============================================│===================
               │                                            ▼
               │                                 ┌─────────────────────────┐
               │                                 │ Rule-Synthesis Agent    │
               │                                 │ (LLM + Self-Test Loop)  │
               │                                 └────────────┬────────────┘
               │                                              │ Appends rule
               ▼                                              ▼
     ┌─────────────────────┐                     ┌─────────────────────────┐
     │ Live Intel Sync     │◄──── Queries ──────►│ Hybrid Rule Store       │
     │ • OSV.dev Batch API │                     │ • ancs_controls.json    │
     │ • FIRST EPSS API    │                     │   (14 ANCS v3.1 rules)  │
     │ • CISA KEV Feed     │                     │ • live_rules.json       │
     └─────────┬───────────┘                     └────────────┬────────────┘
               │                                              │
===============│==============================================│=================
               │     LAYER 3: DETERMINISTIC GRAPH ENGINE      │
===============│==============================================│=================
               └──────────────────────┬───────────────────────┘
                                      ▼
                       ┌─────────────────────────────┐
                       │   Attack-Surface Graph      │
                       │   (NetworkX DiGraph)        │
                       │   1. Unified IR -> Graph    │
                       │   2. Reachability Pruning   │
                       │   3. Multi-Hop Path Finder  │
                       │   4. Standalone ANCS Checks │
                       │   5. Composite Risk Scorer  │
                       └──────────────┬──────────────┘
                                      │ Top-K Reachable Redacted JSON Packets
======================================│=========================================
         LAYER 4: 3-AGENT AI COUNCIL + DETERMINISTIC CITATION VERIFIER
======================================│=========================================
                                      ▼
        ┌──────────────────────────────────────────────────────────┐
        │   Parallel per Reachable Path (`asyncio.gather`)         │
        │   1. AUDITOR (Red)    -> Proves risk + exact file:line   │
        │   2. DEFENDER (Blue)  -> Searches graph/policy for fix   │
        │   3. JUDGE            -> Issues verdict + 0–5 maturity   │
        └─────────────────────────────┬────────────────────────────┘
                                      ▼
                       ┌─────────────────────────────┐
                       │ CITATION VERIFIER (Python)  │
                       │ Rejects any verdict whose   │
                       │ file:line, snippet, or ANCS │
                       │ control ID does not exist   │
                       └──────────────┬──────────────┘
                                      │
======================================│=========================================
         LAYER 5: CLI OUTPUT, INTERACTIVE HTML & ANCS v2.1 REPORT
======================================│=========================================
  • Rich Terminal Summary Table + Live Pipeline Trace
  • Auto-opened `preaudit_report.html` (PyVis Graph + Council Debate Drawers)
  • ANCS Modèle v2.1 Report (`preaudit_report_ancs.md`, FR/EN) + JSON
  • CI Mode (`preaudit --ci`): exits code 1 on any CONFIRMED High/Critical path
```

### 3.1 Deterministic Scoring & Official Maturity Rules

1. **Path Risk Score ($0\text{--}100$):**
   $$\text{Risk} = \min\left(100,\; 0.35 \cdot \text{Reachability} + 0.30 \cdot \text{Severity}_{\text{CVSS/EPSS}} + 0.20 \cdot \text{Privilege} + 0.15 \cdot \text{BlastRadius}\right)$$
   *(Unreachable from the `Internet` node $\rightarrow$ multiplied by $0.3$ before council review.)*
2. **ANCS Criticality:** *Faible / Moyenne / Élevée / Critique* (per official vulnerability sheet).
3. **Maturity Grid ($0\text{--}5$, Annexe 6):** Code/config analysis can only evidence technical practice up to **Level 2**. Levels $3\text{--}5$ ("defined / controlled / optimised") are explicitly marked *"requires documentary/on-site evidence"* unless corroborated by `policy.txt`.
4. **Readiness Gauge:** Percentage of the 14 in-scope technological controls with zero `CONFIRMED` High/Critical findings (clearly displaying that the other 79 controls require organisational/physical/human audit).

## 4. MVP Control Set (14 Verified ANCS Référentiel v3.1 Controls)

| ANCS ID | Official Title (FR) | What `preaudit` Inspects Deterministically |
| ----- | ----- | ----- |
| **8.2** | Droits d'accès privilégiés | `user: root`, `privileged: true`, IAM wildcard `"*"` |
| **8.5** | Authentification sécurisée | Exposed `/admin` routes without auth, weak/default credentials |
| **8.6** | Dimensionnement | Missing container CPU/memory limits, single-worker bottlenecks |
| **8.8** | Gestion des vulnérabilités techniques | Live OSV.dev / EPSS / CISA KEV CVEs, unpinned package versions, live synthesized rules |
| **8.9** | Gestion des configurations | Debug mode enabled, `:latest` image tags, exposed `.env` |
| **8.12** | Prévention de la fuite de données | Hardcoded secrets/keys committed in configs or `.env` (location flagged, value redacted) |
| **8.13** | Sauvegarde des informations | Missing backup volume/job config or backup policy |
| **8.14** | Redondance des moyens de traitement | Single instance for critical services, missing healthcheck/restart policy |
| **8.15** | Journalisation | Missing logging driver or log persistence configuration |
| **8.20** | Sécurité des réseaux | Public `0.0.0.0` port bindings, missing TLS termination |
| **8.22** | Cloisonnement des réseaux | Database sharing flat default network with public-facing services (directly tied to BCT 2026-10) |
| **8.24** | Utilisation de la cryptographie | Plain HTTP endpoints, unencrypted DB connections |
| **8.28** | Codage sécurisé | Dangerous runtime flags (`eval`/debug hooks) or vulnerable framework settings |
| **8.31** | Séparation des environnements | Dev/test settings or test fixtures present in production configs |

## 5. The 3-Agent AI Council + Deterministic Referee

All inputs are **100% auto-assembled in memory** by `auditgraph/pipeline.py` as compact, redacted JSON packets.

| Seat | Role & Responsibility | Hard Evidence Constraints |
| ----- | ----- | ----- |
| **Agent 1: Auditor (Red)** | Builds the risk case for a reachable path against a specific ANCS v3.1 control & CWE. | Must cite exact `file:line`, quoted snippet, and ANCS control ID. Explains risk in plain language—**never generates exploit code** (defensive-only rule). |
| **Agent 2: Defender (Blue)** | Actively challenges false positives by checking the scoped graph, config snippets, and optional `policy.txt` for mitigating/compensating controls (`127.0.0.1`, `read_only: true`, non-root, isolated network, documented WAF/VPN). | **Cannot invent excuses or SME exemptions** (none exist in Référentiel v3.1). Must cite concrete `file:line` or policy evidence; otherwise must concede. |
| **Agent 3: Judge** | Weighs Auditor vs. Defender arguments and issues the final ruling. | Strict Pydantic JSON: `CONFIRMED / DOWNGRADED / DISMISSED_FALSE_POSITIVE`, criticality, maturity ($0\text{--}2$ or N/A), plain-language summary, and read-only remediation hint. |
| **Citation Verifier (Python)** | Deterministic post-check on Judge output. | Verifies every cited `file:line`, snippet substring, and ANCS ID exists in the parsed input. Invalid citation $\rightarrow$ verdict rejected & flagged `UNVERIFIED`. Zero hallucinated citations reach the report. |
| **Agent 4: Rule Synthesizer (On-Demand Hook)** | Triggered only by `preaudit ingest <URL>`. Converts fresh tunCERT/GHSA/CVE prose into a `SynthesizedRule` + vulnerable/safe test fixtures. | Python self-tests the rule against both fixtures (up to 2 auto-retries) before saving to `data/live_rules.json` and immediately re-auditing. |

## 6. Two-Part Evidence & Benchmarking Plan (TuniHack Report §7)

`benchmark/run_eval.py` evaluates **12–15 unseen test repositories** split *before* prompt tuning:

* **Seeded Vulnerable Repos (6–8):** Realistic stacks (including a Tunisian e-commerce/payment checkout stack) with labelled flaws.
* **Hardened Twins (4–5):** Fixed versions + tricky safe cases (vulnerable library inside an unreachable `127.0.0.1` isolated container, or policy-mitigated service) to measure **False Positive Rate**.
* **Honest False Negative Case (1–2):** An application-level business-logic IDOR (e.g., `/orders/<id>` missing ownership check) invisible to infra/dependency graphs—candidly reported and explained in §7 & §8.

### Table A: Architectural Ablation Study (Constant Model, Adding Layers)

| Pipeline Configuration | Precision | Recall | False Positive Rate | Citation Validity (%) |
| ----- | ----- | ----- | ----- | ----- |
| 1. Baseline Deterministic Scanner (Trivy / Checkov) | *Eval* | *Eval* | *High* | N/A |
| 2. Our Parsers + `NetworkX` Reachability Pruning | *Eval* | *Eval* | *Medium* | 100% |
| 3. + Single-LLM Auditor (No Defender / No Judge) | *Eval* | *Eval* | *Medium–High* | $<100\%$ |
| 4. + Full 3-Agent Council (`Auditor -> Defender -> Judge`) + Citation Verifier | **Target Best** | **High** | **Target Lowest** | **100%** |

### Table B: Model-in-the-Council Benchmark (Homogeneous vs. Local vs. Heterogeneous)

Powered by `auditgraph/ai/llm_client.py` (supports Ollama grammar-constrained JSON `format` + OpenAI-compatible Cloud APIs):

| Council Configuration | Auditor (Red) | Defender (Blue) | Judge | F1 / FPR | JSON Validity | Latency | Privacy |
| ----- | ----- | ----- | ----- | ----- | ----- | ----- | ----- |
| **Cloud Homogeneous** | `Gemini 2.5 Flash` | `Gemini 2.5 Flash` | `Gemini 2.5 Flash` | *Eval* | *Eval* | *Eval* | Cloud (Redacted) |
| **Fast Open-Weight Cloud** | Groq `gpt-oss-20b` | Groq `qwen3.8-27b` | Groq `gpt-oss-120b` | *Eval* | *Eval* | *Eval* | Cloud (Redacted) |
| **100% Local On-Prem (8 GB)** | Cisco `Foundation-Sec-8B-Reasoning` | `Qwen3.5-9B` (or `Ministral 3 8B`) | `Qwen3.5-9B` | *Eval* | *Eval* | *Eval* | **100% Offline** |
| **Hybrid Specialist** | `Foundation-Sec-8B` (Local) | `Ministral 3 8B` (Local) | `Gemini 2.5 Flash` (Cloud) | *Eval* | *Eval* | *Eval* | Hybrid (Redacted) |

*(Optional CPU-only local fallback: `Qwen3.5-4B` via Ollama.)*

## 7. 3-Minute Demo Video Storyboard (All Live Prototype)

| Time | Scene | Spec Requirement Covered |
| ----- | ----- | ----- |
| **0:00 – 0:25** | Hook (*"Audit Blanc before the ANCS audit"*), Decree-Law 2023-17 (Art. 6/7/25), ANCS H1 2026 (38.95% intrusion), BCT 2026-10. | Threat & Tunisian impact |
| **0:25 – 1:10** | `cd tunisian-shop-api && preaudit` $\rightarrow$ Rich terminal trace + auto-opened `PyVis` HTML graph; DB & API pulse **Red** along attack path `Internet -> 8000 -> API -> DB`; Readiness Gauge **36%**. | Threat in action + detection |
| **1:10 – 1:45** | Click DB path $\rightarrow$ show **Auditor** (`docker-compose.yml:31` + ANCS `8.22`), **Defender** (checked network & policy, conceded), **Judge** (`CONFIRMED Critique`), verified by Citation Verifier. | Rationale behind decision |
| **1:45 – 2:15** | **False positive killed live:** `analytics-worker` has an old library, Defender proves it is bound to `127.0.0.1` on an internal network, Judge **dismisses** $\rightarrow$ stays **Green**. Then run `preaudit` on a hardened stack $\rightarrow$ clean pass. | Legitimate case not flagged |
| **2:15 – 2:40** | **Zero-Minute Hook:** Run `preaudit ingest <FRESH_ADVISORY_URL>` $\rightarrow$ self-tested rule added $\rightarrow$ graph refreshes live. Show exported French **ANCS Modèle v2.1** Markdown report. | Real-time adaptability & deliverable |
| **2:40 – 3:00** | Flash **Table A (Ablation)** + **Table B (Local vs. Cloud Models)** + honest false-negative business-logic IDOR disclosure. | Evidence & Responsible AI |

## 8. Business Model & Tunisian Market Sizing (TAM / SAM / SOM)

### 8.1 Market Growth & Demand Drivers (Verified 2025–2026 Tunisia Data)

* **Expanding Digital & ICT Base:** Tunisia's ICT sector accounts for **11% of GDP**, grows at **8% annually**, and counts **2,200 active companies** employing **40,000 people**.
* **Surging E-Commerce & Digital Payments:** Central Bank of Tunisia (BCT) data through September 30, 2026 reports **1,552 active online merchant sites (+27.6% vs. end-2025)**, **18 million e-payment transactions (+27.0%)** worth **1.23 billion TND (+24.1%)**, and **719,000 active mobile wallets**. Outside card payments, COD platforms like TikTak PRO alone processed **3 million orders** in the first seven months of 2026.
* **Ecosystem Momentum vs. 2026 Funding Freeze:** Tunisia ranks **2nd in North Africa** in StartupBlink's 2026 Global Startup Ecosystem Index with **+36.6% YoY growth** (outpacing the 26.6% global average) and a **\$2.75B** ecosystem value. Yet after raising **\$39M across 17 deals in 2025**, disclosed equity funding froze in **H1 2026**—making expensive manual compliance consulting unaffordable for early founders.
* **Startup Act 2.0 & Public Procurement Catalyst:** On November 19, 2026, ICT Minister Sofiane Hemissi reported that out of **1,400+ Startup Labels granted since 2018**, only **~160 remain actively maintained**, and announced **Startup Act 2.0** alongside public procurement reforms enabling startups to contract directly with Tunisian public administrations—immediately requiring verifiable ANCS security readiness.
* **Cybersecurity Market Growth:** Tunisia's cybersecurity market stands at **\$42.5M USD (~130M TND)** growing at a **10% CAGR (2025–2031)**, with SMEs and BFSI (banking/fintech) leading demand under Decree-Law 2023-17 enforcement.

### 8.2 Detailed Market Segmentation (Tunisia)

1. **Segment 1 — Young & Early-Stage Startups (Acquisition Engine — Free Tier):** Pre-seed/seed teams (the ~160 active Startup Labels, the 1,450+ cumulative pipeline, and founders inside Tunisia's 53 Startup Support Organizations). Cash-strapped in 2026, they adopt the **free local Ollama `preaudit` CLI** as a dev habit and convert once they scale, raise ANAVA-backed capital, or bid on Startup Act 2.0 public contracts.
2. **Segment 2 — Active E-Commerce, SaaS & Digital SMEs (Primary Direct Paying Market):** Revenue-generating teams operating customer-facing stacks—specifically the **1,552 active online merchant sites** and **2,200 active ICT companies**. Processing customer data and payments over telecom networks places them directly in **Decree-Law 2023-17 Art. 6** scope; paying **1,500 TND/year** (~125 TND/month) is an easy insurance purchase against failed audits and 50,000–100,000 TND Level-3 fines.
3. **Segment 3 — Fintechs, Payment Institutions & Funded Scale-Ups (High-Value Direct Market):** Payment operators serving Tunisia's 719,000 mobile wallets and startups backed by **ANAVA** (targeting **230 beneficiary startups by 2027**). Under BCT Circular 2026-10 and ANCS 8.22 segregation rules, they pay **3,000–6,000 TND/year** for on-premise deployment, CI/CD gating (`--ci`), and 1-year remediation tracking.
4. **Segment 4 — B2B2B Channel Partners (Force Multipliers):** **ANCS-accredited audit firms** (using `preaudit` JSON exports as pre-filled client evidence packs) and **incubators / VC funds** (bundling portfolio compliance licenses at **6,000–15,000 TND/year** to slash CAC).

### 8.3 Open-Core Freemium Business Model

| Tier | Target Customer | Price (TND) | What's Included | Strategic Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Community (`preaudit` CLI)** | Young startups, students, solo devs | **0 TND / yr** | Local CLI, `NetworkX` attack-graph, OSV.dev live CVEs, local Ollama AI council (`Foundation-Sec-8B` / `Qwen3.5`), interactive HTML report | Zero-friction adoption, privacy trust, grassroots brand leadership |
| **Pro (SME & Startup)** | Active e-commerce sites, SaaS, ICT SMEs | **1,500 TND / yr** *(~125 TND/mo)* | Fast cloud/hybrid 3-agent council, CI/CD gate (`--ci`), Zero-Minute Advisory URL hook (`preaudit ingest`), French/English **ANCS Modèle v2.1** report export, 1-year remediation tracker | Core recurring SaaS revenue (ARR) |
| **Enterprise / Partner** | Fintechs, hosting providers, incubators, ANCS audit firms | **6,000 TND / yr** *(up to 15 repos / portfolio)* | Multi-repo portfolio dashboard, 100% on-prem deployment support, custom policy PDF ingestion, white-label auditor evidence JSON pack | High-margin contracts & low-CAC B2B2B distribution |

### 8.4 Bottom-Up TAM / SAM / SOM (Scoped to Tunisia)

* **TAM (~13.75M TND / yr — ~\$4.4M USD):** All **~5,500 Tunisian organisations** in Decree-Law 2023-17 Art. 6 scope (2,200 ICT firms, 1,552 active e-commerce sites, active/cumulative startups, hosting providers, fintechs, banks, telecoms, and digitised SMEs) $\times$ **~2,500 TND** weighted ACV (~10% of Tunisia's \$42.5M cyber market).
* **SAM (~5.0M TND / yr — ~\$1.6M USD):** **~2,500 distinct tech-enabled Tunisian companies** maintaining active software repositories or containerised infrastructure (accounting for overlap across ICT firms, custom-built e-commerce sites, funded startups, and fintechs) $\times$ **~2,000 TND** weighted ACV.
* **SOM — Years 1–2 Beachhead (~210K TND ARR — ~\$67K USD):** **95 paying accounts** (~3.8% of SAM: 80 Pro SMEs $\times$ 1,500 TND + 15 Enterprise/Partner accounts $\times$ 6,000 TND) alongside **300+ free Community CLI teams** via 2–3 ANAVA-backed funds/incubators and 2–3 ANCS-accredited audit firms—scaling to **500K+ TND ARR** in Year 3 before regional ISO/IEC 27002:2022 expansion across North and Francophone Africa.

| Metric | Scope (Tunisia) | Target Volume | Avg. Annual Value | Annual Market Size |
| :--- | :--- | :---: | :---: | :---: |
| **TAM** | All Art. 6 in-scope organisations | ~5,500 orgs | ~2,500 TND | **~13.75M TND** (~\$4.4M) |
| **SAM** | Tech-enabled orgs with active repos/IaC | ~2,500 orgs | ~2,000 TND | **~5.0M TND** (~\$1.6M) |
| **SOM (Y1–Y2)** | Beachhead (SMEs + fintechs + partners) | 95 paying + 300+ free | ~2,210 TND blended | **~210K TND ARR** (~\$67K) |

### 8.5 30-Second Jury Pitch (Market & Business Model)

> *"Tunisia's digital economy is booming—2,200 ICT companies, 11% of GDP, and 1,552 active e-commerce sites processing 1.23 billion dinars in nine months—yet young startups are cash-strapped after the 2026 funding freeze, and Startup Act 2.0 is about to open public-sector contracts that demand strict ANCS compliance. That's why Audit Blanc uses an **open-core model**: a free local CLI for young startups, 1,500 TND/year for growing SMEs and e-commerce teams, and B2B2B partner packs for incubators and ANCS-accredited auditors—targeting a 5M TND Tunisian SAM today, with direct regional expansion to ISO 27001 markets across North Africa and Europe."*

## 9. Repository Structure & Execution Split (Until 10:00 AM Tomorrow)

```text
audit-blanc/
├── pyproject.toml                 # Registers `preaudit` CLI entry point
├── IDEA_FINAL.md                  # This locked specification
├── README.md                      # Setup + mandatory external models/APIs/datasets disclosure
├── auditgraph/
│   ├── cli.py                     # `preaudit`, `preaudit ingest <URL>`, `--ci`, `--council`
│   ├── pipeline.py                # Async orchestrator (Layers 1–5)
│   ├── models.py                  # Shared Pydantic schemas (IR, Node, Path, Verdict, Rule)
│   ├── security/
│   │   ├── redactor.py            # Local regex secret redaction before LLM calls
│   │   └── citation_verifier.py   # Deterministic file:line, snippet & ANCS ID verifier
│   ├── parsers/
│   │   ├── registry.py            # Auto-discovers Tier 1 & Tier 2 configs + policy.txt
│   │   ├── docker_parser.py       # docker-compose.yml, Dockerfile, .env (tracks line numbers)
│   │   ├── dep_parser.py          # requirements.txt, package.json, composer.json
│   │   ├── infra_parser.py        # nginx.conf, iam_policy.json, K8s YAML, Terraform
│   │   └── advisory_fetcher.py    # Live URL scraper for `preaudit ingest`
│   ├── intel/
│   │   ├── osv_client.py          # OSV.dev batch API + local TTL cache
│   │   ├── epss_kev_client.py     # FIRST EPSS & CISA KEV enricher
│   │   └── rule_synthesizer.py    # Agent 4: Article-to-Rule + Self-Test loop
│   ├── graph/
│   │   ├── graph_builder.py       # Unified IR -> NetworkX DiGraph
│   │   ├── path_analyzer.py       # Reachability pruning, multi-hop paths, 14 ANCS checks
│   │   └── risk_scorer.py         # Deterministic 0–100 risk + 0–5 maturity cap
│   ├── ai/
│   │   ├── llm_client.py          # Unified async client (Ollama Structured JSON + Cloud)
│   │   └── council.py             # 3-Agent Council (`Auditor -> Defender -> Judge`)
│   └── report/
│       ├── html_builder.py        # Self-contained PyVis graph + Council Debate HTML
│       └── ancs_report.py         # Modèle de Rapport v2.1 Markdown exporter (FR/EN)
├── data/
│   ├── ancs_controls.json         # 14 verified ANCS Référentiel v3.1 controls
│   └── live_rules.json            # Dynamically appended rules from `preaudit ingest`
└── benchmark/
    ├── run_eval.py                # Generates Table A (Ablation) + Table B (Models)
    ├── vulnerable_stacks/         # 6–8 unseen seeded repos
    ├── hardened_stacks/           # 4–5 hardened twins (False Positive tests)
    └── edge_cases/                # 1–2 business-logic IDOR repos (honest FN tests)
```

### Guardrails for Coding Tonight

* **Track Line Numbers in Parsers:** `docker_parser.py` and `dep_parser.py` must store `(file, line_number, raw_line)` on every extracted fact so the **Citation Verifier** can verify quotes deterministically.
* **No Hallucinated Citations:** Never bypass `citation_verifier.py`.
* **Offline-Safe Demo:** Cache OSV/EPSS responses locally and pull `qwen3.5:9b` + `Foundation-Sec-8B-Reasoning` into Ollama tonight so venue Wi-Fi cannot break your pitch.
* **Hard Cutoff for Deliverables:** Freeze features by **06:00 AM** so you have 4 full hours for `benchmark/run_eval.py`, the 3-minute demo video, and the Written Report before the **10:00 AM** deadline.

## 10. Verified Sources

### Legal, Regulatory & Cybersecurity Sources
* Decree-Law 2023-17 (JORT n°26): `https://www.ancs.tn/sites/default/files/D%C3%A9cret-loi2023_17-fr.pdf`
* ANCS Référentiel d'Audit v3.1: `https://www.ancs.tn/sites/default/files/2024-04/Referentiel_Audit%203.1.pdf`
* ANCS Modèle de Rapport d'Audit v2.1: `https://www.ancs.tn/sites/default/files/2024-04/Modele%20rapport%202.1.pdf`
* ANCS H1 2026 Statistics (38.95% intrusion, 657,540 incidents, 336 advisories): `https://www.ancs.tn/fr/statistiques/statistiques-relatives-au-cyberespace-tunisien-1er-semestre-2026`
* BCT Circular n° 2026-10 (Sept 25, 2026 — annual ANCS audit & strict IT segregation): `https://businessnews.com.tn/wp-content/uploads/2026/09/yA1IYG-Cir_2026_10_fr.pdf`
* OSV.dev API: `https://osv.dev` · FIRST EPSS API: `https://www.first.org/epss/api` · CISA KEV: `https://www.cisa.gov/known-exploited-vulnerabilities-catalog`

### Market Sizing, Startup Ecosystem & Digital Economy Sources
* Startup Act Evaluation (~160 active labels / 1,400+ granted, Nov 19, 2026): `https://tunisiatimes.tn/tunisie/startups-seuls-160-labels-maintenus-sur-les-1-400-accordes-depuis-2018/114697/`
* Startup Act 2.0 & Public Procurement Reform (Nov 20, 2026): `https://menastartupdigest.com/tunisia-plans-startup-act-2-0-reforms-to-improve-public-procurement-access/`
* Global Startup Ecosystem Index 2026 (+36.6% YoY, #2 North Africa, $2.75B): `https://www.startupblink.com/startup-ecosystem/tunisia`
* Tunisia Startup Funding ($39M / 17 deals in 2025, H1 2026 freeze): `https://fintechtunisia.com/blog/tunisia-startup-funding-trends.html`
* ANAVA Fund of Funds (230 target startups by 2027): `https://fintechtunisia.com/blog/anava-fund-of-funds.html` and `https://startup.gov.tn/en/startup_invest/the_fund_of_funds`
* Tunisia ICT Sector (2,200 companies, 11% GDP, 8% annual growth, 40,000 jobs): `https://investintunisia.tn/en/digital/` and `https://www.tradecommissioner.gc.ca/en/market-industry-info/search-country-region/country/canada-tunisia-export/information-communications-technologies-market.html`
* BCT Q3 2026 E-Commerce & Digital Payments (1,552 active sites +27.6%, 18M txns, 1.23B TND, 719K wallets): `https://www.tunisienumerique.com/tunisie-les-paiements-electroniques-franchissent-les-63-milliards-de-dinars-en-neuf-mois/` and `https://managers.tn/2026/11/10/les-tunisiens-ont-de-plus-en-plus-le-reflexe-du-paiement-digital-selon-la-bct/`
* TikTak PRO E-Commerce Barometer 2026 (3M COD orders Jan–Jul 2026): `https://tiktakpro.com/blog/tendances-ecommerce-tunisie-2026`
* Tunisia Cybersecurity Market ($42.5M USD, 10% CAGR 2025–2031): `https://tmo-mag.com.tn/counting-2200-companies-and-11-of-gdp-tunisia-is-one-of-africas-ict-giants/` and `https://www.6wresearch.com/industry-report/tunisia-cyber-security-market-2020-2026`