// Overview: the readiness lens (the logo's two rings as a gauge), the 14 controls, what to fix first.
import { Heading } from '@astryxdesign/core/Heading';
import { Text } from '@astryxdesign/core/Text';
import { Button } from '@astryxdesign/core/Button';
import { Token } from '@astryxdesign/core/Token';
import { MetadataList, MetadataListItem } from '@astryxdesign/core/MetadataList';
import { Banner } from '@astryxdesign/core/Banner';
import { useNav } from '../App';
import { controlState, controlTitle, D, F, LIVE, MVP, SEV_LABEL, sevOf, targetName } from '../data';
import { CountUp, IconArrow, RiskDot, SevPill, stagger, useCountUp } from '../ui';

/** Two arcs on one ring, like the logo: blue = ready, red = still blocking the audit. */
function ReadinessLens({ pct }: { pct: number }) {
  const v = useCountUp(pct, 1200, 150);
  const R = 84, C = 2 * Math.PI * R, gap = 10;
  const blue = Math.max(0, (v / 100) * C - gap), red = Math.max(0, ((100 - v) / 100) * C - gap);
  return (
    <div className="lens" role="img" aria-label={`${Math.round(pct)}% ready for the ANCS audit`}>
      <svg viewBox="0 0 200 200" aria-hidden="true">
        <circle cx="100" cy="100" r={R} className="lens-track" />
        <circle cx="100" cy="100" r={R} className="lens-blue" strokeDasharray={`${blue} ${C}`}
          transform={`rotate(-90 100 100) translate(0 0)`} strokeDashoffset={-gap / 2} />
        <circle cx="100" cy="100" r={R} className="lens-red" strokeDasharray={`${red} ${C}`}
          transform={`rotate(${-90 + (v / 100) * 360} 100 100)`} strokeDashoffset={-gap / 2} />
        <line x1="160" y1="160" x2="186" y2="186" className="lens-handle" />
      </svg>
      <div className="lens-center">
        <span className="lens-num"><span className="tnum">{Math.round(v)}</span><small>%</small></span>
        <span className="lens-cap">ready</span>
      </div>
    </div>
  );
}

function Stat({ value, label, tone, i }: { value: number; label: string; tone?: string; i: number }) {
  return (
    <div className={`stat ${tone || ''} rise`} style={stagger(i)}>
      <span className="stat-num"><CountUp value={value} delay={200 + i * 80} /></span>
      <span className="stat-label">{label}</span>
    </div>
  );
}

