// Method: how a verdict is produced (six steps, the AI one highlighted), limits, and where the time went.
import { Heading } from '@astryxdesign/core/Heading';
import { Text } from '@astryxdesign/core/Text';
import { Banner } from '@astryxdesign/core/Banner';
import { Token } from '@astryxdesign/core/Token';
import { D } from '../data';
import { stagger } from '../ui';

const STEPS: [string, string, boolean?][] = [
  ['Reading the repository', 'Configuration files, dependencies and code are read, never executed or modified.'],
  ['Secret masking', 'Secret values are masked before any analysis; only their location is kept.'],
  ['System map', 'Services, networks and ports linked as a graph; attack paths computed from the Internet.'],
  ['Detectors', '22 deterministic rules propose findings, each with its evidence line.'],
  ['AI council', 'An Auditor argues, a Defender looks for a compensating control, a Judge decides, grounded in the text of the ANCS Référentiel.', true],
  ['Verifier', 'Code checks every citation and bounds every factor; the score is recomputed: Risk = S × W × (1 − M) × C.'],
];

export function Method() {
  const m = D.manifest || {};
  const all = Object.entries(m.timings_s || {}).map(([k, v]) => [k, Number(v)] as [string, number]).sort((a, b) => b[1] - a[1]);
  const big = all.filter(([, v]) => v >= 0.1), small = all.filter(([, v]) => v < 0.1);
  const timings = small.length ? [...big, [`other stages (${small.length})`, small.reduce((s, [, v]) => s + v, 0)] as [string, number]] : big;
  const max = Math.max(0.001, ...timings.map(([, v]) => Number(v)));
  return (
    <>
      <header className="page-head rise" style={stagger(0)}>
        <Heading level={1}>Method and reliability</Heading>
        <Text color="secondary">How each verdict is produced, and what the tool cannot see.</Text>
      </header>
      <ol className="pipeline">
        {STEPS.map(([h, d, ai], i) => (
          <li key={h} className={`step rise ${ai ? 'ai' : ''}`} style={stagger(i + 1)}>
            <span className="step-n">{i + 1}</span>
            <span className="step-body">
              <b>{h}</b>{ai && <Token size="sm" color="blue" label="Local AI" />}
              <span>{d}</span>
            </span>
          </li>
        ))}
      </ol>
      <div className="grid-2">
        <div className="rise" style={stagger(7)}>
          <Banner status="warning" title="Limits" collapsible={false}
            description="Business-logic flaws (for example reading another user's order) are not visible in configuration. Organisational, people and physical controls need an on-site audit. A high score does not mean compliance." />
        </div>
        <section className="block rise" style={stagger(8)}>
          <header className="block-head row">
            <Heading level={2}>Where the time went</Heading>
            <Text type="supporting" color="secondary">{m.llm_calls ?? 0} model calls · {m.cache_hits ?? 0} from cache</Text>
          </header>
          <ul className="timings">
            {timings.map(([k, v], i) => (
              <li key={k}>
                <span className="t-name">{k}</span>
                <span className="t-bar"><i className="grow" style={{ width: `${(Number(v) / max) * 100}%`, ...stagger(i) }} /></span>
                <span className="t-val tnum">{v < 0.1 ? '< 0.1' : v.toFixed(1)} s</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}
