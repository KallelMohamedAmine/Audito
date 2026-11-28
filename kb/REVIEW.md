# KB review: the 14 MVP controls

Built by `scripts/build_kb.py` from the ANCS Référentiel d'Audit v3.1 (page table extraction with PyMuPDF `find_tables`).

**Automatic checks (tests/test_kb.py): passed.** 93 controls, 37/8/14/34 per domain, every record has a title, description and verifications, and the 14 MVP controls have moyens and preuves. 10 titles had words split by a line break and are fixed in `kb/title_overrides.json` (spaces removed, wording unchanged).

**Automatic verbatim check (28/11, against the full PDF text): 293/309 items (95%) of the 14 MVP controls appear word for word in the PDF.** The other 16 are sentences that continue across a table row or a page break: their start is verbatim and their last words sit on the next row (e.g. 8.15 "…se trouve dans une partition … système"). They are in 8.5, 8.6, 8.8, 8.13 and 8.15; check those first.

**Human check: pending.** Open the PDF at the listed pages and compare the title, the description and the first and last verification. Tick the box or write the fix. Reviewers: Kallel + one other (Azouz).

| ✓ | Control | Title | Pages | #verif / #moyens / #preuves | First verification (as extracted) |
|---|---|---|---|---|---|
| [ ] | 8.2 | Droits d'accès privilégiés | 63, 64 | 12 / 4 / 4 | Si un processus d'autorisation des droits d'accès privilégiés est mis en œuvre conformémen… |
| [ ] | 8.5 | Authentification sécurisée | 67, 68 | 9 / 4 / 5 | Si une procédure de connexion sécurisée aux systèmes et aux applications est élaborée et m… |
| [ ] | 8.6 | Dimensionnement | 68, 69 | 7 / 6 / 5 | Si le dimensionnement des moyens de traitement de l'information, des ressources humaines, … |
| [ ] | 8.8 | Gestion des vulnérabilités techniques | 72, 73, 74 | 14 / 10 / 7 | S'il existe des procédures de gestion de vulnérabilités techniques permettant d'identifier… |
| [ ] | 8.9 | Gestion des configurations | 74 | 2 / 2 / 2 | Si des modèles standards pour la configuration sécurisée du matériel, des logiciels, des s… |
| [ ] | 8.12 | Prévention de la fuite de données | 75, 76 | 6 / 4 / 4 | Si des procédures de classification des informations à protéger contre les fuites sont dév… |
| [ ] | 8.13 | Sauvegarde des informations | 76, 77, 78 | 14 / 6 / 5 | Si une politique de sauvegarde, définissant : - les objets à sauvegarder, - la fréquence d… |
| [ ] | 8.14 | Redondance des moyens de traitement de l'information | 78, 79 | 10 / 5 / 4 | Si les exigences relatives à la disponibilité des services métier et des systèmes d'inform… |
| [ ] | 8.15 | Journalisation | 79, 80, 81 | 19 / 11 / 6 | Si une analyse spécifique des besoins en termes de journalisation est réalisée: quelles do… |
| [ ] | 8.20 | Sécurité des réseaux | 86, 87 | 13 / 10 / 8 | Si des mesures de sécurité sont mise en œuvre pour assurer la sécurité des informations da… |
| [ ] | 8.22 | Cloisonnement des réseaux | 88 | 6 / 5 / 4 | Si le réseau est divisé en domaines réseau distincts et en le séparant du réseau public… |
| [ ] | 8.24 | Utilisation de la cryptographie | 89, 90, 91 | 10 / 9 / 7 | Si une politique d'utilisation de la cryptographie est élaborée et mise en œuvre… |
| [ ] | 8.28 | Codage sécurisé | 95, 96, 97 | 7 / 7 / 5 | Si des processus sont définis pour s'assurer de la bonne gouvernance du codage sécurisé… |
| [ ] | 8.31 | Séparation des environnements de développement, de test et opérationnels | 99, 100 | 6 / 6 / 5 | Si des procédures de développement, de test et d'intégration sont élaborées et mises en œu… |

## Known limits of the extraction
- Long lists are split on PDF bullets and on clauses starting with "Si ". A list item may occasionally be cut in two or merged with its neighbour; check the counts against the PDF.
- Criticality levels are not defined by the Modèle 2.1 (the sheet only has a "Criticité" field). Our 4 levels are a documented choice (`kb/scales.json`).
- The PDFs are not committed (`*.pdf` is git-ignored). Rebuild: put them in `kb/sources/` and run `python scripts/build_kb.py` (needs Ollama + `bge-m3` for the embeddings, or `--no-embed`).

## Fixes found during review
- (none yet)