export function Overview() {
  const { go, open } = useNav();
  const sb = D.scoreboard || {}, pct = Math.round(sb.readiness_pct || 0);
  const okCount = MVP.filter(id => !['crit', 'high'].includes(controlState(id))).length;
  const counts: Record<string, number> = { crit: 0, high: 0, med: 0, low: 0 };
  LIVE.forEach(f => { const s = sevOf(f); if (s in counts) counts[s]++; });
  const cov = Object.values(sb.coverage || {});
  const nCode = cov.filter(k => k !== 'requires_onsite').length, nAll = (D.control_ids || []).length;
  const reviewed = F.filter(f => f.reviewed_by_council).length;
  const corrections = F.reduce((n, f) => n + (f.verifier_notes || []).filter((x: string) => !/templated/i.test(x)).length, 0);
  const dismissed = F.filter(f => f.verdict === 'DISMISSED').length;
  const effort = LIVE.filter(f => f.remediation?.priority === 'P1').reduce((s, f) => s + (Number(f.remediation.effort_hj) || 0), 0);
  const m = D.manifest || {};
  const models = m.models && Object.keys(m.models).length ? [...new Set(Object.values(m.models))].join(', ') : '—';
  const total = LIVE.length || 1;

  return (
    <>
      {(D.warnings || []).length > 0 && (
        <div className="rise" style={stagger(0)}>
          <Banner status="warning" title={`${D.warnings.length} warning(s) during the analysis`}>
            <ul className="plain">{D.warnings.map((w: string, i: number) => <li key={i}>{w}</li>)}</ul>
          </Banner>
        </div>
      )}

      <section className="hero rise" style={stagger(0)}>
        <ReadinessLens pct={pct} />
        <div className="hero-copy">
          <Heading level={1} type="display-3">
            <span className="accent-ink">{targetName}</span> is {pct}% ready for its ANCS audit
          </Heading>
          <Text color="secondary" display="block">
            {okCount} of the {MVP.length} technical controls assessed from code have no confirmed Critical or High finding.
            The rest need fixing before the auditor comes.
          </Text>
          <div className="stats">
            <Stat i={1} value={counts.crit} label="Critical" tone="crit" />
            <Stat i={2} value={counts.high} label="High" tone="high" />
            <Stat i={3} value={LIVE.length} label="Open findings" />
            <Stat i={4} value={Math.round(effort * 10) / 10} label="Person-days to fix priority 1" />
          </div>
          <div className="hero-actions">
            <Button variant="primary" label="See what to fix first" onClick={() => go('plan')} endContent={<IconArrow /> as any} />
            <Button variant="secondary" label="Show the attack paths" onClick={() => go('map')} />
          </div>
        </div>
      </section>

      <section className="block rise" style={stagger(2)}>
        <header className="block-head">
          <Heading level={2}>The 14 controls assessed from code</Heading>
          <Text type="supporting" color="secondary">Click a control to read it and see its findings.</Text>
        </header>
        <div className="strip">
          {MVP.map((id, i) => {
            const s = controlState(id);
            return (
              <button key={id} className={`ctl ctl-${s} pop`} style={stagger(i)} data-control={id}
                title={`${id} ${controlTitle(id)} · ${SEV_LABEL[s] || 'No finding'}`}
                onClick={() => open({ kind: 'control', id })}>
                <span className="ctl-id">{id}</span>
                <span className="ctl-state">{s === 'ok' || s === 'policy' ? 'Clear' : SEV_LABEL[s]}</span>
              </button>
            );
          })}
        </div>
      </section>

      <div className="grid-2">
        <section className="block rise" style={stagger(3)}>
          <header className="block-head row">
            <Heading level={2}>Fix these first</Heading>
            <Button variant="ghost" size="sm" label="All findings" onClick={() => go('findings')} />
          </header>
          <ol className="rows">
            {LIVE.slice(0, 6).map((f, i) => (
              <li key={f.finding_id} className="rowi slide" style={stagger(i)}>
                <button className="row-btn" data-finding={f.finding_id} onClick={() => open({ kind: 'finding', id: f.finding_id })}>
                  <RiskDot f={f} />
                  <span className="row-main">
                    <span className="row-title">{f.title}</span>
                    <span className="row-sub">{f.ancs_control} {f.ancs_control_title} · <code>{f.node_id}</code></span>
                  </span>
                  <span className="row-end">
                    <SevPill f={f} />
                    {f.reviewed_by_council && <Token size="sm" color="blue" label="AI-reviewed" />}
                  </span>
                </button>
              </li>
            ))}
            {!LIVE.length && <li className="empty">No open finding.</li>}
          </ol>
        </section>

        <div className="col">
          <section className="block rise" style={stagger(4)}>
            <header className="block-head row">
              <Heading level={2}>Findings by criticality</Heading>
              <Text type="supporting" color="secondary">{LIVE.length} open</Text>
            </header>
            <div className="dist" aria-hidden="true">
              {(['crit', 'high', 'med', 'low'] as const).map((s, i) => counts[s] ? (
                <i key={s} className={`fill-${s} grow`} style={{ width: `${(counts[s] / total) * 100}%`, ...stagger(i) }} />
              ) : null)}
            </div>
            <div className="legend">
              {(['crit', 'high', 'med', 'low'] as const).map(s => (
                <span key={s}><i className={`fill-${s}`} />{SEV_LABEL[s]} <b>{counts[s]}</b></span>
              ))}
            </div>
          </section>

          <section className="block rise" style={stagger(5)}>
            <header className="block-head row">
              <Heading level={2}>What this analysis covers</Heading>
              <Button variant="ghost" size="sm" label="ANCS coverage" onClick={() => go('coverage')} />
            </header>
            <div className="facts">
              <div><b><CountUp value={nCode} /></b><span>controls assessed from code</span></div>
              <div><b><CountUp value={nAll - nCode} /></b><span>controls to check on site</span></div>
              <div><b><CountUp value={nAll} /></b><span>controls in the Référentiel 3.1</span></div>
            </div>
          </section>

          <section className="block rise" style={stagger(6)}>
            <header className="block-head row">
              <Heading level={2}>How far to trust the verdicts</Heading>
              <Button variant="ghost" size="sm" label="Method" onClick={() => go('method')} />
            </header>
            <div className="facts">
              <div><b><CountUp value={reviewed} /></b><span>reviewed by the AI council</span></div>
              <div><b><CountUp value={corrections} /></b><span>verifier corrections</span></div>
              <div><b><CountUp value={dismissed} /></b><span>false positives dismissed</span></div>
            </div>
          </section>
        </div>
      </div>

      <section className="block rise" style={stagger(7)}>
        <header className="block-head"><Heading level={2}>Run</Heading></header>
        <MetadataList columns="multi">
          <MetadataListItem label="Target"><code>{m.target_root}</code></MetadataListItem>
          <MetadataListItem label="Run"><code>{m.run_id}</code></MetadataListItem>
          <MetadataListItem label="AI profile">{m.profile} · {m.mode}</MetadataListItem>
          <MetadataListItem label="Models">{models}</MetadataListItem>
          <MetadataListItem label="Commit"><code>{(m.git_remote || '—') + (m.git_commit ? ' @ ' + m.git_commit.slice(0, 12) : '')}</code></MetadataListItem>
          <MetadataListItem label="Ownership attested">{m.attested_by_user ? 'yes' : 'no'}</MetadataListItem>
        </MetadataList>
      </section>
    </>
  );
}
