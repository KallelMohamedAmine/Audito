const D = JSON.parse(document.getElementById("audit-data").textContent);
const get = id => document.getElementById(id);
const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, character => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[character]);
const icons = {
  shield:[[4,5],[12,2],[20,5],[19,14],[16,18],[12,21],[8,18],[5,14],[4,5],null,[8,11],[11,14],[16,9]],
  grid:[[3,3],[10,3],[10,10],[3,10],[3,3],null,[14,3],[21,3],[21,10],[14,10],[14,3],null,[3,14],[10,14],[10,21],[3,21],[3,14],null,[14,14],[21,14],[21,21],[14,21],[14,14]],
  network:[[3,15],[8,15],[12,6],[16,15],[21,15],null,[12,6],[12,19]],
  flag:[[5,21],[5,4],[15,4],[16,6],[21,6],[18,11],[21,15],[15,15],[14,13],[5,13]],
  checklist:[[5,3],[19,3],[19,21],[5,21],[5,3],null,[8,8],[9,9],[11,7],null,[13,8],[16,8],null,[8,14],[9,15],[11,13],null,[13,14],[16,14]],
  globe:[[2,12],[22,12],null,[12,2],[8,6],[7,12],[8,18],[12,22],[16,18],[17,12],[16,6],[12,2]],
  gateway:[[3,6],[21,6],[21,18],[3,18],[3,6],null,[7,12],[16,12],null,[13,9],[16,12],[13,15]],
  service:[[4,4],[12,2],[20,6],[20,16],[12,21],[4,16],[4,7],[12,12],[20,6],null,[12,12],[12,21]],
  datastore:[[4,7],[4,17],[6,20],[12,21],[18,20],[20,17],[20,7],null,[4,12],[7,15],[12,16],[17,15],[20,12]],
  worker:[[12,2],[12,6],null,[12,18],[12,22],null,[2,12],[6,12],null,[18,12],[22,12],null,[5,5],[8,8],null,[16,16],[19,19],null,[5,19],[8,16],null,[16,8],[19,5]],
  report:[[6,2],[14,2],[19,7],[19,22],[6,22],[6,2],null,[14,2],[14,7],[19,7],null,[9,12],[16,12],null,[9,16],[16,16]]
};
function icon(parent, type, size = 18) {
  const canvas = document.createElement("canvas");
  canvas.width = 48; canvas.height = 48; canvas.style.width = size + "px"; canvas.style.height = size + "px";
  canvas.className = "icon"; canvas.setAttribute("aria-hidden","true");
  parent.append(canvas);
  const c = canvas.getContext("2d");
  c.scale(2,2); c.lineWidth = 1.65; c.lineCap = "round"; c.lineJoin = "round"; c.strokeStyle = getComputedStyle(parent).color;
  c.beginPath(); let start = true;
  for (const point of icons[type] || icons.service) {
    if (!point) { start = true; continue; }
    if (start) c.moveTo(...point); else c.lineTo(...point);
    start = false;
  }
  c.stroke();
  c.beginPath();
  if (type === "globe") c.arc(12,12,10,0,Math.PI*2);
  if (type === "datastore") c.ellipse(12,7,8,4,0,0,Math.PI*2);
  if (type === "worker") c.arc(12,12,6,0,Math.PI*2);
  c.stroke();
}
const findings = D.findings.slice().sort((a,b)=>b.risk_score-a.risk_score);
const severityNames = {Critique:"Critical",Élevée:"High",Moyenne:"Medium",Faible:"Low"};
const styles = finding => finding.criticality === "Moyenne" ? "medium" : finding.criticality === "Faible" ? "low" : "";
const nodeMap = new Map(D.graph.nodes.map(node=>[node.id,node]));
const graph = D.graph.nodes.filter(node=>["internet","service","network","datastore"].includes(node.type));
const linkList = (D.graph.links || D.graph.edges || []).filter(link => graph.some(node=>node.id===link.source) && graph.some(node=>node.id===link.target));
const links = [];
for (const link of linkList) {
  const shared = link.type === "SHARES_NET";
  if (shared && links.some(item=>item.shared && item.source===link.target && item.target===link.source)) continue;
  links.push({...link,shared});
}
const related = id => findings.filter(finding=>finding.node_id===id);
const name = id => nodeMap.get(id)?.label || id;
const src = finding => finding.evidence?.[0] ? finding.evidence[0].file + ":" + finding.evidence[0].line : finding.node_id;
const recordedPaths = (D.attack_paths || []).filter(path =>
  path.nodes.every((node,index) => graph.some(item=>item.id===node) &&
    (index===0 || links.some(edge=>edgeFollows(edge,path.nodes[index-1],node))))
);
const pathOptions = id => recordedPaths.filter(path=>path.nodes.includes(id));
let component = "", relationship = null, activePath = "", positions = new Map();

