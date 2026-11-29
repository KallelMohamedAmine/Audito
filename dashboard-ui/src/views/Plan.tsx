// Action plan: proposed fixes by priority (Annex 9 of the report model). The tool never modifies code.
import { Heading } from '@astryxdesign/core/Heading';
import { Text } from '@astryxdesign/core/Text';
import { useNav } from '../App';
import { ACTIONS } from '../data';
import { CountUp, Rich, SevPill, stagger } from '../ui';

// Same schedule as the report's Annex 9 (preaudit/render/report.py PLANNING).
const PRIO: Record<string, { label: string; hint: string }> = {
  P1: { label: 'Priority 1', hint: 'Immediate (< 1 month)' },
  P2: { label: 'Priority 2', hint: 'Short term (< 3 months)' },
  P3: { label: 'Priority 3', hint: 'Medium term (< 12 months)' },
};

export function Plan() {
  const { open } = useNav();
  const by: Record<string, any[]> = { P1: [], P2: [], P3: [] };
  ACTIONS.forEach(f => (by[f.remediation.priority] || by.P2).push(f));
  const total = ACTIONS.reduce((s, f) => s + (Number(f.remediation.effort_hj) || 0), 0);
  const maxEffort = Math.max(1, ...ACTIONS.map(f => Number(f.remediation.effort_hj) || 0));
  let i = 0;

  return (
    <>
      <header className="page-head rise" style={stagger(0)}>
        <Heading level={1}>Action plan</Heading>
        <Text color="secondary">The proposed fixes, by priority, in the format of Annex 9 of the report model. Audito proposes; it never modifies your code.</Text>
      </header>
      <section className="plan-sum rise" style={stagger(1)}>
        <div><b><CountUp value={ACTIONS.length} /></b><span>actions</span></div>
        <div><b><CountUp value={Math.round(total * 10) / 10} decimals={total % 1 ? 1 : 0} /></b><span>person-days in total</span></div>
        <div className="plan-note">Decree-Law 2023-17 (Art. 25) gives one year to implement the audit's recommendations.</div>
      </section>
      {(['P1', 'P2', 'P3'] as const).map(p => by[p].length ? (
        <section key={p} className={`block prio prio-${p} rise`} style={stagger(2 + Number(p[1]))}>
          <header className="block-head row">
            <Heading level={2}>{PRIO[p].label} <span className="muted">· {by[p].length}</span></Heading>
            <Text type="supporting" color="secondary">{PRIO[p].hint}</Text>
          </header>
          <ol className="acts">
            {by[p].sort((a, b) => b.risk_score - a.risk_score).map(f => (
              <li key={f.finding_id} className="slide" style={stagger(i++)}>
                <button className="act" data-finding={f.finding_id} onClick={() => open({ kind: 'finding', id: f.finding_id, tab: 'fix' })}>
                  <span className="act-main">
                    <span className="act-what"><Rich text={f.remediation.summary} /></span>
                    <span className="act-meta"><SevPill f={f} /> {f.ancs_control} {f.ancs_control_title} · <code>{f.node_id}</code></span>
                  </span>
                  <span className="act-eff">
                    <span className="effbar"><i className="grow" style={{ width: `${((Number(f.remediation.effort_hj) || 0) / maxEffort) * 100}%` }} /></span>
                    <span className="tnum">{f.remediation.effort_hj ?? '?'} d</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </section>
      ) : null)}
      {!ACTIONS.length && <Text color="secondary">No action to plan.</Text>}
    </>
  );
}
