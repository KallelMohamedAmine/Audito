// ANCS coverage: the 93 controls by domain, each linked to its page in the official Référentiel.
import { Heading } from '@astryxdesign/core/Heading';
import { Text } from '@astryxdesign/core/Text';
import { Link } from '@astryxdesign/core/Link';
import { useNav } from '../App';
import { byNum, controlState, controlTitle, D, SEV_LABEL } from '../data';
import { stagger } from '../ui';

export function Coverage() {
  const { open } = useNav();
  const groups: Record<string, string[]> = {};
  (D.control_ids || []).slice().sort(byNum).forEach((id: string) => {
    const p = id.split('.')[0];
    (groups[p] = groups[p] || []).push(id);
  });
  const domName = (p: string) => (D.domains || []).find((d: string) => d.startsWith(p + '.')) || p;
  const assessed = (p: string) => groups[p].filter(id => controlState(id) !== 'onsite').length;
  const order = Object.keys(groups).sort((a, b) => assessed(b) - assessed(a) || Number(a) - Number(b));
  let tile = 0;

  return (
    <>
      <header className="page-head rise" style={stagger(0)}>
        <Heading level={1}>ANCS Référentiel coverage</Heading>
        <Text color="secondary">The 93 controls of the Référentiel d'audit v3.1. Technical controls are assessed from code; the others need an auditor on site.</Text>
      </header>

      <section className="block rise sources" style={stagger(1)}>
        <Heading level={2}>Official ANCS sources</Heading>
        <div className="source-links">
          <Link href={D.ancs.referentiel} isExternalLink weight="semibold">Référentiel d'audit v3.1</Link>
          <Link href={D.ancs.modele} isExternalLink weight="semibold">Modèle de rapport v2.1</Link>
          <Link href={D.ancs.decree} isExternalLink weight="semibold">Decree-Law 2023-17</Link>
          <Link href={D.ancs.site} isExternalLink weight="semibold">ancs.tn</Link>
        </div>
      </section>

      <section className="block rise" style={stagger(2)}>
        <div className="legend">
          <span><i className="fill-crit" />Critical</span><span><i className="fill-high" />High</span><span><i className="fill-med" />Medium</span>
          <span><i className="fill-clear" />Assessed, no finding</span><span><i className="fill-onsite" />On-site audit required</span>
        </div>
        {order.map(p => (
          <div className="domain" key={p}>
            <div className="domain-head">
              <Heading level={3}>{domName(p)}</Heading>
              <Text type="supporting" color="secondary">
                {groups[p].length} controls{assessed(p) ? ` · ${assessed(p)} assessed from code` : ''}
              </Text>
            </div>
            <div className="tiles">
              {groups[p].map(id => {
                const s = controlState(id);
                return (
                  <button key={id} className={`tile tile-${s} pop`} style={stagger(tile++ % 30)} data-control={id}
                    title={`${id} ${controlTitle(id)} · ${SEV_LABEL[s] || 'Assessed, no finding'}`}
                    onClick={() => open({ kind: 'control', id })}>{id}</button>
                );
              })}
            </div>
          </div>
        ))}
      </section>
    </>
  );
}
