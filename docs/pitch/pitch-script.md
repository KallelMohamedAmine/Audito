# Audito pitch script: 5 min speech + 1 min live demo

Target pace is about 130 words per minute. Press **T** in the deck to show the rehearsal timer and **R** to reset it. Each slide shows its own time budget.

| # | Slide | Time | Ends at |
|---|-------|------|---------|
| 1 | Cover | 0:15 | 0:15 |
| 2 | Threat & user | 0:40 | 0:55 |
| 3 | How it works | 0:55 | 1:50 |
| 4 | **Live demo** | 1:00 | 2:50 |
| 5 | Evidence | 0:45 | 3:35 |
| 6 | Problems solved | 0:50 | 4:25 |
| 7 | Responsible AI | 0:30 | 4:55 |
| 8 | Path to users | 0:35 | 5:30 |
| 9 | Closing | 0:10 | 5:40 |

That leaves 20 seconds of buffer. If the live demo fails, press **B** for the clickable backup slide.

---

**1. Cover (0:15)**
"Hi, we're Kabout Treffel. This is Audito, built for the Smart Auditing track. Audito finds the weakness in your system before the attacker does, and it runs entirely on your own laptop."

**2. Threat & user (0:40)**
"Attackers no longer look for misconfigurations by hand. Automated, increasingly AI-assisted scanners find an exposed database or a committed secret in minutes. Meanwhile, Decree-Law 2023-17 makes ANCS audits mandatory for Tunisian companies that process personal data, and level-3 organisations that skip the audit face fines of 50 to 100 thousand dinars. Our user is the CTO of a small SaaS or e-shop, with no security team. Before testing, we committed to three measurable targets on repositories we had never seen."

**3. How it works (0:55)**
"Audito reads the repository's configuration and code, redacts every secret, and builds a graph of what the internet can actually reach. Deterministic rules nominate findings. Then three AI agents debate each finding. The Auditor prosecutes, citing the line and the ANCS clause. The Defender searches for a compensating control. The Judge decides on the evidence only. Here, the database shares a network with the public web server. The Defender finds no mitigation, so the Judge confirms it as Critique. Finally, code, not the model, checks every citation and computes the score with a fixed formula."

**4. Live demo (1:00)**
*(switch to the terminal and the dashboard, and follow the three cards on the slide)*
"We run it on Souk Express, a synthetic Tunisian e-shop… Here's the red path from the internet to the database… here is the council's debate… and the fix. We apply the fixes, re-audit, and readiness goes from 57 to 100 percent."

**5. Evidence (0:45)**
"Now the honest numbers, on 14 held-out repositories that a teammate labelled independently, with our code frozen before the run. We found 31 of 31 weaknesses, and 34 of 34 citations were valid. We missed our false-positive target: one of five hardened repositories was flagged, because a one-shot backup job was treated as a service with no restart policy. We also can't see authorization logic, as the billing example shows. And on this data the AI found the same weaknesses as the rules. Its value is the explained, verifiable verdict."

**6. Problems solved (0:50)**
"A 4-billion-parameter model on a laptop is not a trusted auditor, so we built guardrails. It could invent citations, so a verifier rejects anything it can't back up. Our Defender once excused everything because of network isolation, and recall dropped to 33 percent. We read the transcripts, limited each mitigation to the controls it actually covers, and got back to 12 out of 12. A hostile repository could run code through its git config, so we never execute anything. And if the AI fails, the report says so instead of pretending."

**7. Responsible AI (0:30)**
"Every verdict shows its evidence and the counter-argument, so nobody is accused without proof. Humans apply the fixes, and certified auditors sign the audit. We cover 14 technical controls out of 93, with static evidence only, and a clean run does not mean compliance."

**8. Path to users (0:35)**
"Community is free and open source. Pro is 1,500 dinars a year for supported CI. Enterprise and audit-firm partners get on-prem deployments. Code never leaves the customer's hardware, so we carry no inference costs. Our year-one plan is 36 thousand dinars in recurring revenue. Next come five buyer interviews and three paid pilots."

**9. Closing (0:10)**
"Attackers use machines to find weaknesses. Audito makes sure you find them first. Thank you."

---

## Before the pitch

- Email `audito-pitch.pdf` (and the `.html`) to the organisers with the repository and video links. The jury loads presentations from their own equipment. The PDF is the safe copy; the HTML needs Chrome, and internet access for the fonts.
- Warm up Ollama (`audito doctor`) and keep a finished run open in the dashboard in case the live run is slow.