function edgeFollows(edge, from, to) {
  return (edge.source===from && edge.target===to) || (edge.shared && edge.source===to && edge.target===from);
}

function pathEndingAt(id) {
  return pathOptions(id).find(path=>path.nodes.at(-1)===id);
}

function currentPath() {
  return recordedPaths.find(path=>path.path_id===activePath);
}

function metrics() {
  const critical = findings.filter(finding=>["Critique","Élevée"].includes(finding.criticality)).length;
  const reviewed = findings.filter(finding=>finding.reviewed_by_council && D.transcripts[finding.finding_id] && !D.transcripts[finding.finding_id].error).length;
  const coverage = Object.entries(D.scoreboard.coverage).filter(([,state])=>state==="assessed_code");
  const data = [
    ["shield","","ANCS readiness",Math.round(D.scoreboard.readiness_pct)+"%","Across "+coverage.length+" code-assessed controls"],
    ["flag","risk","Findings",findings.length,critical+" critical or high"],
    ["report","review","Council reviews",reviewed,"Recorded reviews"],
    ["checklist","scope","Code coverage",coverage.length+"/"+D.control_ids.length,"ANCS controls assessed in code"]
  ];
  get("metrics").innerHTML = data.map(([symbol,style,label,value,caption])=>'<div class="metric"><span class="metric-icon '+style+'" data-icon="'+symbol+'"></span><div><strong>'+value+'</strong><div class="name">'+label+'</div><small>'+caption+'</small></div></div>').join("");
  get("coverage-summary").textContent = coverage.length+" of "+D.control_ids.length+" ANCS controls were assessed against code.";
  get("coverage-controls").innerHTML = coverage.map(([id])=>'<span title="'+escapeHtml(D.control_titles[id])+'">'+escapeHtml(id)+'</span>').join("");
}

