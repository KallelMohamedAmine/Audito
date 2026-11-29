// The Audito dashboard shell: black side navigation (the logo's black), light content, one detail drawer.
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Theme } from '@astryxdesign/core/theme';
import { AppShell } from '@astryxdesign/core/AppShell';
import { SideNav, SideNavItem, SideNavSection } from '@astryxdesign/core/SideNav';
import { DropdownMenu, DropdownMenuDivider, DropdownMenuGroup, DropdownMenuItem } from '@astryxdesign/core/DropdownMenu';
import { Text } from '@astryxdesign/core/Text';
import { StatusDot } from '@astryxdesign/core/StatusDot';
import { themes, defaultThemeSlug } from './astryx-themes';
import { ACTIONS, D, LIVE, MVP, sevOf, targetName, templateHtml } from './data';
import { IconCoverage, IconDoc, IconFindings, IconMap, IconMethod, IconOverview, IconPlan } from './ui';
import { Overview } from './views/Overview';
import { MapView } from './views/MapView';
import { Findings } from './views/Findings';
import { Coverage } from './views/Coverage';
import { Plan } from './views/Plan';
import { Method } from './views/Method';
import { Detail } from './views/Detail';

const theme = (themes as any)[defaultThemeSlug];

export type Sheet = { kind: 'finding' | 'control'; id: string; tab?: string } | null;
type Nav = { go: (v: string) => void; open: (s: Sheet) => void };
const NavCtx = createContext<Nav>({ go: () => {}, open: () => {} });
export const useNav = () => useContext(NavCtx);

const VIEWS = [
  { id: 'overview', label: 'Overview', icon: IconOverview },
  { id: 'map', label: 'System map', icon: IconMap },
  { id: 'findings', label: 'Findings', icon: IconFindings },
  { id: 'coverage', label: 'ANCS coverage', icon: IconCoverage },
  { id: 'plan', label: 'Action plan', icon: IconPlan },
  { id: 'method', label: 'Method', icon: IconMethod },
] as const;
const VIEW_IDS = VIEWS.map(v => v.id) as string[];
const fromHash = () => {
  const h = location.hash.slice(1);
  return VIEW_IDS.includes(h) ? h : 'overview';
};

function Brand() {
  const mark = templateHtml('logo-mark');
  const word = templateHtml('logo-wordmark');
  return (
    <div className="brand">
      <a className="brand-mark" href="#overview" aria-label="Audito: overview" dangerouslySetInnerHTML={{ __html: mark }} />
      {word
        ? <span className="brand-word" dangerouslySetInnerHTML={{ __html: word }} />
        : <span className="brand-word-text">AUDITO</span>}
    </div>
  );
}

function ReportMenu() {
  const r = D.reports || {};
  return (
    <DropdownMenu
      button={{ label: 'PDF report', variant: 'primary', icon: <IconDoc />, width: '100%' }}
      placement="above" alignment="start" menuWidth={300}>
      <DropdownMenuGroup title="Full audit report, ANCS format (Modèle 2.1)">
        <DropdownMenuItem label="French" description="Reference version, for the ANCS audit · PDF"
          href={r.fr?.pdf} target="_blank" endContent={<span className="kbd-lang">FR</span>} />
        <DropdownMenuItem label="English" description="Same report, translated · PDF"
          href={r.en?.pdf} target="_blank" endContent={<span className="kbd-lang">EN</span>} />
      </DropdownMenuGroup>
      <DropdownMenuDivider />
      <DropdownMenuItem label="HTML version" description="French · opens in the browser" href={r.fr?.html} target="_blank" />
      <DropdownMenuItem label="Markdown" description="French · for your tracker" href={r.fr?.md} target="_blank" />
    </DropdownMenu>
  );
}

function Navigation({ view, go }: { view: string; go: (v: string) => void }) {
  const crit = LIVE.filter(f => sevOf(f) === 'crit').length;
  const counts: Record<string, React.ReactNode> = {
    findings: (
      <span className="nav-count">
        {crit > 0 && <StatusDot variant="error" label={`${crit} critical`} isPulsing />}
        {LIVE.length}
      </span>
    ),
    coverage: <span className="nav-count">{MVP.length}/{(D.control_ids || []).length}</span>,
    plan: <span className="nav-count">{ACTIONS.length}</span>,
  };
  return (
    <Theme theme={theme} mode="dark">
      <div className="rail">
        <SideNav
          header={<><Brand /><div className="repo" title="Audited repository">{targetName}</div></>}
          footer={
            <div className="rail-foot">
              <ReportMenu />
              <Text type="supporting" display="block" color="secondary">
                Audito does not replace the regulatory audit by an authorised expert (Decree-Law 2023-17, Art. 7).
              </Text>
            </div>
          }>
          <SideNavSection title="Audit" isHeaderHidden>
            {VIEWS.map(v => (
              <SideNavItem key={v.id} label={v.label} icon={<v.icon />} href={`#${v.id}`}
                isSelected={view === v.id} endContent={counts[v.id]}
                onClick={(e: any) => { e.preventDefault(); go(v.id); }} />
            ))}
          </SideNavSection>
        </SideNav>
      </div>
    </Theme>
  );
}

export default function App() {
  const [view, setView] = useState(fromHash);
  const [sheet, setSheet] = useState<Sheet>(null);
  const main = useRef<HTMLDivElement>(null);

  const go = useCallback((v: string) => {
    const next = VIEW_IDS.includes(v) ? v : 'overview';
    setView(next);
    if (location.hash !== `#${next}`) history.replaceState(null, '', `#${next}`);
    main.current?.closest('main')?.scrollTo({ top: 0 });
  }, []);
  const open = useCallback((s: Sheet) => setSheet(s), []);

  useEffect(() => {
    const on = () => setView(fromHash());
    addEventListener('hashchange', on);
    (window as any).__audito = { data: D, go, open: (id: string) => open({ kind: 'finding', id }) };
    return () => removeEventListener('hashchange', on);
  }, [go, open]);

  const View = { overview: Overview, map: MapView, findings: Findings, coverage: Coverage, plan: Plan, method: Method }[view] || Overview;
  return (
    <Theme theme={theme} mode="light">
      <NavCtx.Provider value={{ go, open }}>
        <AppShell variant="surface" contentPadding={0} sideNav={<Navigation view={view} go={go} />}>
          <div className="page" ref={main} key={view} data-view={view}>
            <View />
          </div>
        </AppShell>
        <Detail sheet={sheet} onClose={() => setSheet(null)} onSwitch={setSheet} />
      </NavCtx.Provider>
    </Theme>
  );
}
