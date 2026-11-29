// Detail drawer: one finding (why, debate, score, ANCS control, fix, verifier) or one ANCS control.
import { useEffect, useState } from 'react';
import { Drawer, DrawerHeader } from '@astryxdesign/core/Drawer';
import { Layout, LayoutContent } from '@astryxdesign/core/Layout';
import { TabList, Tab } from '@astryxdesign/core/TabList';
import { Heading } from '@astryxdesign/core/Heading';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { Link } from '@astryxdesign/core/Link';
import { Button } from '@astryxdesign/core/Button';
import type { Sheet } from '../App';
import { BY_ID, controlState, controlTitle, D, findingsOnControl, refPage, refUrl, SEV_LABEL, summaryOf, VERDICT } from '../data';
import { Rich, RiskDot, SevPill, stagger } from '../ui';

const TABS: [string, string][] = [['why', 'Why'], ['debate', 'Council debate'], ['score', 'Score'], ['ancs', 'ANCS control'], ['fix', 'Fix'], ['verif', 'Verifier']];

function Evidence({ list }: { list: any[] }) {
  if (!list || !list.length) return <Text color="secondary">—</Text>;
  return <>{list.map((e, i) => (
    <figure className="ev" key={i}>
      <figcaption><code>{e.file}:{e.line}</code></figcaption>
      <pre>{e.snippet}</pre>
    </figure>
  ))}</>;
}

function ControlText({ id, hit }: { id: string; hit?: string }) {
  const c = D.controls?.[id];
  const page = refPage(id);
  const list = (arr: string[] = []) => (
    <ul className="ver">{arr.map((v, i) => <li key={i} className={hit && v === hit ? 'hit' : ''}>{v}</li>)}</ul>
  );
  return (
    <div className="control-text">
      <Heading level={3}>{id} · {c ? c.title : controlTitle(id)}</Heading>
      {c?.domain && <Text type="supporting" color="secondary" display="block">{c.domain}</Text>}
      <p><Link href={refUrl(id)} isExternalLink weight="semibold">{page ? `Read it in the ANCS Référentiel (p. ${page})` : 'Open the ANCS Référentiel'}</Link></p>
      {!c ? <Text color="secondary">Detailed text not included for this control.</Text> : <>
        <h4>Description</h4><p>{c.description}</p>
        <h4>Verifications to perform</h4>{list(c.verifications)}
        <h4>Means of verification</h4>{list(c.moyens)}
        <h4>Expected evidence</h4>{list(c.preuves)}
      </>}
    </div>
  );
}

function Diff({ patch }: { patch: string }) {
  return (
    <pre className="diff">{patch.split('\n').map((l, i) => {
      const cls = l.startsWith('+') && !l.startsWith('+++') ? 'add' : l.startsWith('-') && !l.startsWith('---') ? 'del' : l.startsWith('@@') ? 'hunk' : '';
      return <span key={i} className={cls}>{l}{'\n'}</span>;
    })}</pre>
  );
}

function Factor({ k, v, max, reason, i }: { k: string; v: number; max: number; reason: string; i: number }) {
  return (
    <li className="factor slide" style={stagger(i)}>
      <span className="f-k">{k}</span>
      <span className="f-bar"><i className="grow" style={{ width: `${Math.min(100, (v / max) * 100)}%`, ...stagger(i) }} /></span>
      <span className="f-v tnum">{v}</span>
      <span className="f-r">{reason}</span>
    </li>
  );
}

