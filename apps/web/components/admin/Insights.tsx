'use client';
/** Executive dashboard: date presets + comparison, KPI cards, attention list, drill-down charts, system health,
 *  customisable widgets (per browser), CSV export and print. Data: GET /analytics/overview and /analytics/attention. */
import Link from 'next/link';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { get, type Session } from '@/lib/admin/api';
import { BarChart, COLORS, Donut, HBars, inr, Kpi, LineChart, num } from './charts';

type Dict = Record<string, unknown>;
type Overview = { range: { start: string; end: string; grain: string; previous: { start: string; end: string } }; demo: { note: string | null }; cached: boolean;
  sales?: Dict & { current: Dict; previous: Dict; growth_pct: Record<string, number | null>; series: Dict[]; previous_series: Dict[]; by_product: Dict[]; by_flavour: Dict[];
    by_format: Dict[]; format_stacked: Dict[]; by_segment: Dict[]; refunds_cancellations: Dict[] };
  operations?: Dict & { status: Record<string, number>; payment_status: Record<string, number> }; geography?: { by_state: Dict[]; source: string };
  customers?: Dict & { acquisition: Dict[]; by_kind: Record<string, number> };
  inventory?: Dict & { items: Dict[]; low: Dict[]; by_warehouse: Dict[]; fast_movers: Dict[]; slow_movers: Dict[]; ageing_units: Record<string, number>; movement: Dict[] };
  finance?: Dict & { unavailable: Record<string, string>; trend: Dict[] } };
type Attention = { items: { key: string; label: string; count: number; href: string; tone: string }[]; health: Dict; activity: Dict[] };

const PRESETS = [['7d', 'Last 7 days', 7], ['30d', 'Last 30 days', 30], ['90d', 'Last 90 days', 90], ['365d', 'Last 12 months', 365], ['ytd', 'Year to date', 0]] as const;
const WIDGETS = ['Sales', 'Operations', 'Products', 'Customers', 'Inventory', 'Finance', 'Regions', 'Activity'] as const;
const STATUS_LABEL: Record<string, string> = { pending_payment: 'Awaiting payment', paid: 'New (paid)', processing: 'Processing', packed: 'Packed', shipped: 'Dispatched', delivered: 'Delivered', cancelled: 'Cancelled', returned: 'Returned' };
const n = (v: unknown) => Number(v ?? 0);
const ymd = (d: Date) => d.toISOString().slice(0, 10);
const load = <T,>(k: string, d: T): T => { try { return JSON.parse(localStorage.getItem(k) ?? '') as T; } catch { return d; } };

