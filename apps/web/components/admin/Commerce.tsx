'use client';
/** Admin commerce: orders & fulfilment, customers, inventory, sales, coupons, dev mailbox, commerce settings. */
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { AdminError, call, get, patch, postA, put, type Session } from '@/lib/admin/api';
import { fmt, ResourceView } from './Resource';

type Dict = Record<string, unknown>;
const inr = (v: unknown) => (v === null || v === undefined ? '—' : `₹${Number(v).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
const when = (v: unknown) => (v ? new Date(String(v)).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '—');
const TONE: Record<string, string> = { paid: 'ok', delivered: 'ok', shipped: 'ok', packed: 'warn', processing: 'warn', pending_payment: 'warn', cancelled: 'bad', returned: 'bad',
  refunded: 'bad', partially_refunded: 'warn', failed: 'bad', synced: 'ok', pending: 'warn', unpaid: 'warn', low: 'warn', out: 'bad', ok: 'ok', unmapped: '', suppressed: '', recorded: 'ok' };
const Pill = ({ v }: { v: unknown }) => <span className={`pill ${TONE[String(v)] ?? ''}`}>{String(v ?? '—').replace(/_/g, ' ')}</span>;
const Demo = ({ on }: { on: unknown }) => (on ? <span className="pill" title="Synthetic demo record">DEMO</span> : null);

function useData<T>(path: string | null): [T | null, () => void, string] {
  const [d, setD] = useState<T | null>(null); const [e, setE] = useState('');
  const load = useCallback(() => { if (path) get<T>(path).then((x) => { setD(x); setE(''); }).catch((x: Error) => setE(x.message)); }, [path]);
   
  useEffect(() => { load(); }, [load]);
  return [d, load, e];
}
const Err = ({ e }: { e: string }) => (e ? <p className="notice bad" role="alert">{e}</p> : null);
function Drawer({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return <><div className="drawer-backdrop" onClick={onClose} />
    <div className="drawer" role="dialog" aria-modal="true" aria-label={title} onKeyDown={(e) => e.key === 'Escape' && onClose()}>
      <div className="topbar"><h2>{title}</h2><button className="btn ghost" onClick={onClose} autoFocus>Close</button></div>{children}</div></>;
}
function Pager({ page, size, total, set }: { page: number; size: number; total: number; set: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / size));
  return <div className="row" style={{ marginTop: '0.8rem' }}><button className="btn ghost" disabled={page <= 1} onClick={() => set(page - 1)}>Previous</button>
    <span>Page {page} of {pages} · {total} total</span><button className="btn ghost" disabled={page >= pages} onClick={() => set(page + 1)}>Next</button></div>;
}
const qs = (o: Record<string, string | number | undefined>) => new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)])).toString();

// ------------------------------------------------------------------ orders
const STATUSES = ['', 'pending_payment', 'paid', 'processing', 'packed', 'shipped', 'delivered', 'cancelled', 'returned'];

export function Orders({ session }: { session: Session }) {
  // filters can arrive from dashboard drill-downs and global search (?status=a,b&q=&kind=&demo=)
  const [f, setF] = useState(() => {
    const u = typeof window === 'undefined' ? new URLSearchParams() : new URLSearchParams(window.location.search);
    return { status: u.get('status') ?? '', q: u.get('q') ?? '', demo: u.get('demo') ?? '', kind: u.get('kind') ?? '', page: 1 };
  });
  const query = qs({ ...f, size: 25 });
  const [d, reload, e] = useData<{ items: Dict[]; total: number; counts: Record<string, number> }>(`/orders?${query}`);
  const [open, setOpen] = useState<string | null>(null);
  const [sel, setSel] = useState<string[]>([]); const [bulkMsg, setBulkMsg] = useState('');
  const [saved, setSaved] = useState<{ name: string; f: typeof f }[]>([]);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- per-browser saved filters
  useEffect(() => { try { setSaved(JSON.parse(localStorage.getItem('honeish.orders.filters') ?? '[]')); } catch { setSaved([]); } }, []);
  const persist = (x: typeof saved) => { setSaved(x); localStorage.setItem('honeish.orders.filters', JSON.stringify(x)); };
  const bulk = async (action: string) => {
    let ok = 0; const failed: string[] = [];
    for (const num of sel) { try { await postA(`/orders/${num}/action`, { action }); ok++; } catch { failed.push(num); } }
    setBulkMsg(`${ok} order(s) updated.${failed.length ? ` Not possible for: ${failed.join(', ')}` : ''}`); setSel([]); reload();
  };
  const canManage = session.capabilities.includes('orders.manage');
  return (<section>
    <div className="topbar"><h1>Orders</h1><a className="btn ghost" href={`/api/v1/admin/orders.csv?${qs({ status: f.status, q: f.q, demo: f.demo, kind: f.kind })}`}>Export CSV</a></div>
    <div className="row" role="group" aria-label="Filter by status" style={{ marginBottom: '0.8rem', flexWrap: 'wrap' }}>
      {STATUSES.map((s) => <button key={s || 'all'} className={`btn ${f.status === s ? '' : 'ghost'}`} aria-pressed={f.status === s} onClick={() => setF({ ...f, status: s, page: 1 })}>
        {s ? s.replace(/_/g, ' ') : 'All'}{s && d?.counts[s] ? ` (${d.counts[s]})` : ''}</button>)}
    </div>
    <form className="row" style={{ marginBottom: '1rem', flexWrap: 'wrap' }} onSubmit={(ev) => { ev.preventDefault(); const fd = new FormData(ev.currentTarget); setF({ ...f, q: String(fd.get('q') ?? ''), page: 1 }); }}>
      <label className="visually-hidden" htmlFor="oq">Search orders</label><input id="oq" name="q" placeholder="Order number, email or phone" defaultValue={f.q} />
      <label className="visually-hidden" htmlFor="okind">Customer type</label>
      <select id="okind" value={f.kind} onChange={(ev) => setF({ ...f, kind: ev.target.value, page: 1 })}><option value="">All customers</option><option value="retail">Retail</option><option value="wholesale">Wholesale</option></select>
      <label className="visually-hidden" htmlFor="odemo">Demo data</label>
      <select id="odemo" value={f.demo} onChange={(ev) => setF({ ...f, demo: ev.target.value, page: 1 })}><option value="">Demo + real</option><option value="true">Demo only</option><option value="false">Real only</option></select>
      <button className="btn">Search</button>
      <button type="button" className="btn ghost" onClick={() => { const name = prompt('Name this filter'); if (name) persist([...saved.filter((x) => x.name !== name), { name, f: { ...f, page: 1 } }]); }}>Save filter</button>
      {saved.map((x) => <span key={x.name} className="row"><button type="button" className="btn ghost" onClick={() => setF(x.f)}>{x.name}</button>
        <button type="button" className="btn ghost" aria-label={`Delete saved filter ${x.name}`} onClick={() => persist(saved.filter((y) => y.name !== x.name))}>×</button></span>)}
    </form>
    <Err e={e} />
    {canManage && sel.length > 0 && <div className="row panel" role="region" aria-label="Bulk actions"><b>{sel.length} selected</b>
      <button className="btn" onClick={() => bulk('start_processing')}>Start processing</button><button className="btn" onClick={() => bulk('pack')}>Mark packed</button>
      <button className="btn ghost" onClick={() => setSel([])}>Clear</button></div>}
    {bulkMsg && <p className="notice" role="status">{bulkMsg}</p>}
    <div className="panel scroll"><table className="grid"><thead><tr>{canManage && <th><span className="visually-hidden">Select</span></th>}<th>Order</th><th>Placed</th><th>Customer</th><th>Items</th><th>Total</th><th>Status</th><th>Payment</th><th>ERPNext</th></tr></thead>
      <tbody>{d?.items.map((o) => <tr key={String(o.number)}>
        {canManage && <td><input type="checkbox" aria-label={`Select ${String(o.number)}`} checked={sel.includes(String(o.number))}
          onChange={(ev) => setSel(ev.target.checked ? [...sel, String(o.number)] : sel.filter((x) => x !== String(o.number)))} /></td>}
        <td><button className="btn ghost" onClick={() => setOpen(String(o.number))}>{String(o.number)}</button> <Demo on={o.is_demo} /></td>
        <td>{when(o.placed_at)}</td><td>{String(o.name ?? '')}<br /><small>{String(o.email)} · {String(o.customer_kind)}</small></td>
        <td>{String(o.items)}</td><td>{inr(o.grand_total)}{Number(o.refunded_total) > 0 && <><br /><small>refunded {inr(o.refunded_total)}</small></>}</td>
        <td><Pill v={o.status} /></td><td><Pill v={o.payment_status} /></td><td><Pill v={o.sync_status} /></td></tr>)}
        {d && !d.items.length && <tr><td colSpan={9}>No orders match.</td></tr>}</tbody></table>
      {d && <Pager page={f.page} size={25} total={d.total} set={(p) => setF({ ...f, page: p })} />}</div>
    {open && <Drawer title={`Order ${open}`} onClose={() => { setOpen(null); reload(); }}><OrderDetail number={open} session={session} /></Drawer>}
  </section>);
}

function OrderDetail({ number, session }: { number: string; session: Session }) {
  const [o, setO] = useState<Dict | null>(null); const [e, setE] = useState(''); const [busy, setBusy] = useState(false);
  const can = (c: string) => session.capabilities.includes(c);
  const load = useCallback(() => get<Dict>(`/orders/${number}`).then(setO).catch((x: Error) => setE(x.message)), [number]);
   
  useEffect(() => { load(); }, [load]);
  if (!o) return <><Err e={e} /><p>Loading…</p></>;
  const act = async (fn: () => Promise<Dict>) => { setBusy(true); setE(''); try { setO(await fn()); } catch (x) { setE(x instanceof AdminError ? x.message : 'Failed'); } finally { setBusy(false); } };
  const action = (a: string, extra: Dict = {}) => act(() => postA<Dict>(`/orders/${number}/action`, { action: a, version: o.version, ...extra }));
  const status = String(o.status); const paid = ['paid', 'partially_refunded'].includes(String(o.payment_status));
  const lines = o.lines as Dict[]; const erp = o.erp as Dict;
  return (<div>
    <Err e={e} />
    <p><Pill v={status} /> <Pill v={o.payment_status} /> <Demo on={o.is_demo} /> · {String(o.customer_kind)} · {when(o.placed_at)}</p>
    {can('orders.manage') && <div className="panel"><h3>Fulfilment</h3><div className="row" style={{ flexWrap: 'wrap' }}>
      {status === 'paid' && <button className="btn" disabled={busy} onClick={() => action('start_processing')}>Start processing</button>}
      {['paid', 'processing'].includes(status) && <button className="btn" disabled={busy} onClick={() => action('pack')}>Mark packed</button>}
      {['paid', 'processing', 'packed'].includes(status) && <ShipForm busy={busy} onShip={(carrier, tracking) => action('ship', { carrier, tracking_number: tracking || null })} />}
      {status === 'shipped' && <button className="btn" disabled={busy} onClick={() => action('deliver')}>Mark delivered</button>}
      {['pending_payment', 'paid', 'processing', 'packed'].includes(status) && <button className="btn danger" disabled={busy || (paid && !can('orders.refund'))}
        onClick={() => { if (confirm(paid ? 'Cancel this order and refund the full amount?' : 'Cancel this order?')) action('cancel', { note: 'Cancelled by staff' }); }}>{paid ? 'Cancel & refund' : 'Cancel order'}</button>}
      <a className="btn ghost" href={`/admin/print/packing/${number}`} target="_blank" rel="noopener">Packing slip</a>
      {Boolean(o.has_invoice) && <a className="btn ghost" href={`/api/v1/admin/orders/${number}/invoice`} target="_blank" rel="noopener">ERPNext invoice (PDF)</a>}
    </div></div>}
    {can('orders.refund') && paid && <RefundForm max={Number(o.grand_total) - Number(o.refunded_total)} busy={busy}
      onRefund={(amount, reason) => act(() => call<Dict>('POST', `/orders/${number}/refund`, { amount, reason }, false, { 'Idempotency-Key': `rf-${crypto.randomUUID()}` }))} />}
    <div className="panel scroll"><h3>Items</h3><table className="grid"><thead><tr><th>Product</th><th>SKU</th><th>Qty</th><th>Unit</th><th>Total</th></tr></thead>
      <tbody>{lines.map((l) => <tr key={String(l.id)}><td>{String(l.name)}{Number(l.returned_qty) > 0 && <small> · {String(l.returned_qty)} returned</small>}</td><td><code>{String(l.sku)}</code></td>
        <td>{String(l.quantity)}</td><td>{inr(l.unit_price)}</td><td>{inr(l.line_total)}</td></tr>)}</tbody></table>
      <dl className="totals"><dt>Subtotal</dt><dd>{inr(o.subtotal)}</dd>{Number(o.discount_total) > 0 && <><dt>Discount {o.coupon_code ? `(${String(o.coupon_code)})` : ''}</dt><dd>−{inr(o.discount_total)}</dd></>}
        <dt>Shipping ({String(o.shipping_method)})</dt><dd>{inr(o.shipping_total)}</dd><dt>{String(o.tax_label)}</dt><dd>{inr(o.tax_total)}</dd><dt><b>Total</b></dt><dd><b>{inr(o.grand_total)}</b></dd>
        {Number(o.refunded_total) > 0 && <><dt>Refunded</dt><dd>−{inr(o.refunded_total)}</dd></>}</dl></div>
    <div className="panel"><h3>Customer & delivery</h3><p>{String(o.email)} · {String(o.phone ?? '')}</p><Address a={o.shipping_address as Dict} />{Boolean(o.notes) && <p><b>Note:</b> {String(o.notes)}</p>}</div>
    {(o.returns as Dict[]).length > 0 && <div className="panel"><h3>Returns</h3>{(o.returns as Dict[]).map((r) => <ReturnRow key={String(r.id)} r={r} lines={lines} can={can} onDone={setO} />)}</div>}
    <div className="panel"><h3>Payments, refunds & shipments</h3><ul className="plain">
      {(o.payments as Dict[]).map((p, i) => <li key={`p${i}`}>{when(p.at)} · {String(p.provider)} {inr(p.amount)} <Pill v={p.status} />{p.reason ? ` · ${String(p.reason)}` : ''}</li>)}
      {(o.refunds as Dict[]).map((r, i) => <li key={`r${i}`}>{when(r.at)} · refund {inr(r.amount)} · {String(r.reason)} · {String(r.actor)}</li>)}
      {(o.shipments as Dict[]).map((s, i) => <li key={`s${i}`}>{String(s.carrier)} {String(s.tracking_number ?? '')} <Pill v={s.status} /> {s.delivered_at ? `delivered ${when(s.delivered_at)}` : ''}</li>)}</ul></div>
    <div className="panel"><h3>ERPNext documents</h3><p><Pill v={o.sync_status} /></p><ul className="plain">{Object.entries(erp).map(([k, v]) => <li key={k}>{k.replace('erp_', '').replace(/_/g, ' ')}: {v ? <code>{String(v)}</code> : '—'}</li>)}</ul></div>
    <div className="panel"><h3>Timeline</h3><ol className="timeline">{(o.events as Dict[]).map((ev, i) => <li key={i}><time>{when(ev.at)}</time> <b>{String(ev.kind).replace(/_/g, ' ')}</b> {String(ev.message)} <small>· {String(ev.actor)}{ev.customer_visible ? '' : ' · internal'}</small></li>)}</ol></div>
  </div>);
}
const Address = ({ a }: { a: Dict | null }) => (a ? <address>{[a.name, a.line1, a.line2, `${a.city ?? ''} ${a.postal_code ?? ''}`, a.state, a.country].filter(Boolean).map(String).join(', ')}</address> : null);

function ShipForm({ busy, onShip }: { busy: boolean; onShip: (carrier: string, tracking: string) => void }) {
  const [open, setOpen] = useState(false);
  if (!open) return <button className="btn" disabled={busy} onClick={() => setOpen(true)}>Ship…</button>;
  return <form className="row" onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); onShip(String(fd.get('carrier')), String(fd.get('tracking') ?? '')); setOpen(false); }}>
    <label className="visually-hidden" htmlFor="sc">Carrier</label><input id="sc" name="carrier" placeholder="Carrier" required maxLength={80} />
    <label className="visually-hidden" htmlFor="st">Tracking number</label><input id="st" name="tracking" placeholder="Tracking number" pattern="[A-Za-z0-9\-]{4,80}" />
    <button className="btn" disabled={busy}>Confirm shipment</button></form>;
}
function RefundForm({ max, busy, onRefund }: { max: number; busy: boolean; onRefund: (amount: string, reason: string) => void }) {
  return <form className="panel" onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); const a = String(fd.get('amount'));
    if (confirm(`Refund ₹${a}? This cannot be undone.`)) onRefund(a, String(fd.get('reason'))); }}>
    <h3>Refund</h3><div className="row" style={{ flexWrap: 'wrap' }}>
      <div className="field"><label htmlFor="ra">Amount (max {inr(max)})</label><input id="ra" name="amount" type="number" step="0.01" min="0.01" max={max} required /></div>
      <div className="field" style={{ flex: 1 }}><label htmlFor="rr">Reason</label><input id="rr" name="reason" minLength={3} maxLength={300} required /></div>
      <button className="btn danger" disabled={busy}>Issue refund</button></div>
    <small>Privileged action. A full refund creates a credit note in ERPNext; partial refunds are flagged for a manual credit note.</small></form>;
}
function ReturnRow({ r, lines, can, onDone }: { r: Dict; lines: Dict[]; can: (c: string) => boolean; onDone: (o: Dict) => void }) {
  const [e, setE] = useState('');
  const decide = async (decision: string) => { try { onDone(await postA<Dict>(`/returns/${r.id}`, { decision })); } catch (x) { setE((x as Error).message); } };
  const names = Object.fromEntries(lines.map((l) => [String(l.id), String(l.name)]));
  return <div style={{ marginBottom: '0.8rem' }}><p><Pill v={r.status} /> {when(r.at)} · {String(r.resolution)} · {(r.items as Dict[]).map((i) => `${i.quantity}× ${names[String(i.order_item_id)] ?? 'item'}`).join(', ')}</p>
    <p>{String(r.reason)}</p><Err e={e} />
    {can('orders.manage') && r.status === 'requested' && <div className="row"><button className="btn" onClick={() => decide('approve')}>Approve</button><button className="btn ghost" onClick={() => decide('reject')}>Reject</button></div>}
    {can('orders.refund') && r.status === 'approved' && <button className="btn" onClick={() => decide('received')}>Goods received — refund</button>}</div>;
}

// ------------------------------------------------------------------ customers
export function Customers() {
  const [f, setF] = useState({ q: '', kind: '', demo: '', page: 1 });
  const [d, , e] = useData<{ items: Dict[]; total: number }>(`/customers?${qs({ ...f, size: 25 })}`);
  const [open, setOpen] = useState<string | null>(null);
  return (<section><div className="topbar"><h1>Customers</h1></div>
    <form className="row" style={{ marginBottom: '1rem', flexWrap: 'wrap' }} onSubmit={(ev) => { ev.preventDefault(); setF({ ...f, q: String(new FormData(ev.currentTarget).get('q') ?? ''), page: 1 }); }}>
      <label className="visually-hidden" htmlFor="cq">Search customers</label><input id="cq" name="q" placeholder="Name or email" />
      <label className="visually-hidden" htmlFor="ck">Customer type</label>
      <select id="ck" value={f.kind} onChange={(ev) => setF({ ...f, kind: ev.target.value, page: 1 })}><option value="">All types</option><option value="retail">Retail</option><option value="wholesale">Wholesale</option></select>
      <label className="visually-hidden" htmlFor="cd">Demo data</label>
      <select id="cd" value={f.demo} onChange={(ev) => setF({ ...f, demo: ev.target.value, page: 1 })}><option value="">Demo + real</option><option value="true">Demo only</option><option value="false">Real only</option></select>
      <button className="btn">Search</button></form>
    <Err e={e} />
    <div className="panel scroll"><table className="grid"><thead><tr><th>Customer</th><th>Type</th><th>Verified</th><th>Orders</th><th>Spent</th><th>Last order</th><th>Status</th></tr></thead>
      <tbody>{d?.items.map((c) => <tr key={String(c.id)}><td><button className="btn ghost" onClick={() => setOpen(String(c.id))}>{String(c.name)}</button> <Demo on={c.is_demo} /><br /><small>{String(c.email)}</small></td>
        <td>{String(c.kind)}</td><td>{fmt(c.verified)}</td><td>{String(c.orders)}</td><td>{inr(c.spent)}</td><td>{when(c.last_order)}</td><td><Pill v={c.status} /></td></tr>)}</tbody></table>
      {d && <Pager page={f.page} size={25} total={d.total} set={(p) => setF({ ...f, page: p })} />}</div>
    {open && <Drawer title="Customer" onClose={() => setOpen(null)}><CustomerDetail id={open} /></Drawer>}
  </section>);
}
function CustomerDetail({ id }: { id: string }) {
  const [c, reload, e] = useData<Dict>(`/customers/${id}`); const [err, setErr] = useState('');
  if (!c) return <Err e={e} />;
  const upd = async (body: Dict) => { try { await patch(`/customers/${id}`, body); reload(); } catch (x) { setErr((x as Error).message); } };
  return <div><Err e={err} /><h3>{String(c.name)} <Demo on={c.is_demo} /></h3>
    <p>{String(c.email)} · {String(c.phone ?? '')} · {String(c.kind)}{c.company ? ` · ${String(c.company)}` : ''}</p>
    <p>Verified {fmt(c.verified)} · marketing consent {fmt(c.marketing_consent)} · ERPNext customer {c.erp_customer ? <code>{String(c.erp_customer)}</code> : '—'} · joined {when(c.created_at)}</p>
    <div className="row" style={{ marginBottom: '1rem' }}>
      <button className="btn ghost" onClick={() => upd({ status: c.status === 'disabled' ? 'active' : 'disabled' })}>{c.status === 'disabled' ? 'Re-enable account' : 'Disable account'}</button>
      <button className="btn ghost" onClick={() => upd({ kind: c.kind === 'wholesale' ? 'retail' : 'wholesale' })}>Make {c.kind === 'wholesale' ? 'retail' : 'wholesale'}</button></div>
    <div className="panel"><h3>Addresses</h3><ul className="plain">{(c.addresses as Dict[]).map((a, i) => <li key={i}>{[a.label, a.city, a.state, a.postal_code].filter(Boolean).map(String).join(' · ')}</li>)}</ul></div>
    <div className="panel scroll"><h3>Orders</h3><table className="grid"><tbody>{(c.orders as Dict[]).map((o) => <tr key={String(o.number)}><td>{String(o.number)}</td><td>{when(o.placed_at)}</td><td>{inr(o.grand_total)}</td><td><Pill v={o.status} /></td></tr>)}</tbody></table></div>
    <p><small>Viewing a customer record is logged in the audit trail.</small></p></div>;
}

// ------------------------------------------------------------------ inventory
export function Inventory() {
  const [d, reload, e] = useData<{ threshold: number; low: number; source: string; items: Dict[] }>('/inventory');
  const [only, setOnly] = useState(false);
  const items = (d?.items ?? []).filter((i) => !only || ['low', 'out'].includes(String(i.state)));
  return (<section><div className="topbar"><h1>Inventory</h1><button className="btn ghost" onClick={reload}>Refresh</button></div><Err e={e} />
    {d && <p className={`notice ${d.low ? 'bad' : 'ok'}`}>{d.low ? `${d.low} product(s) at or below the low-stock threshold (${d.threshold}).` : `All mapped products are above the low-stock threshold (${d.threshold}).`}</p>}
    <label className="row" style={{ marginBottom: '0.8rem' }}><input type="checkbox" checked={only} onChange={(ev) => setOnly(ev.target.checked)} /> Show only low or out of stock</label>
    <div className="panel scroll"><table className="grid"><thead><tr><th>Product</th><th>SKU</th><th>Available</th><th>Price</th><th>State</th></tr></thead>
      <tbody>{items.map((i) => <tr key={String(i.slug)}><td>{String(i.name)}</td><td><code>{String(i.sku ?? '—')}</code></td><td>{i.available === null ? '—' : String(i.available)}</td><td>{inr(i.price)}</td><td><Pill v={i.state} /></td></tr>)}</tbody></table></div>
    <p><small>Source: {d?.source}. Stock is owned by ERPNext; adjust it there.</small></p></section>);
}

// ------------------------------------------------------------------ sales
function Bars({ rows, label }: { rows: Dict[]; label: string }) {
  const m = Math.max(1, ...rows.map((r) => Number(r.revenue)));
  if (!rows.length) return <p>No sales in this period.</p>;
  return <div className="bars" role="list" aria-label={label}>{rows.map((r) => <div className="bar" role="listitem" key={String(r.key)}><span>{String(r.key ?? '—')}</span>
    <span className="fill" style={{ width: `${(Number(r.revenue) / m) * 100}%` }} /><span>{inr(r.revenue)}</span></div>)}</div>;
}
type Summary = { days: number; current: Dict; previous: Dict; series: { day: string; orders: number; revenue: string }[]; by_flavour: Dict[]; by_format: Dict[]; top_products: Dict[];
  by_kind: Record<string, Dict>; status: Record<string, number>; repeat_customers: number; sync_pending: number };
function delta(cur: unknown, prev: unknown) { const c = Number(cur), p = Number(prev); if (!p) return ''; const d = ((c - p) / p) * 100; return `${d >= 0 ? '▲' : '▼'} ${Math.abs(d).toFixed(0)}% vs previous`; }
export function Sales() {
  const [days, setDays] = useState(30); const [demo, setDemo] = useState('');
  const [d, , e] = useData<Summary>(`/sales/summary?${qs({ days, demo })}`);
  const max = Math.max(1, ...(d?.series ?? []).map((s) => Number(s.revenue)));
  const W = 640, H = 160;
  const pts = (d?.series ?? []).map((s, i, a) => `${a.length < 2 ? 0 : (i / (a.length - 1)) * W},${H - (Number(s.revenue) / max) * (H - 12)}`).join(' ');
  return (<section><div className="topbar"><h1>Sales</h1><div className="row">
    <label className="visually-hidden" htmlFor="sd">Period</label><select id="sd" value={days} onChange={(ev) => setDays(Number(ev.target.value))}>{[7, 30, 90, 180, 365].map((n) => <option key={n} value={n}>Last {n} days</option>)}</select>
    <label className="visually-hidden" htmlFor="sdm">Demo data</label><select id="sdm" value={demo} onChange={(ev) => setDemo(ev.target.value)}><option value="">Demo + real</option><option value="true">Demo only</option><option value="false">Real only</option></select></div></div>
    <Err e={e} />
    {d && <>
      <div className="cards">{[['Revenue (net of refunds)', inr(d.current.revenue), delta(d.current.revenue, d.previous.revenue)], ['Paid orders', String(d.current.orders), delta(d.current.orders, d.previous.orders)],
        ['Average order value', inr(d.current.aov), delta(d.current.aov, d.previous.aov)], ['Customers', String(d.current.customers), `${d.repeat_customers} repeat`],
        ['Refunds', inr(d.current.refunds), ''], ['Unpaid / failed', String(d.current.unpaid_or_failed), `${d.sync_pending} awaiting ERPNext sync`]].map(([l, v, s]) =>
        <div className="card" key={l}><div>{l}</div><div className="v">{v}</div><small>{s}</small></div>)}</div>
      <div className="panel"><h2>Revenue per day</h2>{d.series.length < 2 ? <p>Not enough data yet.</p> : <figure style={{ margin: 0 }}>
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Revenue per day, last ${d.days} days`} style={{ width: '100%', height: 170 }}><polyline points={pts} fill="none" stroke="#8A5F14" strokeWidth="2.5" /></svg>
        <figcaption className="visually-hidden">{d.series.map((s) => `${s.day}: ₹${s.revenue}`).join('; ')}</figcaption></figure>}</div>
      <div className="form-grid">
        <div className="panel"><h2>By flavour</h2><Bars rows={d.by_flavour} label="Revenue by flavour" /></div>
        <div className="panel"><h2>By format</h2><Bars rows={d.by_format} label="Revenue by format" /></div>
        <div className="panel"><h2>Top products</h2><Bars rows={d.top_products} label="Top products" /></div>
        <div className="panel"><h2>Retail vs wholesale</h2><Bars rows={Object.entries(d.by_kind).map(([k, v]) => ({ key: k, revenue: v.revenue }))} label="Revenue by customer type" />
          <h3>Order status</h3><p>{Object.entries(d.status).map(([k, v]) => `${k.replace(/_/g, ' ')} ${v}`).join(' · ')}</p></div>
      </div></>}
  </section>);
}