function FindingTab({ f, tab }: { f: any; tab: string }) {
  const tr = D.transcripts?.[f.finding_id] || {};
  const [copied, setCopied] = useState(false);
  if (tab === 'why') return (<>
    <h4>ANCS verification not met · {f.ancs_control}</h4><p>{f.failed_verification || '—'}</p>
    <h4>Evidence in the repository</h4><Evidence list={f.evidence} />
    <h4>Component</h4><p><code>{f.node_id}</code></p>
    {f.attack_path?.length ? <><h4>Attack path</h4><p className="hops">{f.attack_path.map((x: string, i: number) => <span key={i}>{i > 0 && ' → '}<code>{x}</code></span>)}</p></> : null}
  </>);
  if (tab === 'debate') {
    if (!f.reviewed_by_council) return <Text color="secondary">This finding was not reviewed by the AI council (deterministic explanation).</Text>;
    const q = tr.defender_queries?.queries || [];
    return (
      <div className="debate">
        <div className="voice auditor" style={stagger(0)}><span className="who">Auditor</span><p>{f.auditor_argument || '—'}</p></div>
        <div className="voice defender" style={stagger(3)}><span className="who">Defender</span><p>{f.defender_argument || '—'}</p>
          {q.length > 0 && <><h4>Defender searches</h4><p className="mono small">{q.map((x: any, i: number) => <span key={i}>{x.tool}({x.arg})<br /></span>)}</p></>}
          {(f.defender_evidence || []).length > 0 && <><h4>Compensating-control evidence</h4><Evidence list={f.defender_evidence} /></>}
        </div>
        <div className="voice judge" style={stagger(6)}><span className="who">Judge · {VERDICT[f.verdict] || f.verdict}</span><p>{summaryOf(f)}</p></div>
      </div>
    );
  }
  if (tab === 'score') {
    const x = f.factors || {}, raw = x.S * x.W * (1 - x.M) * x.C;
    return (<>
      <div className="formula">Risk = min(100, {x.S} × {x.W} × (1 − {x.M}) × {x.C}) = {raw.toFixed(1)} → <b>{Math.round(f.risk_score)}</b> · {SEV_LABEL[f.verdict === 'DISMISSED' ? 'ok' : ({ 'Critique': 'crit', 'Élevée': 'high', 'Moyenne': 'med', 'Faible': 'low' } as any)[f.criticality] || 'low']}</div>
      <ul className="factors">
        <Factor i={0} k="S" v={x.S} max={100} reason={x.S_reason} />
        <Factor i={1} k="W" v={x.W} max={1.5} reason={x.W_reason} />
        <Factor i={2} k="M" v={x.M} max={1} reason={x.M_reason} />
        <Factor i={3} k="C" v={x.C} max={1.5} reason={x.C_reason} />
      </ul>
      <Text type="supporting" color="secondary" display="block">S severity · W exposure weight · M mitigation · C confidence. The Judge's factors are bounded by code, then the score is recomputed.</Text>
    </>);
  }
  if (tab === 'ancs') return <ControlText id={f.ancs_control} hit={f.failed_verification} />;
  if (tab === 'fix') {
    const r = f.remediation || {};
    const copy = () => {
      const done = () => { setCopied(true); setTimeout(() => setCopied(false), 1600); };
      const fallback = () => { const ta = document.createElement('textarea'); ta.value = r.proposed_patch; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); done(); };
      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(r.proposed_patch).then(done, fallback); else fallback();
    };
    return (<>
      <p className="fix-sum"><Rich text={r.summary} /></p>
      <div className="chips"><Token size="sm" label={`Priority ${r.priority || '—'}`} /><Token size="sm" label={`Effort ${r.effort_hj ?? '?'} person-days`} /></div>
      {r.proposed_patch ? <>
        <div className="fix-bar"><Button size="sm" label={copied ? 'Copied' : 'Copy the fix'} onClick={copy} /></div>
        <Diff patch={r.proposed_patch} />
      </> : <Text color="secondary">No automatic patch proposed; follow the recommendation above.</Text>}
      <Text type="supporting" color="secondary" display="block">Proposed only: apply it yourself, run audito again, then compare with audito compare.</Text>
    </>);
  }
  if (tab === 'verif') return (f.verifier_notes || []).length
    ? <ul className="ver">{f.verifier_notes.map((n: string, i: number) => <li key={i}>{n}</li>)}</ul>
    : <Text color="secondary">No correction: the council output passed every check.</Text>;
  return null;
}

export function Detail({ sheet, onClose, onSwitch }: { sheet: Sheet; onClose: () => void; onSwitch: (s: Sheet) => void }) {
  const [tab, setTab] = useState('why');
  const [last, setLast] = useState<Sheet>(sheet);
  useEffect(() => { if (sheet) { setLast(sheet); setTab(sheet.tab || 'why'); } }, [sheet]);
  const s = sheet || last;                              // keep content while the drawer slides out
  const f = s?.kind === 'finding' ? BY_ID[s.id] : null;

  let header: React.ReactNode = null, body: React.ReactNode = null;
  if (f) {
    header = <DrawerHeader title={f.title} onOpenChange={() => onClose()}
      subtitle={<span className="chips"><SevPill f={f} /><span className="chip">Risk {Math.round(f.risk_score)}</span><span className="chip">{VERDICT[f.verdict] || f.verdict}</span><span className="chip">ANCS {f.ancs_control}</span>{f.reviewed_by_council && <Token size="sm" color="blue" label="AI-reviewed" />}</span>} />;
    body = (<>
      {summaryOf(f) && <p className="summary">{summaryOf(f)}</p>}
      <TabList value={tab} onChange={setTab} hasDivider size="sm">
        {TABS.map(([k, l]) => <Tab key={k} value={k} label={l} />)}
      </TabList>
      <div className="tab-body" key={tab} data-tab-body={tab}><FindingTab f={f} tab={tab} /></div>
    </>);
  } else if (s?.kind === 'control') {
    const st = controlState(s.id), fs = findingsOnControl(s.id).sort((a, b) => b.risk_score - a.risk_score);
    header = <DrawerHeader title={`${s.id} · ${controlTitle(s.id)}`} onOpenChange={() => onClose()}
      subtitle={<span className="chips"><SevPill sev={st} label={st === 'ok' ? 'Assessed, no finding' : undefined} /></span>} />;
    body = (<>
      {fs.length > 0 && <><h4>Related findings</h4>
        <ol className="rows compact">{fs.map((x, i) => (
          <li key={x.finding_id} className="rowi slide" style={stagger(i)}>
            <button className="row-btn" data-finding={x.finding_id} onClick={() => onSwitch({ kind: 'finding', id: x.finding_id })}>
              <RiskDot f={x} /><span className="row-main"><span className="row-title">{x.title}</span><span className="row-sub"><code>{x.node_id}</code></span></span>
              <span className="row-end"><SevPill f={x} /></span>
            </button>
          </li>))}
        </ol></>}
      <div className="tab-body"><ControlText id={s.id} /></div>
    </>);
  }

  return (
    <Drawer isOpen={!!sheet} onOpenChange={o => { if (!o) onClose(); }} label={f ? f.title : s ? `Control ${s.id}` : 'Details'} width={620}>
      <Layout header={header} content={<LayoutContent>{body}</LayoutContent>} />
    </Drawer>
  );
}
