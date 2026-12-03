'use client';
/** Dependency-free SVG charts for the admin (no charting library in either bundle). Every chart has a visible legend,
 *  hover/focus tooltips (native <title> + focusable marks), an optional drill-down link per mark and an accessible data
 *  table (<details>) with the same numbers. Colours come from the --chart-* tokens. */
import Link from 'next/link';
import { useId, useState, type ReactNode } from 'react';

export const COLORS = ['var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)', 'var(--chart-4)', 'var(--chart-5)', 'var(--chart-6)', 'var(--chart-7)', 'var(--chart-8)'];
export type Fmt = (v: number) => string;
export const inr: Fmt = (v) => `₹${Math.round(v).toLocaleString('en-IN')}`;
export const num: Fmt = (v) => v.toLocaleString('en-IN');
const short = (t: string) => { const d = new Date(t); return isNaN(+d) ? t : d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }); };

function Frame({ title, question, children, table, legend, empty }: { title: string; question?: string; children: ReactNode; table: ReactNode; legend?: ReactNode; empty?: boolean }) {
  const id = useId();
  return (
    <figure className="chart" aria-labelledby={id}>
      <figcaption id={id}><b>{title}</b>{question && <span className="q">{question}</span>}</figcaption>
      {empty ? <p className="chart-empty">No data for this period.</p> : <>{children}{legend}</>}
      {!empty && <details className="chart-table"><summary>Data table</summary>{table}</details>}
    </figure>
  );
}
const Legend = ({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) => (
  <ul className="legend">{items.map((i) => <li key={i.label}><span className="sw" style={{ background: i.dashed ? 'transparent' : i.color, borderColor: i.color, borderStyle: i.dashed ? 'dashed' : 'solid' }} />{i.label}</li>)}</ul>
);
function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return <div className="scroll"><table className="grid"><thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table></div>;
}

// ------------------------------------------------------------------ line (multi-series, optional dashed comparison)
export function LineChart({ title, question, points, series, fmt = num, href }: { title: string; question?: string; points: string[];
  series: { label: string; values: number[]; dashed?: boolean }[]; fmt?: Fmt; href?: (i: number) => string }) {
  const W = 640, H = 220, P = { l: 56, r: 12, t: 12, b: 28 };
  const max = Math.max(1, ...series.flatMap((s) => s.values));
  const x = (i: number) => P.l + (points.length < 2 ? 0 : (i / (points.length - 1)) * (W - P.l - P.r));
  const y = (v: number) => H - P.b - (v / max) * (H - P.t - P.b);
  const [hover, setHover] = useState<number | null>(null);
  const ticks = [0, 0.5, 1].map((f) => f * max);
  return (
    <Frame title={title} question={question} empty={!points.length} legend={<Legend items={series.map((s, i) => ({ label: s.label, color: COLORS[i], dashed: s.dashed }))} />}
      table={<Table head={['Period', ...series.map((s) => s.label)]} rows={points.map((p, i) => [p, ...series.map((s) => (s.values[i] === undefined ? '—' : fmt(s.values[i])))])} />}>
      <svg viewBox={`0 0 ${W} ${H}`} className="chart-svg" role="img" aria-label={`${title}: ${series.map((s) => `${s.label} total ${fmt(s.values.reduce((a, b) => a + b, 0))}`).join('; ')}`}>
        {ticks.map((t) => <g key={t}><line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} className="gridline" /><text x={P.l - 6} y={y(t) + 4} textAnchor="end" className="axis">{fmt(t)}</text></g>)}
        {points.map((p, i) => (i % Math.ceil(points.length / 8) === 0 || i === points.length - 1) && <text key={p} x={x(i)} y={H - 8} textAnchor="middle" className="axis">{short(p)}</text>)}
        {series.map((s, si) => <polyline key={s.label} points={s.values.map((v, i) => `${x(i)},${y(v)}`).join(' ')} fill="none" stroke={COLORS[si]} strokeWidth={si === 0 ? 2.5 : 2} strokeDasharray={s.dashed ? '5 4' : undefined} />)}
        {points.map((p, i) => {
          const tip = `${p}: ${series.map((s) => `${s.label} ${s.values[i] === undefined ? '—' : fmt(s.values[i])}`).join(', ')}`;
          const mark = <g onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)}>
            <rect x={x(i) - (W - P.l - P.r) / Math.max(1, points.length) / 2} y={P.t} width={(W - P.l - P.r) / Math.max(1, points.length)} height={H - P.t - P.b} fill="transparent" />
            <circle cx={x(i)} cy={y(series[0].values[i] ?? 0)} r={hover === i ? 5 : 3} fill={COLORS[0]} /><title>{tip}</title></g>;
          return href ? <Link key={p} href={href(i)} aria-label={tip}>{mark}</Link> : <g key={p} tabIndex={0} aria-label={tip}>{mark}</g>;
        })}
        {hover !== null && <text x={Math.min(W - 160, Math.max(P.l, x(hover) - 70))} y={P.t + 12} className="tip">{short(points[hover])}: {fmt(series[0].values[hover] ?? 0)}</text>}
      </svg>
    </Frame>
  );
}

