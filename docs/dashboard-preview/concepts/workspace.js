const UI = {
  fr: {
    skip: "Aller aux constats", topology: "Topologie", coverage_view: "Couverture ANCS",
    table: "Constats", nav: "Vues de l’audit", findings: "Constats de l’audit",
    search: "Rechercher un constat", search_hint: "Nom, composant ou contrôle ANCS",
    all_severity: "Toutes", critical: "Critique", high: "Élevée", medium: "Moyenne", low: "Faible",
    short_control: "ANCS", show_dismissed: "Inclure les constats écartés", open_review: "Revu par le conseil",
    deterministic: "Analyse déterministe", review_unavailable: "Transcription indisponible", unverified: "Non vérifié",
    close: "Fermer", details: "Détails du constat", evidence_label: "Preuves",
    filter_empty: "Aucun constat ne correspond aux filtres.", audit_empty: "Aucun constat pour ce dépôt dans cette exécution.",
    confirmed: "Confirmé", downgraded: "Rétrogradé", dismissed: "Écarté",
    fit_graph: "Recentrer", zoom_in: "Zoom avant", zoom_out: "Zoom arrière",
    evidence_nodes: "Afficher les éléments de preuve", inspect_component: "Inspecter un composant", component_label: "Composant",
    pick_component: "Choisir un composant", select_node: "Sélectionnez un composant pour voir ses constats et les chemins associés.",
    component_findings: "Constats associés", no_component_findings: "Aucun constat sur ce composant.",
    component_paths: "Chemins dans le graphe", no_paths: "Aucun chemin enregistré pour ce composant.",
    route_line: "Liaison dirigée", shared_line: "Réseau partagé", path_line: "Chemin sélectionné",
    lg_red: "Critique ou élevée confirmée", lg_amber: "Moyenne ou rétrogradée",
    internet: "Internet", service: "Service", datastore: "Stockage", network: "Réseau", internal_network: "Réseau interne",
    port: "Port", secret: "Secret", dependency: "Dépendance", policy: "Politique",
    run: "Exécution", profile: "Profil", local_review: "Revue locale", clear_findings: "Effacer les filtres",
    no_notes: "Aucune note du vérificateur pour ce constat.",
    policy_only: "Cette exécution couvre les contrôles évalués. Un audit sur site reste nécessaire pour les autres.",
    list_paths: "Choisissez un chemin pour suivre ses liaisons."
  },
  en: {
    skip: "Skip to findings", topology: "Topology", coverage_view: "ANCS coverage",
    table: "Findings", nav: "Audit views", findings: "Audit findings",
    search: "Search findings", search_hint: "Name, component or ANCS control",
    all_severity: "All severities", critical: "Critical", high: "High", medium: "Medium", low: "Low",
    short_control: "ANCS", th_crit: "Severity", show_dismissed: "Include dismissed findings", open_review: "Council-reviewed",
    deterministic: "Deterministic check", review_unavailable: "Transcript unavailable", unverified: "Unverified",
    close: "Close", details: "Finding details", evidence_label: "Evidence",
    filter_empty: "No findings match these filters.", audit_empty: "This run reported no findings for this repository.",
    confirmed: "Confirmed", downgraded: "Downgraded", dismissed: "Dismissed",
    fit_graph: "Fit graph", zoom_in: "Zoom in", zoom_out: "Zoom out",
    evidence_nodes: "Show evidence nodes", inspect_component: "Inspect a component", component_label: "Component",
    pick_component: "Choose a component", select_node: "Select a component to inspect its findings and paths.",
    component_findings: "Related findings", no_component_findings: "No finding on this component.",
    component_paths: "Paths in the graph", no_paths: "This component has no recorded paths.",
    route_line: "Directed connection", shared_line: "Shared network", path_line: "Selected path",
    lg_red: "Confirmed critical or high", lg_amber: "Medium or downgraded",
    internet: "Internet", service: "Service", datastore: "Datastore", network: "Network", internal_network: "Internal network",
    port: "Port", secret: "Secret", dependency: "Dependency", policy: "Policy",
    run: "Run", profile: "Profile", local_review: "Local review", clear_findings: "Clear filters",
    no_notes: "The verifier recorded no notes for this finding.",
    policy_only: "The run covers the assessed controls. The remaining controls require an on-site audit.",
    list_paths: "Choose a path to follow its connections."
  }
};
const s = key => UI[LANG][key] || t(key);
const get = id => document.getElementById(id);
const kindLabels = { Critique: "critical", Élevée: "high", Moyenne: "medium", Faible: "low" };
const labelSeverity = finding => s(kindLabels[finding.criticality] || finding.criticality);
const labelVerdict = finding => s(String(finding.verdict).toLowerCase());
function reviewStatus(finding) {
  if (!finding.verified) return s("unverified");
  if (!finding.reviewed_by_council) return s("deterministic");
  const record = D.transcripts[finding.finding_id];
  return record && !record.error ? s("open_review") : s("review_unavailable");
}
function header() {
  const m = D.manifest, name = (m.target_root || "").split(/[\\/]/).pop() || D.product;
  get("target-name").textContent = name;
  get("hdr-meta").textContent = s("run") + " " + m.run_id;
  get("run-mode").textContent = m.llm_calls ? s("local_review") + " · " + s("profile") + " " + m.profile : s("deterministic");
  get("watermark").textContent = D.watermark[LANG];
  document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = s(el.dataset.i18n); });
  get("finding-search").placeholder = s("search_hint");
  get("view-nav").setAttribute("aria-label", s("nav"));
  get("pane-findings").setAttribute("aria-label", s("findings"));
  get("d-close").setAttribute("aria-label", s("close"));
  get("tabs").setAttribute("aria-label", s("details"));
  get("zoom-in").setAttribute("aria-label", s("zoom_in"));
  get("zoom-out").setAttribute("aria-label", s("zoom_out"));
  get("lang").textContent = LANG === "fr" ? "English" : "Français";
  get("lang").lang = LANG === "fr" ? "en" : "fr";
  document.documentElement.lang = LANG;
  gauge();
  if (cy) refreshNodeSelect();
}
function gauge() {
  const value = D.scoreboard.readiness_pct || 0;
  get("gauge-pct").textContent = Math.round(value) + "%";
  get("readiness-meter").value = value;
  const assessed = Object.values(D.scoreboard.coverage || {}).filter(status => status === "assessed_code").length;
  get("readiness-scope").textContent = LANG === "fr"
    ? "Part des " + assessed + " contrôles code évalués sans constat critique ou élevé confirmé."
    : "Share of " + assessed + " code-assessed controls with no confirmed critical or high finding.";
  let bars = get("domain-bars");
  bars.replaceChildren();
  for (const [name, score] of Object.entries(D.scoreboard.readiness_by_domain || {})) {
    const text = document.createElement("p");
    text.className = "domain-label";
    text.textContent = name + " · " + Math.round(score) + "%";
    bars.append(text);
  }
}
let sortKey = "risk_score", sortDir = -1;
const worstFirst = (a, b) => (b.verified - a.verified) || (b.risk_score - a.risk_score);
function table() {
  const search = get("finding-search").value.trim().toLocaleLowerCase();
  const severity = get("severity").value, show = get("show-dismissed").checked;
  const rows = F.filter(f =>
    (show || f.verdict !== "DISMISSED") &&
    (!severity || f.criticality === severity) &&
    (!search || [f.title, f.node_id, f.ancs_control, f.ancs_control_title].join(" ").toLocaleLowerCase().includes(search))
  ).sort((a, b) => {
    let x = a[sortKey] ?? "", y = b[sortKey] ?? "";
    if (sortKey === "criticality") { x = CRIT_ORDER[x] || 0; y = CRIT_ORDER[y] || 0; }
    if (sortKey === "ancs_control") {
      const order = value => { const [domain, control] = String(value).split(".").map(Number); return (domain || 0) * 100 + (control || 0); };
      x = order(x); y = order(y);
    }
    return (x > y ? 1 : x < y ? -1 : 0) * sortDir;
  });
  get("result-count").textContent = rows.length + (LANG === "fr" ? " constats affichés sur " : " of ") + F.length + (LANG === "fr" ? "" : " findings shown");
  document.querySelectorAll("#findings th[data-column]").forEach(th => {
    if (th.dataset.column === sortKey) th.setAttribute("aria-sort", sortDir === -1 ? "descending" : "ascending");
    else th.removeAttribute("aria-sort");
  });
  document.querySelector("#findings tbody").innerHTML = rows.map(f => {
    const first = (f.evidence || [])[0];
    const citation = first ? '<code>' + esc(first.file) + ':' + esc(first.line) + '</code>' : '<code>' + esc(f.node_id) + '</code>';
    return '<tr><td class="risk"><b>' + Math.round(f.risk_score) + '</b></td>' +
      '<td><button type="button" class="finding-link" data-finding="' + esc(f.finding_id) + '">' + esc(f.title) + '</button>' +
      '<div class="finding-meta">' + citation + '<span>' + esc(reviewStatus(f)) + '</span><span class="scope-mobile">ANCS ' + esc(f.ancs_control) + ' · ' + esc(labelSeverity(f)) + ' · ' + esc(labelVerdict(f)) + '</span></div></td>' +
      '<td><span class="chip c-' + esc(f.criticality) + '">' + esc(labelSeverity(f)) + '</span></td><td class="muted">' + esc(f.ancs_control) + '</td>' +
      '<td><span class="chip v-' + esc(f.verdict) + '">' + esc(labelVerdict(f)) + '</span></td></tr>';
  }).join("") || '<tr><td colspan="5" class="empty">' + s(F.length ? "filter_empty" : "audit_empty") +
    (F.length ? ' <button type="button" class="copy" id="clear-filters">' + s("clear_findings") + '</button>' : '') + '</td></tr>';
}
document.querySelector("#findings thead").addEventListener("click", event => {
  const key = event.target.closest("[data-sort]")?.dataset.sort;
  if (!key) return;
  sortDir = sortKey === key ? -sortDir : (key === "risk_score" || key === "criticality" ? -1 : 1);
  sortKey = key;
  table();
});
document.querySelector("#findings tbody").addEventListener("click", event => {
  const trigger = event.target.closest("[data-finding]");
  if (trigger) openDrawer(trigger.dataset.finding);
  if (event.target.id === "clear-filters") {
    get("finding-search").value = "";
    get("severity").value = "";
    get("show-dismissed").checked = true;
    table();
    get("finding-search").focus();
  }
});
get("finding-search").addEventListener("input", table);
get("severity").addEventListener("change", table);
get("show-dismissed").addEventListener("change", table);
get("view-nav").addEventListener("click", event => {
  const button = event.target.closest("[data-view]");
  if (!button) return;
  for (const other of event.currentTarget.querySelectorAll("[data-view]")) {
    const shown = button === other;
    other.setAttribute("aria-pressed", String(shown));
    get("pane-" + other.dataset.view).hidden = !shown;
  }
  if (button.dataset.view === "topology") requestAnimationFrame(() => {
    if (!cy) graph();
    else { cy.resize(); cy.fit(undefined, 28); }
  });
});
