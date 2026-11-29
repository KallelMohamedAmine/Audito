// System map: components coloured by danger, grown from the Internet outwards; attack paths animate in red.
import { useEffect, useMemo, useRef, useState } from 'react';
import cytoscape from 'cytoscape';
import { Heading } from '@astryxdesign/core/Heading';
import { Text } from '@astryxdesign/core/Text';
import { Button } from '@astryxdesign/core/Button';
import { useNav } from '../App';
import { D, F, isLive, reducedMotion, sevOf, worst } from '../data';
import { RiskDot, SevPill, stagger } from '../ui';

const SEV_COLOR: Record<string, string> = { crit: '#D82E46', high: '#E8622C', med: '#E3A21A', low: '#2868E1', ok: '#2868E1', muted: '#8C93A1' };
const TYPE_LABEL: Record<string, string> = {
  internet: 'Internet', service: 'service', datastore: 'database', network: 'network', secret: 'secret',
  port: 'port', dependency: 'dependency', policy: 'policy',
};
const nodeSev = (id: string) => {
  const fs = F.filter(f => f.node_id === id && isLive(f));
  return fs.length ? worst(fs) : null;
};

export function MapView() {
  const { open } = useNav();
  const box = useRef<HTMLDivElement>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);
  const paths: any[] = D.attack_paths || [];
  const [path, setPath] = useState<string | null>(paths[0]?.path_id ?? null);
  const [node, setNode] = useState<string | null>(null);

  useEffect(() => {
    if (!box.current) return;
    const els: any[] = [];
    (D.graph?.nodes || []).forEach((n: any) => {
      const sev = nodeSev(n.id), struct = ['network', 'port', 'dependency', 'policy'].includes(n.type);
      els.push({ data: {
        id: n.id, label: n.label || n.name || n.id, type: n.type, sev: sev || 'none',
        fill: n.type === 'internet' ? '#0C0C0C' : sev ? SEV_COLOR[sev] : struct ? '#FFFFFF' : '#E9EFFC',
        ring: sev ? SEV_COLOR[sev] : n.type === 'internet' ? '#0C0C0C' : '#A9BDEB',
        ink: n.type === 'internet' || (sev && sev !== 'med') ? '#FFFFFF' : '#0C0C0C',
      } });
    });
    const ids = new Set(els.map(e => e.data.id)), pairs = new Map<string, any>();
    (D.graph?.links || D.graph?.edges || []).forEach((l: any, i: number) => {
      if (!ids.has(l.source) || !ids.has(l.target)) return;
      const back = pairs.get(`${l.target}|${l.source}`);
      if (back) { back.data.bi = true; return; }                 // A→B and B→A: one undirected link
      const e = { data: { id: `e${i}`, source: l.source, target: l.target, bi: false } };
      pairs.set(`${l.source}|${l.target}`, e); els.push(e);
    });

    const cy = cytoscape({
      container: box.current, elements: els, minZoom: 0.35, maxZoom: 2.5,
      layout: { name: 'preset' },
      style: [
        { selector: 'node', style: {
          'background-color': 'data(fill)', 'border-width': 2, 'border-color': 'data(ring)', label: 'data(label)',
          'font-family': 'Manrope, system-ui, sans-serif', 'font-size': 12, 'font-weight': 700, color: '#0C0C0C',
          'text-valign': 'bottom', 'text-margin-y': 8, 'text-background-color': '#FFFFFF', 'text-background-opacity': 0.92,
          'text-background-padding': '3px', 'text-background-shape': 'roundrectangle', width: 38, height: 38,
          'underlay-color': 'data(ring)', 'underlay-opacity': 0, 'underlay-padding': 8, 'underlay-shape': 'ellipse',
          'transition-property': 'border-width, underlay-opacity, opacity', 'transition-duration': 0.25,
        } as any },
        { selector: 'node[type = "internet"]', style: { shape: 'round-diamond', width: 50, height: 50 } },
        { selector: 'node[type = "service"]', style: { shape: 'round-rectangle', width: 58, height: 36 } },
        { selector: 'node[type = "datastore"]', style: { shape: 'barrel', width: 46, height: 48 } },
        { selector: 'node[type = "network"]', style: { 'border-style': 'dashed', width: 30, height: 30, 'font-weight': 500, color: '#4A5160', 'font-size': 11 } },
        { selector: 'node[type = "secret"]', style: { shape: 'round-tag', width: 30, height: 30 } },
        { selector: 'node[type = "port"], node[type = "dependency"]', style: { shape: 'round-rectangle', width: 22, height: 18, 'font-size': 10 } },
        { selector: 'node[sev = "crit"]', style: { 'underlay-opacity': 0.16 } as any },
        { selector: 'edge', style: {
          width: 1.5, 'line-color': '#C9CFDA', 'target-arrow-color': '#C9CFDA', 'target-arrow-shape': 'triangle',
          'arrow-scale': 0.8, 'curve-style': 'bezier', 'transition-property': 'line-color, width, opacity', 'transition-duration': 0.25,
        } as any },
        { selector: 'edge[?bi]', style: { 'target-arrow-shape': 'none' } },
        { selector: '.faded', style: { opacity: 0.3 } },
        { selector: 'edge.hot', style: {
          'line-color': '#D82E46', 'target-arrow-color': '#D82E46', width: 3.5, 'z-index': 9,
          'line-style': 'dashed', 'line-dash-pattern': [10, 6],
        } as any },
        { selector: 'node.hot', style: { 'border-width': 3, 'border-color': '#D82E46' } },
        { selector: 'node.picked', style: { 'border-width': 4, 'border-color': '#2868E1', 'underlay-color': '#2868E1', 'underlay-opacity': 0.18 } as any },
      ],
    });
    cyRef.current = cy;

    // Layout: the Internet's component as a tree from the Internet, detached parts in a row below.
    const W = box.current.clientWidth || 900, H = box.current.clientHeight || 560;
    const comps = cy.elements().components();
    const mainC = comps.find(c => c.getElementById('internet').length > 0) || comps[0];
    const rest = comps.filter(c => c !== mainC);
    const rowH = rest.length ? 110 : 0;
    mainC?.layout({ name: 'breadthfirst', directed: false, roots: mainC.getElementById('internet').length ? ['internet'] : undefined,
      spacingFactor: 1.1, avoidOverlap: true, fit: false, boundingBox: { x1: 0, y1: 0, w: W, h: H - rowH } } as any).run();
    let x = 0;
    rest.forEach(c => {
      const w = Math.max(140, c.nodes().length * 130);
      c.layout({ name: 'grid', rows: 1, fit: false, boundingBox: { x1: x, y1: H - rowH + 20, w, h: rowH - 30 } } as any).run();
      x += w + 40;
    });
    cy.fit(undefined, 30);

    // Grow the map from the Internet outwards (one ring of neighbours at a time).
    if (!reducedMotion()) {
      const depth = new Map<string, number>();
      const root = cy.getElementById('internet');
      if (root.length) cy.elements().bfs({ roots: root, directed: false, visit: (v: any, _e: any, _u: any, _i: number, d: number) => { depth.set(v.id(), d); } } as any);
      cy.elements().style('opacity', 0);
      cy.nodes().forEach(n => {
        const d = depth.get(n.id()) ?? 4;
        n.delay(120 + d * 110).animate({ style: { opacity: 1 } } as any, { duration: 320, easing: 'ease-out-cubic' } as any);
      });
      cy.edges().forEach(e => {
        const d = Math.max(depth.get(e.source().id()) ?? 4, depth.get(e.target().id()) ?? 4);
        e.delay(160 + d * 110).animate({ style: { opacity: 1 } } as any, { duration: 320 } as any);
      });
      setTimeout(() => cy.elements().removeStyle('opacity'), 1400);
    }

    cy.on('tap', 'node', ev => setNode(ev.target.id()));
    cy.on('tap', ev => { if (ev.target === cy) setNode(null); });
    cy.on('mouseover', 'node', ev => { box.current!.style.cursor = 'pointer'; ev.target.style('border-width', 4); });
    cy.on('mouseout', 'node', ev => { box.current!.style.cursor = ''; ev.target.removeStyle('border-width'); });
    return () => { cy.destroy(); cyRef.current = null; };
  }, []);

  // Highlight the chosen attack path and march the red dashes along it.
  useEffect(() => {
    const cy = cyRef.current; if (!cy) return;
    cy.elements().removeClass('faded hot');
    const p = paths.find(x => x.path_id === path);
    if (!p) return;
    cy.elements().addClass('faded');
    p.nodes.forEach((id: string, i: number) => {
      cy.getElementById(id).removeClass('faded').addClass('hot');
      if (i) cy.edges().filter(e => (e.source().id() === p.nodes[i - 1] && e.target().id() === id)
        || (e.data('bi') && e.source().id() === id && e.target().id() === p.nodes[i - 1])).removeClass('faded').addClass('hot');
    });
    if (reducedMotion()) return;
    let raf = 0, off = 0;
    const tick = () => { off = (off + 0.6) % 160; cy.edges('.hot').style('line-dash-offset', -off); raf = requestAnimationFrame(tick); };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [path]);

  useEffect(() => {
    const cy = cyRef.current; if (!cy) return;
    cy.nodes().removeClass('picked');
    if (node) cy.getElementById(node).addClass('picked');
  }, [node]);

  const n = useMemo(() => (D.graph?.nodes || []).find((x: any) => x.id === node), [node]);
  const nodeFindings = n ? F.filter(f => f.node_id === n.id).sort((a, b) => b.risk_score - a.risk_score) : [];

  return (
    <>
      <header className="page-head rise" style={stagger(0)}>
        <Heading level={1}>System map</Heading>
        <Text color="secondary">Every component of the repository, coloured by its most severe finding. Paths start from the Internet.</Text>
      </header>
      <div className="map-wrap">
        <section className="block map-card rise" style={stagger(1)}>
          <div ref={box} className="graph" role="img" aria-label="System map of the repository" />
          <div className="legend map-legend">
            <span><i className="fill-crit" />Critical</span><span><i className="fill-high" />High</span>
            <span><i className="fill-med" />Medium</span><span><i className="fill-low" />Low / clean</span>
            <span><i className="fill-struct" />structure</span>
          </div>
        </section>
        <div className="col">
          <section className="block rise" style={stagger(2)}>
            <header className="block-head row">
              <Heading level={2}>Paths from the Internet</Heading>
              {path && <Button size="sm" variant="ghost" label="Clear" onClick={() => setPath(null)} />}
            </header>
            {paths.length ? (
              <div className="paths">
                {paths.map((p, i) => (
                  <button key={p.path_id} className="path slide" style={stagger(i)} data-path={p.path_id}
                    aria-pressed={path === p.path_id} onClick={() => setPath(path === p.path_id ? null : p.path_id)}>
                    <span className="path-id">{p.path_id}</span>
                    <span className="path-hops">
                      {p.nodes.map((id: string, k: number) => (
                        <span key={k} className="hop">{k > 0 && <i aria-hidden="true">→</i>}<code>{id}</code></span>
                      ))}
                    </span>
                  </button>
                ))}
              </div>
            ) : <Text color="secondary">No sensitive component is reachable from the Internet.</Text>}
          </section>
          <section className="block rise" style={stagger(3)} aria-live="polite">
            {!n ? (
              <Text color="secondary">Click a component on the map to see its findings.</Text>
            ) : (
              <div className="node-card" key={n.id}>
                <Heading level={3}>{n.label || n.name || n.id}</Heading>
                <Text type="supporting" color="secondary" display="block">
                  {TYPE_LABEL[n.type] || n.type} · <code>{n.id}</code>{n.image ? <> · <code>{n.image}</code></> : null}
                </Text>
                <ol className="rows compact">
                  {nodeFindings.map((f, i) => (
                    <li key={f.finding_id} className="rowi slide" style={stagger(i)}>
                      <button className="row-btn" data-finding={f.finding_id} onClick={() => open({ kind: 'finding', id: f.finding_id })}>
                        <RiskDot f={f} /><span className="row-main"><span className="row-title">{f.title}</span></span>
                        <span className="row-end"><SevPill f={f} /></span>
                      </button>
                    </li>
                  ))}
                  {!nodeFindings.length && <li className="empty">No finding on this component.</li>}
                </ol>
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  );
}