// ------------------------------------------------------------------ vertical bars (optionally stacked)
export function BarChart({ title, question, points, series, fmt = num, href, stacked }: { title: string; question?: string; points: string[];
  series: { label: string; values: number[] }[]; fmt?: Fmt; href?: (i: number) => string; stacked?: boolean }) {
  const W = 640, H = 220, P = { l: 56, r: 8, t: 12, b: 28 };
  const totals = points.map((_, i) => (stacked ? series.reduce((a, s) => a + (s.values[i] || 0), 0) : Math.max(...series.map((s) => s.values[i] || 0))));
  const max = Math.max(1, ...totals);
  const slot = (W - P.l - P.r) / Math.max(1, points.length), bw = Math.max(3, slot * 0.66 / (stacked ? 1 : series.length));
  const y = (v: number) => (v / max) * (H - P.t - P.b);
  return (
    <Frame title={title} question={question} empty={!points.length} legend={series.length > 1 ? <Legend items={series.map((s, i) => ({ label: s.label, color: COLORS[i] }))} /> : undefined}
      table={<Table head={['Period', ...series.map((s) => s.label)]} rows={points.map((p, i) => [p, ...series.map((s) => fmt(s.values[i] || 0))])} />}>
      <svg viewBox={`0 0 ${W} ${H}`} className="chart-svg" role="img" aria-label={`${title}, ${points.length} periods, peak ${fmt(max)}`}>
        {[0, 0.5, 1].map((f) => <g key={f}><line x1={P.l} x2={W - P.r} y1={H - P.b - y(f * max)} y2={H - P.b - y(f * max)} className="gridline" /><text x={P.l - 6} y={H - P.b - y(f * max) + 4} textAnchor="end" className="axis">{fmt(f * max)}</text></g>)}
        {points.map((p, i) => {
          let acc = 0;
          const bars = series.map((s, si) => {
            const v = s.values[i] || 0, h = y(v);
            const bx = P.l + i * slot + (slot - (stacked ? bw : bw * series.length)) / 2 + (stacked ? 0 : si * bw);
            const by = H - P.b - (stacked ? acc + h : h);
            if (stacked) acc += h;
            return <rect key={s.label} x={bx} y={by} width={bw} height={Math.max(0, h)} fill={COLORS[si]} rx={2}><title>{`${p} · ${s.label}: ${fmt(v)}`}</title></rect>;
          });
          const label = `${p}: ${series.map((s) => `${s.label} ${fmt(s.values[i] || 0)}`).join(', ')}`;
          return href ? <Link key={p} href={href(i)} aria-label={label} className="mark">{bars}</Link> : <g key={p} tabIndex={0} aria-label={label} className="mark">{bars}</g>;
        })}
        {points.map((p, i) => (i % Math.ceil(points.length / 8) === 0) && <text key={p} x={P.l + i * slot + slot / 2} y={H - 8} textAnchor="middle" className="axis">{short(p)}</text>)}
      </svg>
    </Frame>
  );
}