function computePositions() {
  const narrow = get("stage").clientWidth < 465;
  const exposed = new Set(links.filter(edge=>edge.type==="EXPOSES").map(edge=>edge.target));
  const isolatedNetworks = new Set(graph.filter(node=>node.type==="network" && node.internal &&
    links.filter(edge=>edge.source===node.id || edge.target===node.id).length === 1).map(node=>node.id));
  const workerNodes = new Set(links.filter(edge=>isolatedNetworks.has(edge.source)||isolatedNetworks.has(edge.target)).map(edge=>isolatedNetworks.has(edge.source)?edge.target:edge.source));
  const buckets = {
    internet:graph.filter(node=>node.type==="internet"),
    gateway:graph.filter(node=>exposed.has(node.id)),
    app:graph.filter(node=>node.type==="service" && !exposed.has(node.id) && !workerNodes.has(node.id)),
    data:graph.filter(node=>node.type==="datastore"),
    network:graph.filter(node=>node.type==="network" && !isolatedNetworks.has(node.id)),
    worker:graph.filter(node=>workerNodes.has(node.id)),
    private:graph.filter(node=>isolatedNetworks.has(node.id))
  };
  const wide = {internet:[[.105,.33]],gateway:[[.34,.29]],app:[[.56,.27]],data:[[.81,.25],[.87,.52]],network:[[.53,.55]],worker:[[.44,.865]],private:[[.71,.865]]};
  const mobile = {internet:[[.26,.185]],gateway:[[.72,.185]],app:[[.18,.465]],data:[[.52,.45],[.82,.45]],network:[[.51,.64]],worker:[[.31,.88]],private:[[.71,.88]]};
  positions = new Map();
  for (const [kind,nodes] of Object.entries(buckets)) {
    const spots = (narrow ? mobile : wide)[kind];
    nodes.forEach((node,index)=>{const [x,y] = spots[index] || spots[0]; positions.set(node.id,[x,y+(index>=spots.length?.13*index:0),kind]);});
  }
  return narrow;
}
function renderMap() {
  if (get("map-content").hidden) return;
  const narrow = computePositions();
  const nodes = get("map-nodes");
  const nodeFocus = document.activeElement?.dataset?.node;
  const path = currentPath();
  nodes.innerHTML = graph.map(node=>{
    const spot=positions.get(node.id);
    if(!spot) return "";
    const own = related(node.id), finding = own[0];
    const symbol = {internet:"globe",gateway:"gateway",data:"datastore",network:"network",private:"network",worker:"worker",app:"service"}[spot[2]];
    const selected=component===node.id, onPath=path?.nodes.includes(node.id);
    const label=name(node.id)+", "+own.length+(own.length===1?" finding":" findings")+(onPath?", on highlighted path":"");
    return '<button type="button" class="map-item'+(onPath?' on-path':'')+'" data-node="'+escapeHtml(node.id)+'" data-type="'+node.type+'" aria-label="'+escapeHtml(label)+'" aria-controls="related-list" aria-pressed="'+selected+'" style="left:'+(spot[0]*100)+'%;top:'+(spot[1]*100)+'%"><span class="map-icon" data-icon="'+symbol+'">'+(finding?'<i class="map-dot '+styles(finding)+'"></i>':'')+'</span><span class="map-name" translate="no">'+escapeHtml(name(node.id))+'</span></button>';
  }).join("");
  nodes.querySelectorAll("[data-icon]").forEach(el=>icon(el,el.dataset.icon,narrow?17:20));
  if (nodeFocus) nodes.querySelector('[data-node="'+CSS.escape(nodeFocus)+'"]')?.focus();
  drawLinks();
}
function isHighlighted(link) {
  const path = currentPath();
  if (path) return path.nodes.some((node,index)=>index>0 && edgeFollows(link,path.nodes[index-1],node));
  return component && (link.source===component || link.target===component);
}
function drawLinks() {
  const stage=get("stage"), canvas=get("connections"), width=stage.clientWidth,height=stage.clientHeight,dpr=devicePixelRatio||1;
  if (!width) return;
  canvas.width=width*dpr; canvas.height=height*dpr;
  const context=canvas.getContext("2d"); context.scale(dpr,dpr); context.lineCap="round";
  const theme=getComputedStyle(stage);
  const palette={
    active:theme.getPropertyValue("--map-active").trim(),
    route:theme.getPropertyValue("--map-route").trim(),
    shared:theme.getPropertyValue("--map-shared").trim()
  };
  for(const edge of links) {
    const source=positions.get(edge.source), dest=positions.get(edge.target);
    if(!source||!dest)continue;
    const x1=source[0]*width,y1=source[1]*height-7,x2=dest[0]*width,y2=dest[1]*height-7;
    const dx=x2-x1,dy=y2-y1,distance=Math.hypot(dx,dy),unitX=dx/distance,unitY=dy/distance;
    const inset=width<465?17:21;
    const a=x1+inset*unitX,b=y1+inset*unitY,c=x2-inset*unitX,d=y2-inset*unitY;
    const bend=edge.shared?Math.min(27,distance*.14):Math.abs(dy)>25?14:0;
    const cx=(a+c)/2-unitY*bend,cy=(b+d)/2+unitX*bend;
    const active=isHighlighted(edge);
    context.strokeStyle=active?palette.active:edge.shared?palette.shared:palette.route;
    context.globalAlpha=component&&!active?.56:1;
    context.lineWidth=active?2.5:1.55;context.setLineDash(edge.shared?[4,5]:[]);
    context.beginPath();context.moveTo(a,b);context.quadraticCurveTo(cx,cy,c,d);context.stroke();
    if (!edge.shared) {
      const angle=Math.atan2(d-cy,c-cx);context.setLineDash([]);context.beginPath();
      context.moveTo(c-6*Math.cos(angle-.49),d-6*Math.sin(angle-.49));context.lineTo(c,d);
      context.lineTo(c-6*Math.cos(angle+.49),d-6*Math.sin(angle+.49));context.stroke();
    }
  }
  context.globalAlpha=1;
}
function renderMatrix() {
  const ids = [...positions.keys()];
  const header='<thead><tr><th scope="col">Source</th>'+ids.map(id=>'<th scope="col">'+escapeHtml(name(id))+'</th>').join("")+'</tr></thead>';
  const cells = (row,col) => {
    const linkIndex=links.findIndex(edge=>(edge.source===row && edge.target===col) || (edge.shared && edge.source===col && edge.target===row));
    if (linkIndex<0) return '<td'+(row===col?' class="self"':'')+'></td>';
    const edge=links[linkIndex], label=name(row)+(edge.shared?" shares a network with ":" connects to ")+name(col);
    return '<td><button class="matrix-cell '+(edge.shared?'member':'direct')+(activePath&&isHighlighted(edge)?' path':'')+'" type="button" data-edge="'+linkIndex+'" data-source="'+escapeHtml(row)+'" aria-label="'+escapeHtml(label)+'" aria-pressed="'+(relationship?.index===linkIndex&&relationship.source===row)+'">'+(edge.shared?'·':'→')+'</button></td>';
  };
  get("matrix").innerHTML=header+'<tbody>'+ids.map(row=>'<tr><th scope="row">'+escapeHtml(name(row))+'</th>'+ids.map(col=>cells(row,col)).join("")+'</tr>').join("")+'</tbody>';
}
function changeView(view) {
  document.body.dataset.view=view;
  get("map-view").setAttribute("aria-pressed",view==="map");
  get("matrix-view").setAttribute("aria-pressed",view==="matrix");
  get("map-content").hidden=view!=="map";
  get("matrix-content").hidden=view!=="matrix";
  if(view==="map") renderMap(); else renderMatrix();
}
function refreshPath() {
  const path = currentPath(), paths = pathOptions(component);
  const focusedNode = document.activeElement?.dataset?.trailNode;
  const title = get("path-title"), detail = get("path-detail");
  get("path-control").hidden=!paths.length;
  get("paths").replaceChildren(new Option("No highlight",""),...paths.map(item=>
    new Option(item.path_id+" · "+name(item.nodes.at(-1)),item.path_id)));
  get("paths").value=activePath;
  get("active-key").hidden=!path;
  get("active-key-text").textContent=path?"Highlighted path "+path.path_id:"";

  if (!path) {
    title.textContent=component && !paths.length ? "No recorded path" : "Recorded paths";
    detail.textContent=component
      ? (paths.length ? "Choose a path to highlight its connections." : "This map shows no recorded Internet path through "+name(component)+".")
      : "Select a component to see its paths and findings.";
    return;
  }
  title.textContent="Highlighted path "+path.path_id;
  detail.innerHTML='<ol class="path-steps">'+path.nodes.map(id=>{
    const selected=id===component;
    return '<li><button type="button" data-trail-node="'+escapeHtml(id)+'" aria-pressed="'+selected+'" translate="no">'+escapeHtml(name(id))+'</button></li>';
  }).join("")+'</ol>';
  if(focusedNode)detail.querySelector('[data-trail-node="'+CSS.escape(focusedNode)+'"]')?.focus();
}

