// Findings: filter by criticality, search, sort; every row opens the detail drawer.
import { useMemo, useState } from 'react';
import { Heading } from '@astryxdesign/core/Heading';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow } from '@astryxdesign/core/Table';
import { Token } from '@astryxdesign/core/Token';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { useNav } from '../App';
import { byNum, F, isLive, refUrl, SEV_RANK, sevOf, summaryOf, VERDICT } from '../data';
import { SevPill, stagger } from '../ui';

const SEV_COLOR: Record<string, string> = { crit: 'var(--sev-crit)', high: 'var(--sev-high)', med: 'var(--sev-med)', low: 'var(--sev-low)', ok: 'var(--sev-ok)', muted: 'var(--sev-muted)' };
const COLS: [string, string][] = [['risk_score', 'Risk'], ['criticality', 'Criticality'], ['ancs_control', 'Control'], ['title', 'Finding'], ['node_id', 'Component'], ['verdict', 'Verdict']];

export function Findings() {
  const { open } = useNav();
  const [filter, setFilter] = useState('all');
  const [q, setQ] = useState('');
  const [sort, setSort] = useState<[string, number]>(['risk_score', -1]);
  const count = (k: string) => F.filter(f => (k === 'dismissed' ? f.verdict === 'DISMISSED' : k === 'all' ? true : sevOf(f) === k && f.verdict !== 'DISMISSED')).length;

  const rows = useMemo(() => {
    const qq = q.trim().toLowerCase();
    return F.filter(f => {
      const s = sevOf(f);
      if (filter === 'dismissed' ? f.verdict !== 'DISMISSED' : filter !== 'all' && (s !== filter || f.verdict === 'DISMISSED')) return false;
      if (!qq) return true;
      return [f.title, f.node_id, f.ancs_control, f.ancs_control_title, f.detector_id, summaryOf(f)].join(' ').toLowerCase().includes(qq);
    }).sort((a, b) => {
      const [k, dir] = sort;
      let x = a[k], y = b[k];
      if (k === 'criticality') { x = SEV_RANK[sevOf(a)]; y = SEV_RANK[sevOf(b)]; }
      if (k === 'ancs_control') return byNum(x, y) * dir;
      return (x > y ? 1 : x < y ? -1 : 0) * dir;
    });
  }, [filter, q, sort]);

  const sortBy = (k: string) => setSort(([sk, d]) => [k, sk === k ? -d : (k === 'risk_score' || k === 'criticality' ? -1 : 1)]);

  return (
    <>
      <header className="page-head rise" style={stagger(0)}>
        <Heading level={1}>Findings</Heading>
        <Text color="secondary">Every finding cites the exact line in the repository and the ANCS control it fails. Click a row for the details.</Text>
      </header>
      <section className="block flush rise" style={stagger(1)}>
        <div className="toolbar">
          <SegmentedControl label="Filter by criticality" value={filter} onChange={setFilter} size="sm">
            <SegmentedControlItem value="all" label={`All ${count('all')}`} />
            <SegmentedControlItem value="crit" label={`Critical ${count('crit')}`} />
            <SegmentedControlItem value="high" label={`High ${count('high')}`} />
            <SegmentedControlItem value="med" label={`Medium ${count('med')}`} />
            <SegmentedControlItem value="low" label={`Low ${count('low')}`} />
            <SegmentedControlItem value="dismissed" label={`Dismissed ${count('dismissed')}`} />
          </SegmentedControl>
          <TextInput label="Search findings" isLabelHidden type="search" startIcon="search" hasClear size="sm"
            placeholder="Search a finding, component or control" value={q} onChange={v => setQ(v)} width={320} />
        </div>
        <Table hasHover density="balanced">
          <TableHeader>
            <TableRow>
              {COLS.map(([k, l]) => (
                <TableHeaderCell key={k}>
                  <button className={`th-sort ${sort[0] === k ? 'on' : ''}`} onClick={() => sortBy(k)}
                    aria-label={`Sort by ${l}`} data-sort={k}>
                    {l}<span aria-hidden="true">{sort[0] === k ? (sort[1] < 0 ? '↓' : '↑') : ''}</span>
                  </button>
                </TableHeaderCell>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((f, i) => (
              <TableRow key={f.finding_id}>
                <TableCell>
                  <div className={`riskcell ${isLive(f) ? '' : 'dim'}`}>
                    <b className="tnum">{Math.round(f.risk_score)}</b>
                    <i><span className="grow" style={{ width: `${f.risk_score}%`, background: SEV_COLOR[sevOf(f)], ...stagger(i) }} /></i>
                  </div>
                </TableCell>
                <TableCell><SevPill f={f} /></TableCell>
                <TableCell>
                  <a className="ctl-link" href={refUrl(f.ancs_control)} target="_blank" rel="noopener noreferrer" title={f.ancs_control_title}>{f.ancs_control}</a>
                </TableCell>
                <TableCell>
                  <button className={`cell-open ${isLive(f) ? '' : 'dim'}`} data-finding={f.finding_id}
                    onClick={() => open({ kind: 'finding', id: f.finding_id })}>{f.title}</button>
                  <span className="cell-tags">
                    {f.reviewed_by_council && <Token size="sm" color="blue" label="AI-reviewed" />}
                    {!f.verified && <Token size="sm" color="gray" label="Unverified" />}
                  </span>
                </TableCell>
                <TableCell><code>{f.node_id}</code></TableCell>
                <TableCell><Text color={isLive(f) ? 'primary' : 'secondary'}>{VERDICT[f.verdict] || f.verdict}</Text></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {!rows.length && <EmptyState title="No finding matches this filter" isCompact />}
      </section>
    </>
  );
}