// ------------------------------------------------------------------ horizontal ranked bars
export function HBars({ title, question, rows, fmt = num, href, extra }: { title: string; question?: string; rows: { key: string; value: number; note?: string; tone?: string }[];
  fmt?: Fmt; href?: (key: string) => string; extra?: string }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <Frame title={title} question={question} empty={!rows.length} table={<Table head={['Item', 'Value', ...(extra ? [extra] : [])]} rows={rows.map((r) => [r.key, fmt(r.value), ...(extra ? [r.note ?? ''] : [])])} />}>
      <ol className="hbars">{rows.map((r) => {
        const inner = <><span className="k">{r.key}</span><span className="track"><span className="fill" style={{ width: `${(r.value / max) * 100}%`, background: r.tone }} /></span><span className="v">{fmt(r.value)}{r.note && <small> {r.note}</small>}</span></>;
        return <li key={r.key}>{href ? <Link className="hb" href={href(r.key)}>{inner}</Link> : <span className="hb">{inner}</span>}</li>;
      })}</ol>
    </Frame>
  );
}

// ------------------------------------------------------------------ donut
export function Donut({ title, question, rows, fmt = num, href, center }: { title: string; question?: string; rows: { key: string; value: number; label?: string }[];
  fmt?: Fmt; href?: (key: string) => string; center?: string }) {
  const total = rows.reduce((a, r) => a + r.value, 0);
  const R = 70, C = 2 * Math.PI * R;
  const lens = rows.map((r) => (total ? (r.value / total) * C : 0));
  const offs = lens.map((_, i) => lens.slice(0, i).reduce((a, b) => a + b, 0));
  return (
    <Frame title={title} question={question} empty={!total} table={<Table head={['Category', 'Count', 'Share']} rows={rows.map((r) => [r.label ?? r.key, fmt(r.value), `${((r.value / total) * 100).toFixed(1)}%`])} />}>
      <div className="donut-wrap">
        <svg viewBox="0 0 180 180" className="donut" role="img" aria-label={`${title}: ${rows.map((r) => `${r.label ?? r.key} ${fmt(r.value)}`).join(', ')}`}>
          <g transform="rotate(-90 90 90)">{rows.map((r, i) => {
            const len = lens[i]; return <circle key={r.key} cx="90" cy="90" r={R} fill="none" stroke={COLORS[i % COLORS.length]} strokeWidth="26"
              strokeDasharray={`${Math.max(0, len - 1.5)} ${C}`} strokeDashoffset={-offs[i]}><title>{`${r.label ?? r.key}: ${fmt(r.value)} (${((r.value / total) * 100).toFixed(1)}%)`}</title></circle>;
          })}</g>
          <text x="90" y="86" textAnchor="middle" className="donut-total">{center ?? fmt(total)}</text><text x="90" y="104" textAnchor="middle" className="axis">total</text>
        </svg>
        <ul className="legend vertical">{rows.map((r, i) => {
          const body = <><span className="sw" style={{ background: COLORS[i % COLORS.length], borderColor: COLORS[i % COLORS.length] }} />{r.label ?? r.key} <b>{fmt(r.value)}</b></>;
          return <li key={r.key}>{href ? <Link href={href(r.key)}>{body}</Link> : body}</li>;
        })}</ul>
      </div>
    </Frame>
  );
}

export function Kpi({ label, value, delta, note, href, unavailable }: { label: string; value: string; delta?: number | null; note?: string; href?: string; unavailable?: string }) {
  const body = <>
    <div className="kpi-label">{label}</div>
    <div className="kpi-value">{unavailable ? '—' : value}</div>
    {unavailable ? <small className="kpi-na">{unavailable}</small>
      : <small>{delta === undefined ? note : delta === null ? 'no previous data' : <span className={delta >= 0 ? 'up' : 'down'}>{delta >= 0 ? '▲' : '▼'} {Math.abs(delta)}% vs previous</span>}{delta !== undefined && note ? ` · ${note}` : ''}</small>}
  </>;
  return href ? <Link className="kpi" href={href}>{body}</Link> : <div className="kpi">{body}</div>;
}
