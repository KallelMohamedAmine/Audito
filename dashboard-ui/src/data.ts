// Run data (written by preaudit/render/dashboard.py into <script id="data">) and the helpers every view shares.
export const D: any = JSON.parse(document.getElementById('data')?.textContent || '{}');
export const F: any[] = D.findings || [];
export const BY_ID: Record<string, any> = Object.fromEntries(F.map(f => [f.finding_id, f]));

export type Sev = 'crit' | 'high' | 'med' | 'low' | 'ok' | 'muted';
export type ControlState = Sev | 'onsite' | 'policy';

const CRIT: Record<string, Sev> = { 'Critique': 'crit', 'Élevée': 'high', 'Moyenne': 'med', 'Faible': 'low' };
export const SEV_LABEL: Record<string, string> = {
  crit: 'Critical', high: 'High', med: 'Medium', low: 'Low', ok: 'Dismissed', muted: 'Unverified',
  onsite: 'On-site audit required', policy: 'Assessed via the policy',
};
export const SEV_RANK: Record<string, number> = { crit: 4, high: 3, med: 2, low: 1, ok: 0, muted: -1 };
export const VERDICT: Record<string, string> = { CONFIRMED: 'Confirmed', DOWNGRADED: 'Downgraded', DISMISSED: 'Dismissed' };

export const sevOf = (f: any): Sev =>
  f.verdict === 'DISMISSED' ? 'ok' : !f.verified ? 'muted' : CRIT[f.criticality] || 'low';
export const isLive = (f: any) => f.verified && f.verdict !== 'DISMISSED';
export const LIVE = F.filter(isLive).sort((a, b) => b.risk_score - a.risk_score);
export const worst = (list: any[]): Sev =>
  list.reduce<Sev>((w, f) => (SEV_RANK[sevOf(f)] > SEV_RANK[w] ? sevOf(f) : w), 'ok');

const num = (id: string) => id.split('.').map(Number);
export const byNum = (a: string, b: string) => {
  const x = num(a), y = num(b);
  return x[0] - y[0] || x[1] - y[1];
};

export const summaryOf = (f: any) => f.judge_summary_en || f.judge_summary_fr || '';
export const controlTitle = (id: string) =>
  (D.control_titles && D.control_titles[id]) || (D.controls?.[id]?.title) || '';
export const refPage = (id: string) => D.control_pages?.[id] ?? null;
export const refUrl = (id: string) => {
  const p = refPage(id);
  return D.ancs.referentiel + (p ? `#page=${p}` : '');
};
export const findingsOnControl = (id: string) => F.filter(f => f.ancs_control === id);
export const controlState = (id: string): ControlState => {
  const kind = (D.scoreboard?.coverage || {})[id] || 'requires_onsite';
  const live = findingsOnControl(id).filter(isLive);
  if (kind === 'requires_onsite') return 'onsite';
  if (live.length) return worst(live);
  return kind === 'assessed_policy' ? 'policy' : 'ok';
};
export const targetName: string =
  (D.manifest?.target_root || '').split(/[\\/]/).filter(Boolean).pop() || D.manifest?.target_root || '';

export const MVP: string[] = (D.mvp_controls || []).slice().sort(byNum);
export const ACTIONS = LIVE.filter(f => f.remediation && f.remediation.summary);

export const reducedMotion = () =>
  typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Inner HTML of a <template id="..."> the renderer wrote (the logo files live outside the bundle). */
export const templateHtml = (id: string) =>
  (document.getElementById(id) as HTMLTemplateElement | null)?.innerHTML.trim() || '';