export function Executive({ session }: { session: Session }) {
  const can = (c: string) => session.capabilities.includes(c);
  const [preset, setPreset] = useState<string>('90d'); const [from, setFrom] = useState(''); const [to, setTo] = useState('');
  const [grain, setGrain] = useState(''); const [demo, setDemo] = useState('');
  const [hidden, setHidden] = useState<string[]>([]); const [custom, setCustom] = useState(false);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- restore per-browser widget choice
  useEffect(() => { setHidden(load('honeish.dash.hidden', [])); }, []);
  const toggle = (w: string) => { const h = hidden.includes(w) ? hidden.filter((x) => x !== w) : [...hidden, w]; setHidden(h); localStorage.setItem('honeish.dash.hidden', JSON.stringify(h)); };
  const query = useMemo(() => {
    const p = new URLSearchParams();
    if (preset === 'custom' && from && to) { p.set('start', from); p.set('end', to); }
    else if (preset === 'ytd') { const t = new Date(); p.set('start', `${t.getFullYear()}-01-01`); p.set('end', ymd(t)); }
    else p.set('days', String(PRESETS.find((x) => x[0] === preset)?.[2] ?? 90));
    if (grain) p.set('grain', grain); if (demo) p.set('demo', demo);
    return p.toString();
  }, [preset, from, to, grain, demo]);
  const [d, setD] = useState<Overview | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(true);
  const [att, setAtt] = useState<Attention | null>(null);
  const refresh = useCallback(() => {
    setBusy(true); setErr('');
    get<Overview>(`/analytics/overview?${query}`).then(setD).catch((e: Error) => setErr(e.message)).finally(() => setBusy(false));
    get<Attention>('/analytics/attention').then(setAtt).catch(() => setAtt(null));
  }, [query]);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- data fetching
  useEffect(() => { refresh(); }, [refresh]);
  const show = (w: string) => !hidden.includes(w);
  const s = d?.sales, o = d?.operations, c = d?.customers, inv = d?.inventory, f = d?.finance;
  const exportCsv = () => {
    if (!d) return;
    const rows: string[][] = [['section', 'metric', 'value']];
    const flat = (sec: string, obj: Dict | undefined) => obj && Object.entries(obj).forEach(([k, v]) => { if (typeof v !== 'object' || v === null) rows.push([sec, k, String(v ?? '')]); });
    flat('sales', s?.current); flat('operations', o); flat('customers', c); flat('inventory', inv); flat('finance', f);
    s?.series.forEach((p) => rows.push(['sales_series', String(p.t), `${p.net}`]));
    const blob = new Blob([rows.map((r) => r.map((x) => `"${x.replace(/"/g, '""')}"`).join(',')).join('\n')], { type: 'text/csv' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `honeish-dashboard-${d.range.start}-${d.range.end}.csv`; a.click(); URL.revokeObjectURL(a.href);
  };
  const orders = (q: Record<string, string>) => `/admin/orders?${new URLSearchParams(q)}`;

  return (<section className="exec">
    <div className="topbar"><h1>Business overview</h1>
      <div className="row no-print"><button className="btn ghost" onClick={exportCsv} disabled={!d}>Export CSV</button><button className="btn ghost" onClick={() => print()}>Print</button>
        <button className="btn ghost" aria-expanded={custom} onClick={() => setCustom(!custom)}>Customise</button></div></div>
    <div className="toolbar no-print" role="group" aria-label="Date range">
      {PRESETS.map(([k, l]) => <button key={k} className={`chip-btn ${preset === k ? 'on' : ''}`} aria-pressed={preset === k} onClick={() => setPreset(k)}>{l}</button>)}
      <button className={`chip-btn ${preset === 'custom' ? 'on' : ''}`} aria-pressed={preset === 'custom'} onClick={() => setPreset('custom')}>Custom</button>
      {preset === 'custom' && <><label>From <input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></label><label>To <input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} /></label></>}
      <label>Group by <select value={grain} onChange={(e) => setGrain(e.target.value)}><option value="">Auto</option><option value="day">Day</option><option value="week">Week</option><option value="month">Month</option><option value="year">Year</option></select></label>
      <label>Data <select value={demo} onChange={(e) => setDemo(e.target.value)}><option value="">Demo + real</option><option value="true">Demo only</option><option value="false">Real only</option></select></label>
    </div>
    {custom && <fieldset className="panel no-print"><legend>Show widgets (saved in this browser)</legend><div className="row">{WIDGETS.map((w) => <label key={w} className="row"><input type="checkbox" checked={show(w)} onChange={() => toggle(w)} /> {w}</label>)}</div></fieldset>}
    {d && <p className="range-note">{d.range.start} → {d.range.end} · compared with {d.range.previous.start} → {d.range.previous.end} · grouped by {d.range.grain}{d.cached ? ' · cached' : ''}
      {d.demo.note && <span className="pill warn">DEMO data: {d.demo.note}</span>}</p>}
    {err && <p className="notice bad" role="alert">{err} <button className="btn ghost" onClick={refresh}>Retry</button></p>}
    {busy && !d && <div className="skeleton" aria-busy="true" aria-label="Loading dashboard" />}

    {att && <div className="attention panel" aria-labelledby="att-h"><h2 id="att-h">Needs attention</h2>
      <ul>{att.items.map((i) => <li key={i.key}><Link href={i.href} className={`att ${i.count ? i.tone : 'ok'}`}><b>{i.count}</b><span>{i.label}</span></Link></li>)}</ul>
      <p className="health">System: database {String(att.health.database)} · ERPNext last sync {att.health.erp_last_sync ? new Date(String(att.health.erp_last_sync)).toLocaleString('en-IN', { timeStyle: 'short', dateStyle: 'medium' }) : 'never'}
        {att.health.erp_sync_stale ? <span className="pill bad">stale</span> : <span className="pill ok">current</span>}
        {att.health.outbox_oldest_pending_min != null && ` · oldest pending sync ${String(att.health.outbox_oldest_pending_min)} min`}</p></div>}

    {s && show('Sales') && <>
      <div className="kpis">
        <Kpi label="Net sales" value={inr(n(s.current.net_sales))} delta={s.growth_pct.net_sales} note="after refunds" href={orders({})} />
        <Kpi label="Gross sales" value={inr(n(s.current.gross_sales))} delta={s.growth_pct.gross_sales} note="incl. tax & shipping" />
        <Kpi label="Paid orders" value={num(n(s.current.orders))} delta={s.growth_pct.orders} href={orders({ status: 'paid,processing,packed,shipped,delivered' })} />
        <Kpi label="Average order value" value={inr(n(s.current.aov))} delta={s.growth_pct.aov} />
        <Kpi label="Refunds" value={inr(n(s.current.refunds))} note={`${inr(n(s.current.discounts))} discounts`} href={orders({ status: 'cancelled,returned' })} />
        {c && <Kpi label="New customer accounts" value={num(n(c.new_accounts))} note={`${num(n(c.total_accounts))} total`} href="/admin/customers" />}
        {c && <Kpi label="Repeat purchase rate" value={c.repeat_purchase_rate == null ? '—' : `${c.repeat_purchase_rate}%`} note="buyers with 2+ orders, all time" />}
        {inv && <Kpi label="Stock value (ERPNext)" value={inv.valuation == null ? '—' : inr(n(inv.valuation))} unavailable={inv.valuation == null ? 'not provided by ERPNext' : undefined} href="/admin/inventory" />}
      </div>
      <div className="charts">
        <LineChart title="Net sales over time" question="Is revenue growing?" points={s.series.map((p) => String(p.t))} fmt={inr}
          series={[{ label: 'Net sales', values: s.series.map((p) => n(p.net)) }, { label: 'Gross sales', values: s.series.map((p) => n(p.gross)) },
            ...(s.previous_series.length ? [{ label: 'Previous period (net)', values: s.previous_series.map((p) => n(p.net)), dashed: true }] : [])]} />
        <BarChart title="Paid orders over time" question="How many orders per period?" points={s.series.map((p) => String(p.t))} series={[{ label: 'Orders', values: s.series.map((p) => n(p.orders)) }]} />
      </div></>}

    {o && show('Operations') && <div className="charts">
      <Donut title="Order status" question="Where are this period's orders now?" href={(k) => orders({ status: k })}
        rows={Object.entries(o.status).map(([k, v]) => ({ key: k, value: v, label: STATUS_LABEL[k] ?? k }))} />
      <Donut title="Payment status" question="How do payments end up?" rows={Object.entries(o.payment_status).map(([k, v]) => ({ key: k, value: v, label: k.replace(/_/g, ' ') }))} />
      <div className="mini-kpis"><Kpi label="Payment failures" value={num(n(o.payment_failures))} note="failed attempts in range" href={orders({ status: 'pending_payment' })} />
        <Kpi label="Returns to decide" value={num(n(o.refund_pending))} href={orders({ status: 'delivered' })} />
        <Kpi label="Manual credit notes" value={num(n(o.manual_credit_notes))} note="partial refunds for ERPNext" href="/admin/sync" /></div>
      {s && <BarChart title="Refunds and cancellations" question="Are refunds or cancellations rising?" points={s.refunds_cancellations.map((p) => String(p.t))}
        series={[{ label: 'Refunds (count)', values: s.refunds_cancellations.map((p) => n(p.refund_count)) }, { label: 'Cancellations', values: s.refunds_cancellations.map((p) => n(p.cancellations)) }]}
        href={() => orders({ status: 'cancelled,returned' })} />}
    </div>}

    {s && show('Products') && <div className="charts">
      <HBars title="Top products" question="Which products earn the most?" fmt={inr} rows={s.by_product.map((r) => ({ key: String(r.key), value: n(r.revenue), note: `${r.units} units` }))} extra="Units" />
      <HBars title="Sales by flavour" question="Which flavours sell?" fmt={inr} rows={s.by_flavour.map((r) => ({ key: String(r.key), value: n(r.revenue), note: `${r.units} units` }))} extra="Units" />
      <BarChart title="Sales by packaging format" question="Which formats drive revenue over time?" stacked fmt={inr} points={s.format_stacked.map((p) => String(p.t))}
        series={s.by_format.map((fm) => ({ label: String(fm.key), values: s.format_stacked.map((p) => n(p[String(fm.key)])) }))} />
      <HBars title="Retail vs wholesale" question="Which segment buys more?" fmt={inr} href={(k) => orders({ kind: k })} rows={s.by_segment.map((r, i) => ({ key: String(r.key), value: n(r.net), note: `${r.orders} orders`, tone: COLORS[i] }))} extra="Orders" />
    </div>}

    {c && show('Customers') && <div className="charts">
      <BarChart title="Customer acquisition" question="How many new accounts per period?" points={c.acquisition.map((p) => String(p.t))} series={[{ label: 'New accounts', values: c.acquisition.map((p) => n(p.new)) }]} />
      <Donut title="New vs returning buyers" question="Are buyers coming back?" rows={[{ key: 'new', value: n(c.new_buyers), label: 'First purchase in range' }, { key: 'ret', value: n(c.returning_buyers), label: 'Bought before too' }]} />
      <div className="mini-kpis"><Kpi label="Buyers in range" value={num(n(c.buyers_in_range))} note="incl. guests" />
        <Kpi label="Average lifetime value" value={c.avg_lifetime_value == null ? '—' : inr(n(c.avg_lifetime_value))} unavailable={c.avg_lifetime_value == null ? 'needs 20+ buyers' : undefined} />
        <Kpi label="Retail / trade accounts" value={`${c.by_kind.retail ?? 0} / ${c.by_kind.wholesale ?? 0}`} href="/admin/customers" /></div>
    </div>}

    {inv && show('Inventory') && <div className="charts">
      <HBars title="Available stock by product" question="What can we sell right now?" href={() => '/admin/inventory'}
        rows={inv.items.slice(0, 12).map((r) => ({ key: String(r.sku), value: n(r.available), note: r.days_of_cover == null ? '' : `${r.days_of_cover} days cover`, tone: r.state === 'ok' ? undefined : 'var(--danger)' }))} extra="Cover" />
      <HBars title="Stock by warehouse" question="Where is the stock?" rows={inv.by_warehouse.map((w) => ({ key: String(w.key), value: n(w.qty), note: w.value == null ? '' : inr(n(w.value)) }))} extra="Stock value" />
      <BarChart title="Units dispatched (stock movement)" question="How fast is stock leaving?" points={inv.movement.map((p) => String(p.t))} series={[{ label: 'Units shipped', values: inv.movement.map((p) => n(p.units_out)) }]} />
      <Donut title="Stock ageing (units by batch age)" question="Is old stock building up?" rows={Object.entries(inv.ageing_units).map(([k, v]) => ({ key: k, value: v, label: `${k} days` }))} />
      <HBars title="Fast movers" question="What sells fastest?" rows={inv.fast_movers.map((r) => ({ key: String(r.sku), value: n(r.sold), note: `${r.available} left` }))} extra="Left" />
      <HBars title="Slow movers" question="What barely moves?" rows={inv.slow_movers.map((r) => ({ key: String(r.sku), value: n(r.sold), note: `${r.on_hand} on hand` }))} extra="On hand" />
    </div>}

    {f && show('Finance') && <div className="panel"><h2>Finance (ERPNext)</h2>
      <p className="muted small">{String(f.source)} Revenue is not profit, and invoiced sales are not cash received.</p>
      <div className="kpis">
        <Kpi label="Sales invoiced" value={inr(n(f.sales_invoiced))} /><Kpi label="Credit notes" value={inr(Math.abs(n(f.credit_notes)))} />
        <Kpi label="Receivables outstanding" value={inr(n(f.receivables_outstanding))} /><Kpi label="Purchases ordered" value={inr(n(f.purchases_ordered))} />
        <Kpi label="Taxes & charges on invoices" value={inr(n(f.taxes_and_charges_on_invoices))} note="incl. shipping rows" />
        {Object.entries(f.unavailable).map(([k, why]) => <Kpi key={k} label={k.replace('_', ' ')} value="—" unavailable={why} />)}
      </div>
      <BarChart title="Purchases vs sales (by month)" question="Are we buying ahead of sales?" fmt={inr} points={f.trend.map((p) => String(p.t))}
        series={[{ label: 'Sales invoiced', values: f.trend.map((p) => n(p.sales)) }, { label: 'Purchases ordered', values: f.trend.map((p) => n(p.purchases)) }]} />
    </div>}
    {!can('bi.finance') && show('Finance') && <p className="muted small">Finance figures need the <code>bi.finance</code> capability.</p>}

    {d?.geography && show('Regions') && <div className="charts"><HBars title="Sales by state" question="Where do our customers order from?" fmt={inr}
      rows={d.geography.by_state.map((r) => ({ key: String(r.key), value: n(r.net), note: `${r.orders} orders` }))} extra="Orders" /></div>}

    {att && att.activity.length > 0 && show('Activity') && <div className="panel"><h2>Recent staff activity</h2>
      <ol className="timeline">{att.activity.map((a, i) => <li key={i}><time>{a.at ? new Date(String(a.at)).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : ''}</time> <b>{String(a.actor)}</b> {String(a.action)} <small>{String(a.entity)}</small></li>)}</ol>
      <Link href="/admin/security">Full audit log</Link></div>}
  </section>);
}

/** Global search box (orders, customers, enquiries, tickets, products) shown above every admin page. */
export function GlobalSearch() {
  const [q, setQ] = useState(''); const [res, setRes] = useState<{ type: string; label: string; sub: string; href: string }[]>([]); const [open, setOpen] = useState(false);
  useEffect(() => {
    if (q.trim().length < 2) return;
    const t = setTimeout(() => get<{ items: typeof res }>(`/search?q=${encodeURIComponent(q.trim())}`).then((r) => { setRes(r.items); setOpen(true); }).catch(() => setRes([])), 250);
    return () => clearTimeout(t);
  }, [q]);
  return (<div className="gsearch no-print" onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}>
    <label className="visually-hidden" htmlFor="gs">Search orders, customers, enquiries, tickets and products</label>
    <input id="gs" type="search" placeholder="Search orders, customers, enquiries…" value={q} onChange={(e) => setQ(e.target.value)} onFocus={() => res.length && setOpen(true)}
      role="combobox" aria-expanded={open && res.length > 0} aria-controls="gs-list" autoComplete="off" />
    {open && q.trim().length >= 2 && <ul id="gs-list" role="listbox" className="gs-list">{res.length ? res.map((r, i) => <li key={i} role="option" aria-selected={false}>
      <Link href={r.href} onClick={() => setOpen(false)}><span className="pill">{r.type}</span> <b>{r.label}</b> <small>{r.sub}</small></Link></li>) : <li className="muted">No matches.</li>}</ul>}
  </div>);
}