function refreshInspector() {
  const rows = component ? related(component) : findings;
  get("component").value=component;
  get("clear-component").disabled=!component;
  const type=nodeMap.get(component)?.type;
  const typeNames={service:"Service",datastore:"Datastore",network:"Network",internet:"Public entry"};
  get("inspector-title").innerHTML=component
    ? 'Evidence for <span class="evidence-component" translate="no">'+escapeHtml(name(component))+'</span>'
    : "Component evidence";
  get("inspector-summary").textContent=component
    ? (typeNames[type] || "Component")+" · "+rows.length+(rows.length===1?" finding":" findings")+" in this audit"
    : "Highest-risk findings in this run";
  get("findings-scope").textContent=component?"Findings":"Priority findings";
  let rel=get("relationship");
  rel.hidden=!relationship;
  if(relationship){
    const edge=links[relationship.index];
    rel.textContent=name(edge.source)+(edge.shared?" shares a network with ":" connects to ")+name(edge.target)+".";
  }
  get("related-list").innerHTML=rows.slice(0,5).map(finding=>'<button type="button" class="priority" data-finding="'+escapeHtml(finding.finding_id)+'"><span class="score '+styles(finding)+'">'+Math.round(finding.risk_score)+'</span><span class="priority-title">'+escapeHtml(finding.title)+'<span class="source">'+escapeHtml(src(finding))+' · ANCS '+escapeHtml(finding.ancs_control)+'</span></span></button>').join("") || '<p class="no-results">'+(component?'No findings recorded for this component.':'This audit reported no findings.')+'</p>';
}
function selectComponent(id, connecting=null) {
  const keepPath = !connecting && currentPath()?.nodes.includes(id);
  component=id; relationship=connecting;
  if(!keepPath) activePath=connecting?"":pathEndingAt(id)?.path_id || "";
  refreshPath();
  refreshInspector();
  if(dataView()==="map") renderMap(); else renderMatrix();
}
const dataView=()=>document.body.dataset.view;
function renderFindings() {
  const query=get("query").value.trim().toLowerCase(), selected=get("severity").value;
  const rows=findings.filter(finding=>(!selected||finding.criticality===selected)&&(!query||[finding.title,src(finding),finding.ancs_control,finding.node_id].join(" ").toLowerCase().includes(query)));
  get("result-count").textContent=rows.length+" of "+findings.length+" shown";
  get("findings-table").tBodies[0].innerHTML=rows.map(finding=>{
    const verdict=escapeHtml(finding.verdict.charAt(0)+finding.verdict.slice(1).toLowerCase()),control=escapeHtml(finding.ancs_control);
    return '<tr><td><span class="score '+styles(finding)+'">'+Math.round(finding.risk_score)+'</span></td><td><button class="finding-button" type="button" data-finding="'+escapeHtml(finding.finding_id)+'">'+escapeHtml(finding.title)+'</button><span class="source">'+escapeHtml(src(finding))+' · '+(finding.reviewed_by_council?'Council-reviewed':'Deterministic check')+'</span><span class="source compact-fields">ANCS '+control+' · '+verdict+'</span></td><td>'+control+'</td><td>'+verdict+'</td></tr>';
  }).join("")||'<tr><td colspan="4">'+(findings.length?'No findings match these filters.':'This audit reported no findings.')+'</td></tr>';
}
let openFinding=null, drawerTrigger=null;
function openEvidence(findingId, trigger) {
  openFinding=findings.find(finding=>finding.finding_id===findingId);
  if(!openFinding)return;
  drawerTrigger=trigger;
  get("drawer-heading").innerHTML='<h2 id="finding-title">'+escapeHtml(openFinding.title)+'</h2><p>Risk '+Math.round(openFinding.risk_score)+' · '+escapeHtml(severityNames[openFinding.criticality])+' · ANCS '+escapeHtml(openFinding.ancs_control)+'</p>';
  renderDetail("evidence");
  get("drawer").showModal();
  get("close-drawer").focus();
}
function renderDetail(view) {
  document.querySelectorAll(".drawer-tabs [data-tab]").forEach(button=>button.setAttribute("aria-pressed",button.dataset.tab===view));
  const finding=openFinding;
  if(view==="evidence"){
    get("drawer-detail").innerHTML='<p>'+escapeHtml(finding.failed_verification||finding.judge_summary_en)+'</p>'+((finding.evidence||[]).map(item=>'<p><b>'+escapeHtml(item.file)+':'+escapeHtml(item.line)+'</b></p><pre>'+escapeHtml(item.snippet)+'</pre>').join("")||'<p>No source citation was recorded.</p>');
  } else if (view==="council") {
    const record=D.transcripts[finding.finding_id];
    get("drawer-detail").innerHTML=!finding.reviewed_by_council||!record||record.error?'<p>No completed council review for this finding.</p>':
      [["Auditor",finding.auditor_argument],["Defender",finding.defender_argument],["Judge",finding.judge_summary_en],["Verifier",(finding.verifier_notes||[]).join("\n")]].filter(([,value])=>value).map(([label,value])=>'<h3>'+label+'</h3><p>'+escapeHtml(value)+'</p>').join("");
  } else {
    const fix=finding.remediation||{};
    get("drawer-detail").innerHTML='<p>'+escapeHtml(fix.summary||"No proposed change was recorded.")+'</p>'+(fix.proposed_patch?'<pre>'+escapeHtml(fix.proposed_patch)+'</pre>':'');
  }
}
const timestamp=D.manifest.run_id.match(/^(\d{4}-\d\d-\d\d)T(\d\d)-(\d\d)-(\d\d)/);
const time=timestamp ? new Date(timestamp[1]+"T"+timestamp[2]+":"+timestamp[3]+":"+timestamp[4]+"Z") : null;
const runLabel=time&&!Number.isNaN(time.valueOf()) ? new Intl.DateTimeFormat(document.documentElement.lang,{dateStyle:"medium",timeStyle:"short",timeZone:"UTC",hourCycle:"h23"}).format(time) : D.manifest.run_id;
get("run-meta").textContent="Run "+runLabel+" · "+D.manifest.profile+" profile";
metrics();
document.querySelectorAll("[data-icon]").forEach(el=>icon(el,el.dataset.icon));
get("component").replaceChildren(new Option("All components",""),...graph.map(node=>new Option(name(node.id),node.id)));
selectComponent(findings.find(finding=>pathEndingAt(finding.node_id))?.node_id || "");
renderFindings();
if(location.hash==="#matrix")changeView("matrix");
get("map-view").onclick=()=>changeView("map");
get("matrix-view").onclick=()=>changeView("matrix");
get("map-nodes").onclick=event=>{const button=event.target.closest("[data-node]");if(button)selectComponent(component===button.dataset.node?"":button.dataset.node);};
get("matrix").onclick=event=>{
  const button=event.target.closest("[data-edge]");
  if(button){
    const index=Number(button.dataset.edge),source=button.dataset.source;
    selectComponent(source,{index,source});
    get("matrix").querySelector('[data-edge="'+index+'"][data-source="'+CSS.escape(source)+'"]')?.focus();
  }
};
get("component").onchange=event=>selectComponent(event.target.value);
get("clear-component").onclick=()=>{selectComponent("");get("component").focus();};
get("path-detail").onclick=event=>{
  const button=event.target.closest("[data-trail-node]");
  if(button)selectComponent(button.dataset.trailNode);
};
get("paths").onchange=event=>{activePath=event.target.value;refreshPath();if(dataView()==="map")renderMap();else renderMatrix();};
get("query").oninput=renderFindings;
get("severity").onchange=renderFindings;
document.querySelector(".masthead nav").onclick=event=>{
  const link=event.target.closest("a");if(!link)return;
  document.querySelectorAll(".masthead nav a").forEach(item=>item===link?item.setAttribute("aria-current","location"):item.removeAttribute("aria-current"));
};
document.addEventListener("click",event=>{
  const finding=event.target.closest("[data-finding]");
  if(finding)openEvidence(finding.dataset.finding,finding);
  const tab=event.target.closest(".drawer-tabs [data-tab]");
  if(tab)renderDetail(tab.dataset.tab);
});
get("close-drawer").onclick=()=>get("drawer").close();
get("drawer").addEventListener("close",()=>drawerTrigger?.focus());
new ResizeObserver(()=>renderMap()).observe(get("stage"));
