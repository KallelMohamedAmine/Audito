function wireConcept() {
  if (!concept) return;
  const labels = {
    map: {
      en: {overview:"Overview", topology:"Repository map", inspect_component:"Component evidence", priority:"Priority findings", all_components:"All components"},
      fr: {overview:"Vue d’ensemble", topology:"Carte du dépôt", inspect_component:"Preuves par composant", priority:"Constats prioritaires", all_components:"Tous les composants"}
    },
    trace: {
      en: {overview:"Exposure paths", topology:"Trace a route from the internet", inspect_component:"Path inspector", priority:"Priority findings", all_components:"All components"},
      fr: {overview:"Chemins d’exposition", topology:"Suivre un chemin depuis Internet", inspect_component:"Détail du chemin", priority:"Constats prioritaires", all_components:"Tous les composants"}
    },
    queue: {
      en: {overview:"Review desk", topology:"Prioritise the findings", inspect_component:"Remediation queue", priority:"Review first", all_components:"All components"},
      fr: {overview:"Revue", topology:"Prioriser les constats", inspect_component:"File des corrections", priority:"À examiner en premier", all_components:"Tous les composants"}
    }
  };
  for (const locale of ["fr", "en"]) Object.assign(UI[locale], labels[concept][locale]);
  const overview = get("view-nav").querySelector('[data-view="topology"]');
  overview.dataset.i18n = "overview";
  get("view-nav").prepend(overview);
  header();
  overview.click();
}

function renderPriorityList(findings) {
  if (!findings.length) return "<p>" + s("audit_empty") + "</p>";
  return '<ol class="priority-list">' + findings.slice(0, 5).map(finding => {
    const source = (finding.evidence || [])[0];
    const citation = source ? source.file + ":" + source.line : finding.node_id;
    return '<li><button type="button" class="graph-action" data-inspect="' + esc(finding.finding_id) + '">' +
      '<span class="priority-title"><span class="priority-risk c-' + esc(finding.criticality) + '">' + Math.round(finding.risk_score) + '</span>' +
      esc(finding.title) + '</span><span class="priority-meta">' + esc(citation) + " · ANCS " +
      esc(finding.ancs_control) + '</span></button></li>';
  }).join("") + "</ol>";
}