// ------------------------------------------------------------------ coupons, mailbox, settings
export function Coupons() {
  return <section><p className="notice">Codes are stored in upper case. Coupons apply at checkout and are re-validated when the order is placed.</p><ResourceView name="coupons" /></section>;
}
export function Mailbox() {
  const [f, setF] = useState({ q: '', page: 1 });
  const [d, , e] = useData<{ provider: string; items: Dict[]; total: number }>(`/mailbox?${qs({ ...f, size: 25 })}`);
  const [open, setOpen] = useState<Dict | null>(null);
  return (<section><div className="topbar"><h1>Customer messages</h1></div>
    {d && <p className="notice">Provider: {d.provider}. Choose the real email provider in Settings once it is approved.</p>}
    <form className="row" style={{ marginBottom: '1rem' }} onSubmit={(ev) => { ev.preventDefault(); setF({ q: String(new FormData(ev.currentTarget).get('q') ?? ''), page: 1 }); }}>
      <label className="visually-hidden" htmlFor="mq">Search messages</label><input id="mq" name="q" placeholder="Recipient, subject or template" /><button className="btn">Search</button></form>
    <Err e={e} />
    <div className="panel scroll"><table className="grid"><thead><tr><th>When</th><th>To</th><th>Subject</th><th>Template</th><th>Status</th></tr></thead>
      <tbody>{d?.items.map((m) => <tr key={String(m.id)}><td>{when(m.created_at)}</td><td>{String(m.to)}</td><td><button className="btn ghost" onClick={() => setOpen(m)}>{String(m.subject)}</button></td><td>{String(m.template)}</td><td><Pill v={m.status} /></td></tr>)}</tbody></table>
      {d && <Pager page={f.page} size={25} total={d.total} set={(p) => setF({ ...f, page: p })} />}</div>
    {open && <Drawer title={String(open.subject)} onClose={() => setOpen(null)}><p>To {String(open.to)} · {when(open.created_at)} · <Pill v={open.status} /></p><pre style={{ whiteSpace: 'pre-wrap' }}>{String(open.body)}</pre></Drawer>}
  </section>);
}
export function CommerceSettings() {
  const [d, reload, e] = useData<{ value: Dict }>('/commerce/settings'); const [msg, setMsg] = useState(''); const [err, setErr] = useState('');
  const [text, setText] = useState('');
  // eslint-disable-next-line react-hooks/set-state-in-effect -- sync editor with loaded value
  useEffect(() => { if (d) setText(JSON.stringify({ tax: d.value.tax, shipping: d.value.shipping, low_stock_threshold: d.value.low_stock_threshold, max_qty_per_line: d.value.max_qty_per_line }, null, 2)); }, [d]);
  return <div className="panel"><h2>Commerce settings</h2><Err e={e || err} />{msg && <p className="notice ok">{msg}</p>}
    <p className="notice">The tax rate is a <b>synthetic demo value</b> until the business confirms its GST registration and rates. Changes are privileged and audited.</p>
    <form className="form" onSubmit={async (ev) => { ev.preventDefault(); setErr(''); setMsg('');
      try { await put('/commerce/settings', JSON.parse(text)); setMsg('Saved.'); reload(); } catch (x) { setErr(x instanceof SyntaxError ? 'The JSON is not valid.' : (x as Error).message); } }}>
      <div className="field"><label htmlFor="cs">Tax, shipping and limits (JSON)</label><textarea id="cs" value={text} onChange={(ev) => setText(ev.target.value)} rows={16} /></div>
      <button className="btn">Save</button></form></div>;
}
