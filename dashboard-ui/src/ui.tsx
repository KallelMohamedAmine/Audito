// Small shared pieces: icons, severity pill, risk dot, count-up numbers.
import { useEffect, useState, type SVGProps } from 'react';
import { reducedMotion, SEV_LABEL, sevOf, type ControlState } from './data';

const svg = (d: React.ReactNode) => (p: SVGProps<SVGSVGElement>) => (
  <svg viewBox="0 0 20 20" width="1em" height="1em" fill="none" stroke="currentColor" strokeWidth={1.6}
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...p}>{d}</svg>
);
export const IconOverview = svg(<path d="M3 4.5h6v5H3zM11 4.5h6v3h-6zM11 9.5h6v6h-6zM3 11.5h6v4H3z" />);
export const IconMap = svg(<g><circle cx="4.5" cy="10" r="2" /><circle cx="15.5" cy="4.5" r="2" /><circle cx="15.5" cy="15.5" r="2" /><path d="M6.4 9.1l7.2-3.7M6.4 10.9l7.2 3.7" /></g>);
export const IconFindings = svg(<g><path d="M10 2.8l7.5 13.4H2.5z" /><path d="M10 8v3.6M10 14.1v.1" /></g>);
export const IconCoverage = svg(<g><path d="M10 2.5l6 2.3v4.6c0 3.9-2.6 6.6-6 8.1-3.4-1.5-6-4.2-6-8.1V4.8z" /><path d="M7.2 10l2 2 3.8-3.9" /></g>);
export const IconPlan = svg(<g><path d="M8.5 5h8M8.5 10h8M8.5 15h8" /><path d="M3 5l1.2 1.2L6.3 4M3 10l1.2 1.2 2.1-2.2" /><circle cx="4.6" cy="15" r="1.1" /></g>);
export const IconMethod = svg(<g><circle cx="10" cy="10" r="7.3" /><path d="M10 9v4.6M10 6.3v.1" /></g>);
export const IconDoc = svg(<g><path d="M5 2.8h6.5L15 6.3V17.2H5z" /><path d="M11.3 2.8v3.7H15M7.6 10.5h4.8M7.6 13.4h4.8" /></g>);
export const IconArrow = svg(<path d="M4 10h11M11 6l4 4-4 4" />);

export function SevPill({ f, sev, label }: { f?: any; sev?: ControlState; label?: string }) {
  const s = sev || sevOf(f);
  return <span className={`sev sev-${s}`}>{label || SEV_LABEL[s]}</span>;
}

export function RiskDot({ f }: { f: any }) {
  return (
    <span className={`risk risk-${sevOf(f)}`} title={`Risk ${Math.round(f.risk_score)} / 100`}>
      {Math.round(f.risk_score)}
    </span>
  );
}

/** A number that counts up from 0 when it first shows (static with reduced motion). */
export function useCountUp(target: number, ms = 900, delay = 0) {
  const [v, setV] = useState(() => (reducedMotion() ? target : 0));
  useEffect(() => {
    if (reducedMotion()) { setV(target); return; }
    let raf = 0;
    const t0 = performance.now() + delay;
    const tick = (t: number) => {
      const p = Math.max(0, Math.min(1, (t - t0) / ms));
      setV(target * (1 - Math.pow(1 - p, 4)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms, delay]);
  return v;
}

export function CountUp({ value, decimals = 0, delay = 0 }: { value: number; decimals?: number; delay?: number }) {
  const v = useCountUp(value, 900, delay);
  return <span className="tnum">{v.toFixed(decimals)}</span>;
}

/** Stagger index for entrance animations (CSS reads --i). */
export const stagger = (i: number) => ({ '--i': Math.min(i, 14) } as React.CSSProperties);

/** Text with `backtick` spans shown as inline code (fix summaries are written that way). */
export function Rich({ text }: { text: string }) {
  const parts = String(text || '').split(/`([^`]+)`/);
  return <>{parts.map((p, i) => (i % 2 ? <code key={i}>{p}</code> : p))}</>;
}
