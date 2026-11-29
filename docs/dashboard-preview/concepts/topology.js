let cy = null, graphNode = "", graphPath = "", graphWasBuilt = false;
const concept = document.body.dataset.concept || "";
const nodeType = node => ({ svc:"service", db:"datastore", net:"network", dep:"dependency" })[node.type] || node.type || "";
const pairKey = (a, b) => JSON.stringify([a, b].sort());
const graphNodes = D.graph.nodes || [];
const graphLinks = D.graph.links || D.graph.edges || [];
const graphKinds = new Set(["internet", "port", "service", "datastore", "network"]);
const isEvidenceNode = node => !graphKinds.has(nodeType(node));
const hazard = node => !(node.findings || []).length ? "neutral" : node.color || "neutral";
const componentById = new Map(graphNodes.map(node => [node.id, node]));
const graphArea = () => get("graph");
const graphLabel = node => node.label || node.id;
const linkKind = link => link.type || link.edge_type || "";
const graphText = node => s(nodeType(node) === "network" && node.internal ? "internal_network" : nodeType(node));
const findingsFor = id => F.filter(f => f.node_id === id).sort(worstFirst);
const pathsFor = id => (D.attack_paths || []).filter(path => path.nodes.includes(id));
const selectedNodes = () => graphNodes.filter(node => get("graph-evidence").checked || !isEvidenceNode(node));
function arrangement(nodes) {
  const memberships = new Map();
  const gateways = new Set(graphLinks.filter(link => linkKind(link) === "EXPOSES").map(link => link.target));
  const placed = new Map();
  const isolated = new Set();
  const networks = new Set(nodes.filter(n => nodeType(n) === "network").map(n => n.id));
  for (const link of graphLinks) {
    if (linkKind(link) !== "SHARES_NET") continue;
    const network = networks.has(link.source) ? link.source : link.target;
    const member = network === link.source ? link.target : link.source;
    if (!memberships.has(network)) memberships.set(network, new Set());
    memberships.get(network).add(member);
  }
  for (const [network, members] of memberships) {
    const member = [...members][0];
    const linkedOutside = graphLinks.some(link => (link.source === member || link.target === member) &&
      (linkKind(link) !== "SHARES_NET" || ![link.source, link.target].includes(network)));
    if (members.size === 1 && !linkedOutside) {
      isolated.add(network);
      isolated.add(member);
    }
  }
  function place(items, x, startY, stepY) {
    items.forEach((node, index) => placed.set(node.id, {x, y: startY + index * stepY}));
  }
  const core = nodes.filter(node => !isolated.has(node.id) && !isEvidenceNode(node));
  place(core.filter(node => nodeType(node) === "internet"), 0, 0, 74);
  place(core.filter(node => nodeType(node) === "port"), 100, -78, 74);
  place(core.filter(node => nodeType(node) === "service" && gateways.has(node.id)), 162, 0, 78);
  const services = core.filter(node => nodeType(node) === "service" && !gateways.has(node.id));
  place(services, 332, 0, 76);
  const stores = core.filter(node => nodeType(node) === "datastore");
  place(stores, 510, 0, 76);
  const band = Math.max(172, Math.max(services.length, stores.length) * 68 + 24);
  const shared = core.filter(node => nodeType(node) === "network");
  shared.forEach((node, index) => placed.set(node.id, {x: 158 + index * 145, y: band + Math.floor(index / 3) * 46}));
  const quietY = band + Math.max(90, Math.ceil(shared.length / 3) * 56);
  const quietNodes = nodes.filter(node => isolated.has(node.id));
  quietNodes.forEach((node, index) => placed.set(node.id, {x: 155 + index * 165, y: quietY}));
  nodes.filter(node => isEvidenceNode(node)).forEach((node, index) => {
    placed.set(node.id, {x: (index % 4) * 166, y: quietY + (quietNodes.length ? 88 : 0) + Math.floor(index / 4) * 72});
  });
  if (graphArea().clientWidth < 560) {
    let nextY = 0;
    const addRows = (members, columns) => {
      members.forEach((node, i) => placed.set(node.id, {
        x: columns[i % columns.length], y: nextY + Math.floor(i / columns.length) * 70
      }));
      nextY += Math.ceil(members.length / columns.length) * 70;
    };
    addRows(core.filter(node => nodeType(node) === "internet" || nodeType(node) === "port"), [0]);
    addRows(core.filter(node => nodeType(node) === "service" && gateways.has(node.id)), [0]);
    const networkStartY = nextY;
    addRows(services, [0]);
    shared.forEach((node, index) => placed.set(node.id, {x: 163, y: networkStartY + index * 59}));
    nextY = Math.max(nextY, networkStartY + shared.length * 59 + 12);
    addRows(stores, [0, 163]);
    if (quietNodes.length) { nextY += 20; addRows(quietNodes, [0, 163]); }
    addRows(nodes.filter(isEvidenceNode), [0, 163]);
  }
  return placed;
}
function graph() {
  if (typeof cytoscape === "undefined") return;
  if (cy) cy.destroy();
  const nodes = selectedNodes(), positions = arrangement(nodes);
  const elements = nodes.map(node => ({
    data: {
      id: node.id, name: graphLabel(node), type: nodeType(node),
      hazard: hazard(node), isolated: node.internal ? "yes" : "no"
    },
    position: positions.get(node.id)
  }));
  const ids = new Set(nodes.map(node => node.id)), memberships = new Set();
  graphLinks.forEach((link, index) => {
    if (!ids.has(link.source) || !ids.has(link.target)) return;
    const shared = linkKind(link) === "SHARES_NET";
    const key = pairKey(link.source, link.target);
    if (shared && memberships.has(key)) return;
    if (shared) memberships.add(key);
    elements.push({data: {id: "e" + index, source: link.source, target: link.target, shared: shared ? "yes" : "no"}});
  });
  cy = cytoscape({
    container: graphArea(), elements, autoungrabify: true, boxSelectionEnabled: false,
    userZoomingEnabled: false, userPanningEnabled: false, minZoom: .35, maxZoom: 2.4,
    layout: {name: "preset", fit: true, padding: 28},
    style: [
      {selector: "node", style: {
        "shape": "round-rectangle", width: 109, height: 36, "background-color": "#fbfdfb",
        "border-width": 1.5, "border-color": "#58756b", "label": "data(name)", "font-size": 15,
        "color": "#17332b", "font-family": "system-ui, sans-serif", "font-weight": 600,
        "text-valign": "center", "text-halign": "center", "text-max-width": 103, "text-wrap": "ellipsis"
      }},
      {selector: 'node[type = "internet"]', style: {
        "shape": "round-tag", "background-color": "#d9e7e0", "border-width": 1.5
      }},
      {selector: 'node[type = "datastore"]', style: {"shape": "barrel", "background-color": "#e6eee9", width: 99}},
      {selector: 'node[type = "network"]', style: {
        "background-color": "#e4eeeb", width: 134, "text-max-width": 124, "border-style": "dashed"
      }},
      {selector: 'node[isolated = "yes"]', style: {"border-width": 2.4, "background-color": "#dbe9e1"}},
      {selector: 'node[hazard = "red"]', style: {"background-color": "#faeeeb", "border-color": "#9b342d", "color": "#71302a"}},
      {selector: 'node[hazard = "amber"]', style: {"background-color": "#fff2dc", "border-color": "#81520d", "color": "#70470e"}},
      {selector: 'node[type = "secret"]', style: {"shape": "cut-rectangle", width: 144, "text-max-width": 132}},
      {selector: "edge", style: {
        width: 1.7, "line-color": "#4c6861", "target-arrow-color": "#4c6861", "target-arrow-shape": "triangle",
        "curve-style": "bezier", "arrow-scale": .9
      }},
      {selector: 'edge[shared = "yes"]', style: {
        "line-style": "dashed", "line-color": "#748d87", "target-arrow-shape": "none", width: 1.6
      }},
      {selector: "node.chosen", style: {"border-width": 4, "border-color": "#195d4d"}},
      {selector: "edge.path-active", style: {width: 3.2, "line-color": "#195d4d", "target-arrow-color": "#195d4d", "z-index": 9}},
      {selector: "node.path-active", style: {"border-width": 3, "border-color": "#195d4d", "z-index": 9}},
      {selector: ".unrelated", style: {opacity: .36}},
      ...(concept === "trace" ? [
        {selector: "node", style: {"background-color": "#223c49", "border-color": "#9cb5c1", "color": "#edf3ee"}},
        {selector: 'node[type = "internet"]', style: {"background-color": "#345365", "border-color": "#a8c3d0"}},
        {selector: 'node[type = "network"]', style: {"background-color": "#2b4551", "border-color": "#9bb8c4"}},
        {selector: 'node[hazard = "red"]', style: {"background-color": "#563b3d", "border-color": "#e5a19a", "color": "#ffeddf"}},
        {selector: 'node[hazard = "amber"]', style: {"background-color": "#4e4533", "border-color": "#e1bb84", "color": "#ffefcd"}},
        {selector: "edge", style: {"line-color": "#a1b9c4", "target-arrow-color": "#a1b9c4"}},
        {selector: 'edge[shared = "yes"]', style: {"line-color": "#8ca8b3"}},
        {selector: "node.chosen, node.path-active", style: {"border-color": "#a3ded0"}},
        {selector: "edge.path-active", style: {"line-color": "#a3ded0", "target-arrow-color": "#a3ded0"}}
      ] : [])
    ]
  });
  cy.on("tap", "node", event => selectComponent(event.target.id()));
  cy.on("tap", event => { if (event.target === cy) selectComponent(""); });
  if (!ids.has(graphNode)) { graphNode = ""; graphPath = ""; }
  if (!graphWasBuilt && concept === "trace") {
    const path = (D.attack_paths || []).find(item => {
      const end = componentById.get(item.nodes.at(-1));
      return end && nodeType(end) === "datastore" && ids.has(end.id);
    });
    if (path) { graphPath = path.path_id; graphNode = path.nodes.at(-1); }
  }
  graphWasBuilt = true;
  refreshNodeSelect();
  paintPath();
}
function refreshNodeSelect() {
  const select = get("graph-component");
  select.replaceChildren(new Option(s(concept ? "all_components" : "pick_component"), ""));
  for (const node of selectedNodes()) select.add(new Option(graphLabel(node) + " · " + graphText(node), node.id));
  select.value = graphNode;
  displayComponent();
}
function selectComponent(id) {
  graphNode = id;
  graphPath = "";
  get("graph-component").value = id;
  displayComponent();
  paintPath();
}
function displayComponent() {
  const detail = get("component-details"), node = componentById.get(graphNode);
  if (!node) {
    detail.innerHTML = concept
      ? '<h4 class="next-label">' + s("priority") + '</h4>' + renderPriorityList(F.slice().sort(worstFirst))
      : "<p>" + s("select_node") + "</p>";
    return;
  }
  const paths = pathsFor(node.id), findings = findingsFor(node.id);
  detail.innerHTML = "<p><b>" + esc(graphText(node)) + "</b></p><h4>" + s("component_paths") + "</h4>" +
    "<p>" + s(paths.length ? "list_paths" : "no_paths") + "</p>" +
    paths.map(path => '<button type="button" class="graph-action" aria-pressed="' + (graphPath === path.path_id) +
      '" data-path="' + esc(path.path_id) + '"><b>' + esc(path.path_id) + "</b> " +
      path.nodes.map(id => esc(graphLabel(componentById.get(id) || {id}))).join(" → ") + "</button>").join("") +
    "<h4>" + s("component_findings") + "</h4>" +
    (findings.length ? renderPriorityList(findings) : "<p>" + s("no_component_findings") + "</p>");
}
function paintPath() {
  if (!cy) return;
  cy.elements().removeClass("unrelated chosen path-active");
  if (graphNode) cy.getElementById(graphNode).addClass("chosen");
  const path = pathsFor(graphNode).find(item => item.path_id === graphPath);
  if (!path) return;
  cy.elements().addClass("unrelated");
  path.nodes.forEach((id, index) => {
    cy.getElementById(id).removeClass("unrelated").addClass("path-active");
    if (!index) return;
    const previous = path.nodes[index - 1];
    cy.edges().filter(edge => {
      const a = edge.data("source"), b = edge.data("target");
      return (a === previous && b === id) || (edge.data("shared") === "yes" && pairKey(a, b) === pairKey(previous, id));
    }).removeClass("unrelated").addClass("path-active");
  });
}
function zoomGraph(factor) {
  if (!cy) return;
  cy.zoom({level: cy.zoom() * factor, renderedPosition: {x: cy.width() / 2, y: cy.height() / 2}});
}
function wireTopology() {
  get("graph-evidence").closest("label").hidden = !graphNodes.some(isEvidenceNode);
  get("graph-evidence").addEventListener("change", graph);
  get("graph-component").addEventListener("change", event => selectComponent(event.target.value));
  get("fit-graph").addEventListener("click", () => cy?.fit(undefined, 28));
  get("zoom-in").addEventListener("click", () => zoomGraph(1.22));
  get("zoom-out").addEventListener("click", () => zoomGraph(1 / 1.22));
  get("component-details").addEventListener("click", event => {
    const target = event.target.closest("button");
    if (!target) return;
    const path = target.dataset.path;
    if (path) {
      graphPath = graphPath === path ? "" : path;
      displayComponent();
      get("component-details").querySelector("[data-path='" + CSS.escape(path) + "']")?.focus();
      paintPath();
    }
    if (target.dataset.inspect) {
      const related = graphNode ? findingsFor(graphNode).map(f => f.finding_id) : [target.dataset.inspect];
      openDrawer(target.dataset.inspect, related);
    }
  });
  let lastWidth = 0;
  new ResizeObserver(() => {
    const width = graphArea().clientWidth;
    if (!cy || !width || width === lastWidth) return;
    if (lastWidth && (lastWidth < 560) !== (width < 560)) graph();
    else { cy.resize(); cy.fit(undefined, 28); }
    lastWidth = width;
  }).observe(graphArea());
}
