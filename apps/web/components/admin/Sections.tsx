'use client';
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { call, get, postA, put, type Row, type Session } from '@/lib/admin/api';
import { Markdown } from '../site/Markdown';
import { fmt, ResourceView } from './Resource';
import { Icon } from '../icons/Icon';
import { CommerceSettings } from './Commerce';

function useLoad<T>(path: string | null): [T | null, () => void, string] {
  const [d, setD] = useState<T | null>(null); const [e, setE] = useState('');
  const load = useCallback(() => { if (path) get<T>(path).then((x) => { setD(x); setE(''); }).catch((x: Error) => setE(x.message)); }, [path]);
   
  useEffect(() => { load(); }, [load]);
  return [d, load, e];
}
function Tabs({ tabs, children }: { tabs: string[]; children: (t: string) => ReactNode }) {
  const [t, setT] = useState(tabs[0]);
  return <><div className="tabs" role="tablist">{tabs.map((x) => <button key={x} role="tab" aria-selected={t === x} onClick={() => setT(x)}>{x}</button>)}</div><div role="tabpanel">{children(t)}</div></>;
}
const Err = ({ e }: { e: string }) => (e ? <p className="notice bad" role="alert">{e}</p> : null);
function Bars({ items, label }: { items: { key: string | null; value: number }[]; label: string }) {
  const max = Math.max(1, ...items.map((i) => Number(i.value)));
  if (!items.length) return <p style={{ color: 'var(--ink-soft)' }}>No data yet.</p>;
  return <div className="bars" role="list" aria-label={label}>{items.map((i) => <div className="bar" role="listitem" key={String(i.key)}><span>{i.key ?? '—'}</span><span className="fill" style={{ width: `${(Number(i.value) / max) * 100}%` }} /><span>{i.value}</span></div>)}</div>;
}
function Line({ series, label }: { series: { date: string; value: number }[]; label: string }) {
  if (series.length < 2) return <p style={{ color: 'var(--ink-soft)' }}>Not enough data yet.</p>;
  const max = Math.max(...series.map((s) => s.value), 1); const w = 600; const h = 140;
  const pts = series.map((s, i) => `${(i / (series.length - 1)) * w},${h - (s.value / max) * (h - 10)}`).join(' ');
  return <figure style={{ margin: 0 }}><svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={label} style={{ width: '100%', height: 150 }}><polyline points={pts} fill="none" stroke="#6b3a12" strokeWidth="2.5" /></svg>
    <figcaption className="visually-hidden">{series.map((s) => `${s.date}: ${s.value}`).join('; ')}</figcaption></figure>;
}

// ------------------------------------------------------------------ dashboard
export function Dashboard({ session }: { session: Session }) {
  const [d, , e] = useLoad<{ cards: { key: string; label: string; value: number }[]; sync?: { cursors: Row[]; outbox: Record<string, number>; conflicts_open: number }; security_open?: number }>('/dashboard');
  return (<section><div className="topbar"><h1>Good to see you, {session.user.name.split(' ')[0]}</h1></div><Err e={e} />
    <div className="cards">{d?.cards.map((c) => <div className="card" key={c.key}><div>{c.label}</div><div className="v">{c.value}</div></div>)}</div>
    {d?.security_open ? <p className="notice bad">{d.security_open} open medium/high security events. Review them under Security.</p> : null}
    {d?.sync && <div className="panel"><h2>ERPNext synchronisation</h2>
      <p>Outbox: {Object.entries(d.sync.outbox).map(([k, v]) => `${k} ${v}`).join(', ') || 'empty'} · open conflicts {d.sync.conflicts_open}</p>
      <div className="scroll"><table className="grid"><thead><tr><th>Document type</th><th>Last run</th><th>Status</th><th>Records</th></tr></thead>
        <tbody>{d.sync.cursors.map((c) => <tr key={String(c.doctype)}><td>{String(c.doctype)}</td><td>{fmt(c.last_run_at)}</td><td>{fmt(c.last_status)}</td><td>{String(c.records)}</td></tr>)}</tbody></table></div></div>}
    {!session.user.mfa && <p className="notice">Two-factor authentication is not enabled for your account. Enable it under Security.</p>}
  </section>);
}

// ------------------------------------------------------------------ products & prices
export function Products() {
  return <Tabs tabs={['Products', 'Copy & SEO', 'Prices', 'Flavours', 'Formats']}>{(t) => t === 'Products' ? <ResourceView name="products" detail={(r) => <ProductOverview id={String(r.id)} />} />
    : t === 'Copy & SEO' ? <ResourceView name="product-translations" />
    : t === 'Prices' ? <ResourceView name="prices" actions={(r, reload) => <div className="row" style={{ marginBottom: '1rem' }}>
        <span>Status: {fmt(r.approved)}</span>
        <button className="btn" onClick={async () => { await postA(`/prices/${r.id}/approve`, { approved: !r.approved }); reload(); }}>{r.approved ? 'Withdraw approval' : 'Approve for display'}</button>
        <small>Approval is a privileged action; you may be asked for your password.</small></div>} />
    : t === 'Flavours' ? <ResourceView name="flavours" /> : <ResourceView name="families" />}</Tabs>;
}
function ProductOverview({ id }: { id: string }) {
  const [d] = useLoad<Row & { erp_item: Row | null; translations: Row[]; prices: Row[] }>(`/products/${id}/overview`);
  if (!d) return null;
  return <div className="panel"><h3>Operational data (ERPNext)</h3>{d.erp_item ? <p>{String(d.erp_item.item_name)} · group {String(d.erp_item.item_group)} · UOM {String(d.erp_item.stock_uom)}</p> : <p>Not linked to an ERPNext Item yet.</p>}
    <p>{d.translations.length} translation(s), {d.prices.length} price row(s).</p></div>;
}

// ------------------------------------------------------------------ quality
export function Quality() {
  return <Tabs tabs={['Batches', 'Lab reports']}>{(t) => t === 'Batches'
    ? <ResourceView name="batches" detail={(r) => <BatchDetail id={String(r.id)} />} />
    : <ResourceView name="lab-reports" actions={(r, reload) => <div className="row" style={{ marginBottom: '1rem' }}>
        <span>Verified {fmt(r.verified)} · Published {fmt(r.published)}</span>
        <button className="btn" onClick={async () => { try { await postA(`/lab-reports/${r.id}/verify`, { verified: !r.verified }); reload(); } catch (e) { alert((e as Error).message); } }}>{r.verified ? 'Withdraw verification' : 'Verify against the original'}</button>
        <button className="btn ghost" disabled={!r.verified} onClick={async () => { await postA(`/lab-reports/${r.id}/publish`, { published: !r.published }); reload(); }}>{r.published ? 'Unpublish' : 'Publish'}</button></div>} />}</Tabs>;
}
function BatchDetail({ id }: { id: string }) {
  const [d] = useLoad<Row & { reports: Row[]; inspections: Row[]; trace_url: string }>(`/batches/${id}/detail`);
  if (!d) return null;
  return <div className="panel"><p>Trace link: <a href={d.trace_url} target="_blank" rel="noopener">{d.trace_url}</a></p>
    <p><a className="btn ghost" href={`/api/v1/admin/batches/${id}/qr.svg`} download>Download QR code (SVG)</a></p>
    <p>{d.reports.length} lab report(s), {d.inspections.length} ERPNext inspection(s).</p></div>;
}

// ------------------------------------------------------------------ content
export function Content() {
  return <Tabs tabs={['All content', 'Calendar', 'Categories']}>{(t) => t === 'All content' ? <ResourceView name="content"
      actions={(r, reload) => <ContentWorkflow row={r} reload={reload} />} detail={(r) => <details className="panel"><summary>Preview</summary><div style={{ maxWidth: '65ch' }}><h2>{String(r.title)}</h2><Markdown>{String(r.body ?? '')}</Markdown></div></details>} />
    : t === 'Calendar' ? <Calendar /> : <ResourceView name="categories" />}</Tabs>;
}
const ACTIONS: Record<string, string[]> = { draft: ['submit', 'archive'], in_review: ['approve', 'request_changes'], approved: ['publish', 'schedule', 'request_changes', 'archive'],
  scheduled: ['unpublish'], published: ['unpublish'], unpublished: ['submit', 'publish', 'archive'], archived: ['restore'] };
function ContentWorkflow({ row, reload }: { row: Row; reload: () => void }) {
  const [msg, setMsg] = useState(''); const [when, setWhen] = useState('');
  const [revs, loadRevs] = useLoad<{ items: Row[] }>(`/content/${row.id}/revisions`);
  const act = async (action: string) => {
    setMsg('');
    try { await postA(`/content/${row.id}/transition`, { action, publish_at: action === 'schedule' && when ? new Date(when).toISOString() : null }); reload(); loadRevs(); }
    catch (e) { setMsg((e as Error).message); }
  };
  return <div className="panel"><div className="row"><span>Status {fmt(row.status)} · version {String(row.version)}</span>
    {(ACTIONS[String(row.status)] ?? []).map((a) => a === 'schedule'
      ? <span key={a} className="row"><input type="datetime-local" aria-label="Publish time" value={when} onChange={(e) => setWhen(e.target.value)} /><button className="btn ghost" onClick={() => act(a)}>Schedule</button></span>
      : <button key={a} className="btn ghost" onClick={() => act(a)}>{a.replace('_', ' ')}</button>)}</div>
    {msg && <p className="notice bad" role="alert" style={{ marginTop: '0.8rem' }}>{msg}</p>}
    <details style={{ marginTop: '0.8rem' }}><summary>Revision history ({revs?.items.length ?? 0})</summary>
      <ul>{revs?.items.map((r) => <li key={String(r.id)}>v{String(r.version)} · {fmt(r.created_at)} · {String(r.note ?? '')}
        {['draft', 'unpublished'].includes(String(row.status)) && <button className="btn ghost" style={{ marginLeft: 8 }} onClick={async () => { await postA(`/content/${row.id}/revisions/${r.version}/restore`); reload(); loadRevs(); }}>Restore</button>}</li>)}</ul></details></div>;
}
function Calendar() {
  const [d] = useLoad<{ items: { id: string; title: string; kind: string; status: string; date: string }[] }>('/content-calendar');
  const byDay = new Map<string, typeof d extends null ? never : NonNullable<typeof d>['items']>();
  d?.items.forEach((i) => { const k = i.date.slice(0, 10); byDay.set(k, [...(byDay.get(k) ?? []), i]); });
  return <div className="panel"><h2>Content calendar</h2><table className="grid"><thead><tr><th>Date</th><th>Items</th></tr></thead>
    <tbody>{[...byDay.entries()].sort().map(([day, items]) => <tr key={day}><td>{day}</td><td>{items.map((i) => <div key={i.id}>{fmt(i.status)} {i.title} <small>({i.kind})</small></div>)}</td></tr>)}</tbody></table></div>;
}

// ------------------------------------------------------------------ DAM
export function Assets() {
  const [q, setQ] = useState(''); const [kind, setKind] = useState('');
  const [d, reload, e] = useLoad<{ items: Row[] }>(`/r/assets?size=200${q ? `&q=${encodeURIComponent(q)}` : ''}${kind ? `&f=kind:${kind}` : ''}`);
  const [open, setOpen] = useState<Row | null>(null); const [msg, setMsg] = useState('');
  const file = useRef<HTMLInputElement>(null);
  async function upload(ev: React.FormEvent<HTMLFormElement>) {
    ev.preventDefault(); const fd = new FormData(ev.currentTarget);
    try { const a = await call<Row>('POST', '/assets/upload', fd); setMsg(`Uploaded ${a.title}`); ev.currentTarget.reset(); reload(); } catch (x) { setMsg((x as Error).message); }
  }
  const review = async (decision: string) => { if (!open) return; try { setOpen(await postA<Row>(`/assets/${open.id}/review`, { decision })); reload(); } catch (x) { alert((x as Error).message); } };
  const vis = async (visibility: string) => { if (!open) return; try { setOpen(await postA<Row>(`/assets/${open.id}/visibility`, { visibility })); reload(); } catch (x) { alert((x as Error).message); } };
  return (<section><div className="topbar"><h1>Digital assets</h1></div><Err e={e} />
    <form className="panel form" onSubmit={upload}><h2>Upload</h2><div className="form-grid">
      <div className="field"><label htmlFor="up-file">File (images, video, PDF, Word, GLB/glTF, .blend, textures)</label><input id="up-file" ref={file} name="file" type="file" required /></div>
      <div className="field"><label htmlFor="up-title">Title</label><input id="up-title" name="title" maxLength={200} /></div>
      <div className="field"><label htmlFor="up-vis">Visibility</label><select id="up-vis" name="visibility"><option value="private">Private</option><option value="public">Public (after approval)</option></select></div>
      <div className="field"><label htmlFor="up-tags">Tags (comma separated)</label><input id="up-tags" name="tags" /></div>
      <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}><input type="checkbox" name="is_concept" value="true" /> Concept / not a real product photo</label></div>
      <div className="row"><button className="btn">Upload</button>{msg && <span role="status">{msg}</span>}</div></form>
    <div className="row" style={{ marginBottom: '1rem' }}><input aria-label="Search assets" placeholder="Search" value={q} onChange={(x) => setQ(x.target.value)} style={{ minHeight: 36 }} />
      <select aria-label="Kind" value={kind} onChange={(x) => setKind(x.target.value)} style={{ minHeight: 36 }}><option value="">All kinds</option>{['image', 'video', 'pdf', 'document', 'model', 'blend', 'texture'].map((k) => <option key={k}>{k}</option>)}</select></div>
    <div className="assets">{d?.items.map((a) => <button className="asset" key={String(a.id)} onClick={() => setOpen(a)}>
      <div className="thumb">{a.kind === 'image' ? <img src={`/api/v1/admin/assets/${a.id}/file`} alt="" loading="lazy" /> : String(a.kind).toUpperCase()}</div>
      <div className="meta"><strong>{String(a.title)}</strong><br />{fmt(a.status)} {fmt(a.visibility)} v{String(a.current_version)}</div></button>)}</div>
    {open && <><div className="drawer-backdrop" onClick={() => setOpen(null)} /><div className="drawer" role="dialog" aria-modal="true" aria-label="Asset">
      <div className="topbar"><h2>{String(open.title)}</h2><button className="btn ghost" autoFocus onClick={() => setOpen(null)}>Close</button></div>
      <p>ID <code>{String(open.id)}</code> · {String(open.mime_type)} · status {fmt(open.status)} · {fmt(open.visibility)}{open.is_concept ? ' · concept' : ''}</p>
      {open.visibility === 'public' && open.status === 'approved' && <p>Public URL: <code>/media/{String(open.id)}</code></p>}
      <div className="row"><button className="btn ghost" onClick={() => review('submit')}>Submit for review</button><button className="btn" onClick={() => review('approve')}>Approve</button>
        <button className="btn ghost" onClick={() => review('reject')}>Reject</button><button className="btn ghost" onClick={() => review('archive')}>Archive</button>
        <button className="btn ghost" onClick={() => vis(open.visibility === 'public' ? 'private' : 'public')}>Make {open.visibility === 'public' ? 'private' : 'public'}</button>
        <a className="btn ghost" href={`/api/v1/admin/assets/${open.id}/file`} target="_blank" rel="noopener">Open file</a></div>
      <AssetVersions id={String(open.id)} onUploaded={async () => { setOpen(await get<Row>(`/r/assets/${open.id}`)); reload(); }} /></div></>}
  </section>);
}
function AssetVersions({ id, onUploaded }: { id: string; onUploaded: () => void }) {
  const [d, reload] = useLoad<{ items: Row[] }>(`/assets/${id}/versions`);
  return <div className="panel" style={{ marginTop: '1rem' }}><h3>Version history</h3>
    <ul>{d?.items.map((v) => <li key={String(v.id)}>v{String(v.version)} · {String(v.filename)} · {Math.round(Number(v.size_bytes) / 1024)} KB · {fmt(v.created_at)} · sha256 {String(v.sha256).slice(0, 12)}…</li>)}</ul>
    <form onSubmit={async (e) => { e.preventDefault(); await call('POST', `/assets/${id}/versions`, new FormData(e.currentTarget)); reload(); onUploaded(); }} className="row">
      <label htmlFor="ver-file" className="visually-hidden">New version</label><input id="ver-file" type="file" name="file" required /><button className="btn ghost">Upload new version</button></form></div>;
}

// ------------------------------------------------------------------ CRM
type Board = { pipeline: { id: string; name: string } | null; pipelines: { id: string; name: string }[]; stages: { id: string; name: string; outcome: string | null; leads: Row[] }[] };
export function Crm() {
  return <Tabs tabs={['Pipeline', 'Follow-ups', 'Enquiries', 'Leads', 'Performance']}>{(t) => t === 'Pipeline' ? <Pipeline /> : t === 'Follow-ups' ? <FollowUps />
    : t === 'Enquiries' ? <ResourceView name="enquiries" detail={(r) => <EnquiryItems row={r} />} /> : t === 'Leads' ? <ResourceView name="leads" detail={(r) => <LeadDetail id={String(r.id)} />} /> : <CrmBi />}</Tabs>;
}
function EnquiryItems({ row }: { row: Row }) {
  return <div className="panel"><h3>Request</h3><p style={{ whiteSpace: 'pre-wrap' }}>{String(row.message ?? '')}</p><p>{row.email ? <a href={`mailto:${row.email}`}>{String(row.email)}</a> : null} {String(row.phone ?? '')}</p>
    <pre style={{ whiteSpace: 'pre-wrap' }}>{JSON.stringify(row.requirements, null, 2)}</pre>{row.lead_id ? <p>Lead {String(row.lead_id)}</p> : null}</div>;
}
function Pipeline() {
  const [pid, setPid] = useState('');
  const [b, reload, e] = useLoad<Board>(`/crm/board${pid ? `?pipeline_id=${pid}` : ''}`);
  const [drag, setDrag] = useState<string | null>(null); const [over, setOver] = useState<string | null>(null);
  const [lead, setLead] = useState<string | null>(null);
  const move = async (leadId: string, stage: { id: string; outcome: string | null }) => {
    const lost_reason = stage.outcome === 'lost' ? prompt('Why was this lead lost?') : null;
    if (stage.outcome === 'lost' && !lost_reason) return;
    try { await postA(`/leads/${leadId}/move`, { stage_id: stage.id, lost_reason }); reload(); } catch (x) { alert((x as Error).message); }
  };
  return <section><Err e={e} /><div className="row" style={{ marginBottom: '1rem' }}><label htmlFor="pl">Pipeline</label>
    <select id="pl" value={pid || b?.pipeline?.id || ''} onChange={(x) => setPid(x.target.value)}>{b?.pipelines?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></div>
    <div className="kanban">{b?.stages.map((s) => <div key={s.id} className={`col ${over === s.id ? 'drop' : ''}`} onDragOver={(x) => { x.preventDefault(); setOver(s.id); }} onDragLeave={() => setOver(null)}
      onDrop={() => { if (drag) move(drag, s); setDrag(null); setOver(null); }} aria-label={`${s.name} stage`} role="group">
      <h3>{s.name} <span className="pill">{s.leads.length}</span></h3>
      {s.leads.map((l) => <div key={String(l.id)} className="lead" draggable onDragStart={() => setDrag(String(l.id))}>
        <button className="btn ghost" style={{ padding: 0, border: 0, minHeight: 0, fontWeight: 600, textAlign: 'left' }} onClick={() => setLead(String(l.id))}>{String(l.title)}</button>
        <div style={{ fontSize: '0.8rem', color: 'var(--ink-soft)' }}>{String(l.segment ?? '')} {l.country ? `· ${l.country}` : ''}{l.next_follow_up_at ? <> · follow up {fmt(l.next_follow_up_at)}</> : null}</div>
        <label className="visually-hidden" htmlFor={`mv-${l.id}`}>Move {String(l.title)} to stage</label>
        <select id={`mv-${l.id}`} value={s.id} onChange={(x) => { const t = b.stages.find((st) => st.id === x.target.value); if (t) move(String(l.id), t); }} style={{ marginTop: 6, width: '100%' }}>
          {b.stages.map((st) => <option key={st.id} value={st.id}>{st.name}</option>)}</select></div>)}</div>)}</div>
    {lead && <><div className="drawer-backdrop" onClick={() => setLead(null)} /><div className="drawer" role="dialog" aria-modal="true" aria-label="Lead"><div className="topbar"><h2>Lead</h2><button className="btn ghost" autoFocus onClick={() => setLead(null)}>Close</button></div><LeadDetail id={lead} onChange={reload} /></div></>}
  </section>;
}
function LeadDetail({ id, onChange }: { id: string; onChange?: () => void }) {
  const [d, reload] = useLoad<{ lead: Row; activities: Row[]; enquiries: (Row & { items: Row[] })[] }>(`/leads/${id}/activities`);
  const [staff] = useLoad<{ items: { id: string; name: string }[] }>('/staff');
  if (!d) return null;
  return <div><p><strong>{String(d.lead.contact_name)}</strong> · {String(d.lead.company ?? '')} · <a href={`mailto:${d.lead.email}`}>{String(d.lead.email)}</a> {String(d.lead.phone ?? '')}</p>
    <p>Stage {String((d.lead as Row & { stage_id: string }).stage_id).slice(0, 8)} · ERPNext lead {fmt(d.lead.erp_lead)} · estimated value {fmt(d.lead.estimated_value)} <small>(staff estimate)</small></p>
    <div className="row"><label htmlFor="own">Owner</label><select id="own" value={String(d.lead.owner_id ?? '')} onChange={async (e) => { await postA(`/leads/${id}/assign`, { owner_id: e.target.value || null }); reload(); onChange?.(); }}>
      <option value="">Unassigned</option>{staff?.items.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></div>
    <h3 style={{ marginTop: '1rem' }}>Enquiries</h3>{d.enquiries.map((e) => <div key={String(e.id)} className="panel"><strong>{String(e.reference)}</strong> {fmt(e.kind)} {fmt(e.created_at)}<p style={{ whiteSpace: 'pre-wrap' }}>{String(e.message)}</p>
      {e.items.length > 0 && <table className="grid"><thead><tr><th>Product</th><th>Qty</th><th>Unit</th><th>Packaging</th></tr></thead><tbody>{e.items.map((i) => <tr key={String(i.id)}><td>{String(i.product_label)}</td><td>{String(i.quantity)}</td><td>{String(i.unit)}</td><td>{String(i.packaging_preference ?? '')}</td></tr>)}</tbody></table>}</div>)}
    <h3>Add activity</h3>
    <form className="form" onSubmit={async (e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); await postA(`/leads/${id}/activities`, { kind: fd.get('kind'), body: fd.get('body'), due_at: fd.get('due') ? new Date(String(fd.get('due'))).toISOString() : null }); e.currentTarget.reset(); reload(); onChange?.(); }}>
      <div className="form-grid"><div className="field"><label htmlFor="ak">Type</label><select id="ak" name="kind">{['note', 'call', 'email', 'meeting', 'task'].map((k) => <option key={k}>{k}</option>)}</select></div>
        <div className="field"><label htmlFor="ad">Follow-up due</label><input id="ad" name="due" type="datetime-local" /></div></div>
      <div className="field"><label htmlFor="ab">Details</label><textarea id="ab" name="body" required rows={3} /></div><div><button className="btn">Add</button></div></form>
    <h3 style={{ marginTop: '1rem' }}>Communication history</h3>
    <ol style={{ paddingLeft: '1.2rem' }}>{d.activities.map((a) => <li key={String(a.id)} style={{ marginBottom: '0.5rem' }}>{fmt(a.kind)} {fmt(a.created_at)} · {String(a.author_label)}<div style={{ whiteSpace: 'pre-wrap' }}>{String(a.body)}</div>
      {a.due_at ? <div>Due {fmt(a.due_at)} {a.done_at ? <><Icon name="check" /> done</> : <button className="btn ghost" onClick={async () => { await postA(`/activities/${a.id}/done`); reload(); }}>Mark done</button>}</div> : null}</li>)}</ol></div>;
}
function FollowUps() {
  const [mine, setMine] = useState(false);
  const [d, reload] = useLoad<{ items: Row[] }>(`/crm/follow-ups${mine ? '?mine=true' : ''}`);
  return <div className="panel"><label><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Only my leads</label>
    <table className="grid" style={{ marginTop: '0.8rem' }}><thead><tr><th>Due</th><th>Type</th><th>Details</th><th /></tr></thead><tbody>{d?.items.map((a) => <tr key={String(a.id)}>
      <td>{fmt(a.due_at)} {new Date(String(a.due_at)) < new Date() && <span className="pill bad">overdue</span>}</td><td>{String(a.kind)}</td><td>{String(a.body)}</td>
      <td><button className="btn ghost" onClick={async () => { await postA(`/activities/${a.id}/done`); reload(); }}>Done</button></td></tr>)}</tbody></table>{d?.items.length === 0 && <p>No follow-ups due in the next 7 days.</p>}</div>;
}
function CrmBi() {
  const [d] = useLoad<{ stages: { stage: string; leads: number; estimated_value: string }[]; segments: { key: string; value: number }[]; conversion_rate: number | null; leads: number; won: number; note: string }>('/bi/crm');
  if (!d) return null;
  return <div><div className="cards"><div className="card">Leads<div className="v">{d.leads}</div></div><div className="card">Won<div className="v">{d.won}</div></div>
    <div className="card">Conversion<div className="v">{d.conversion_rate === null ? '—' : `${(d.conversion_rate * 100).toFixed(1)}%`}</div></div></div>
    <div className="panel"><h2>Leads by stage</h2><Bars label="Leads by stage" items={d.stages.map((s) => ({ key: s.stage, value: s.leads }))} /></div>
    <div className="panel"><h2>Segments</h2><Bars label="Segments" items={d.segments} /><p><small>{d.note}</small></p></div></div>;
}

// ------------------------------------------------------------------ support
export function Support() {
  return <ResourceView name="tickets" detail={(r) => <TicketThread id={String(r.id)} />} />;
}
function TicketThread({ id }: { id: string }) {
  const [d, reload] = useLoad<Row & { messages: Row[] }>(`/tickets/${id}/thread`);
  if (!d) return null;
  return <div className="panel"><p>{String(d.name)} · <a href={`mailto:${d.email}`}>{String(d.email)}</a> {d.batch_no ? `· batch ${d.batch_no}` : ''} {d.erp_issue ? `· ERPNext ${d.erp_issue}` : ''}</p>
    <ol style={{ listStyle: 'none', padding: 0 }}>{d.messages.map((m) => <li key={String(m.id)} className="notice" style={{ borderLeftColor: m.direction === 'inbound' ? '#8c9a86' : m.direction === 'internal' ? '#8a5a00' : '#6b3a12' }}>
      <strong>{String(m.author_label)}</strong> {fmt(m.direction)} {fmt(m.created_at)}<div style={{ whiteSpace: 'pre-wrap' }}>{String(m.body)}</div></li>)}</ol>
    <form className="form" onSubmit={async (e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); await postA(`/tickets/${id}/reply`, { body: fd.get('body'), internal: fd.get('internal') === 'on', status: fd.get('status') || null }); e.currentTarget.reset(); reload(); }}>
      <div className="field"><label htmlFor="rb">Reply (visible on the visitor&apos;s tracking page; email/WhatsApp delivery awaits the notification decision)</label><textarea id="rb" name="body" required rows={4} /></div>
      <div className="row"><label><input type="checkbox" name="internal" /> Internal note</label><label htmlFor="rs">Set status</label><select id="rs" name="status"><option value="">Automatic</option>{['open', 'pending', 'resolved', 'closed'].map((s) => <option key={s}>{s}</option>)}</select><button className="btn">Send</button></div></form></div>;
}

// ------------------------------------------------------------------ careers
export function Careers() {
  return <Tabs tabs={['Openings', 'Applications']}>{(t) => t === 'Openings' ? <ResourceView name="jobs" /> : <ResourceView name="applications" detail={(r) => <div className="panel">
    <p>{String(r.email)} · {String(r.phone ?? '')} · {String(r.location ?? '')}</p><p style={{ whiteSpace: 'pre-wrap' }}>{String(r.cover_letter ?? '')}</p>
    <p>{(r.links as string[] | undefined)?.map((l) => <a key={l} href={l} rel="noopener noreferrer" target="_blank" style={{ marginRight: 8 }}>{l}</a>)}</p>
    {r.cv_asset_id ? <a className="btn ghost" href={`/api/v1/admin/assets/${r.cv_asset_id}/file`}>Download CV (access is logged)</a> : null}
    <p><small>Retain until {String(r.retain_until ?? '—')}</small></p></div>} />}</Tabs>;
}

// ------------------------------------------------------------------ marketing, SEO
export function Marketing() {
  return <Tabs tabs={['Campaigns', 'Segments', 'Subscribers', 'Promotions', 'Loyalty']}>{(t) => t === 'Campaigns' ? <ResourceView name="campaigns" />
    : t === 'Segments' ? <ResourceView name="segments" /> : t === 'Subscribers' ? <ResourceView name="subscribers" />
    : t === 'Promotions' ? <><p className="notice">Coupons and discounts cannot be activated until the business approves them (Settings → promotions).</p><ResourceView name="promotions" /></>
    : <><p className="notice">The loyalty programme is prepared but disabled. Enrolment and point transactions are blocked.</p><ResourceView name="loyalty-tiers" /><ResourceView name="loyalty-rules" /></>}</Tabs>;
}
export function Seo() {
  const [d] = useLoad<{ issues: { target: string; issue: string; severity: string }[]; content_gaps: { query: string; searches: number }[]; note: string }>('/seo/recommendations');
  return <Tabs tabs={['Recommendations', 'Redirects']}>{(t) => t === 'Redirects' ? <ResourceView name="redirects" /> : <div>
    <div className="panel"><h2>Automated checks</h2>{d?.issues.length === 0 ? <p>No issues found on published content.</p> : <table className="grid"><thead><tr><th>Page</th><th>Issue</th><th>Severity</th></tr></thead>
      <tbody>{d?.issues.map((i, n) => <tr key={n}><td>{i.target}</td><td>{i.issue}</td><td>{fmt(i.severity === 'medium' ? 'pending' : i.severity)}</td></tr>)}</tbody></table>}</div>
    <div className="panel"><h2>Content gaps</h2><Bars label="Searches with no results" items={(d?.content_gaps ?? []).map((g) => ({ key: g.query, value: g.searches }))} /><small>{d?.note}</small></div></div>}</Tabs>;
}

// ------------------------------------------------------------------ analytics & BI
export function Analytics({ session }: { session: Session }) {
  const can = (c: string) => session.capabilities.includes(c);
  const tabs = ['Website', ...(can('bi.operations') ? ['Operations'] : []), ...(can('bi.finance') ? ['Finance'] : []), 'Trends'];
  return <Tabs tabs={tabs}>{(t) => t === 'Website' ? <Web /> : t === 'Operations' ? <Ops /> : t === 'Finance' ? <Finance /> : <Trends />}</Tabs>;
}
function Web() {
  const [days, setDays] = useState(30);
  const [d] = useLoad<Record<string, { key: string; value: number }[]> & { pageviews: { date: string; value: number }[]; visitors: { date: string; value: number }[]; funnel: { step: string; visitors: number }[]; web_vitals_p75: { metric: string; p75: number; samples: number }[]; note: string }>(`/analytics?days=${days}`);
  if (!d) return null;
  return <div><div className="row" style={{ marginBottom: '1rem' }}><label htmlFor="days">Period</label><select id="days" value={days} onChange={(e) => setDays(Number(e.target.value))}>{[7, 30, 90, 365].map((x) => <option key={x} value={x}>{x} days</option>)}</select><small>{d.note}</small></div>
    <div className="panel"><h2>Daily visitors</h2><Line label="Daily visitors" series={d.visitors} /></div>
    <div className="form-grid">
      <div className="panel"><h2>Top pages</h2><Bars label="Top pages" items={d.top_pages} /></div>
      <div className="panel"><h2>Referrers</h2><Bars label="Referrers" items={d.referrers} /></div>
      <div className="panel"><h2>Campaigns</h2><Bars label="Campaigns" items={d.campaigns} /></div>
      <div className="panel"><h2>Products viewed</h2><Bars label="Products" items={d.products} /></div>
      <div className="panel"><h2>Devices</h2><Bars label="Devices" items={d.devices} /></div>
      <div className="panel"><h2>Enquiries by type</h2><Bars label="Enquiries" items={d.enquiries_by_kind} /></div></div>
    <div className="panel"><h2>Journey: view → enquiry</h2><Bars label="Funnel" items={d.funnel.map((f) => ({ key: f.step, value: f.visitors }))} /></div>
    <div className="panel"><h2>Core Web Vitals (real users, p75)</h2><table className="grid"><thead><tr><th>Metric</th><th>p75</th><th>Samples</th><th>Target</th></tr></thead>
      <tbody>{d.web_vitals_p75.map((v) => <tr key={v.metric}><td>{v.metric}</td><td>{v.p75}</td><td>{v.samples}</td><td>{({ LCP: '≤ 2.5 s', INP: '≤ 0.2 s', CLS: '≤ 0.1', TTFB: '≤ 0.8 s' } as Record<string, string>)[v.metric] ?? ''}</td></tr>)}</tbody></table></div></div>;
}
function Ops() {
  const [d] = useLoad<{ source: string; records: Record<string, number>; stock_by_warehouse: { key: string; value: number }[]; stock_by_item: { key: string; value: number }[]; work_orders_by_status: { key: string; value: number }[]; quality_by_status: { key: string; value: number }[]; open_purchase_orders: { key: string; value: number }[] }>('/bi/operations');
  if (!d) return null;
  return <div><p className="notice">Source: {d.source}. Records synced: {Object.entries(d.records).map(([k, v]) => `${k} ${v}`).join(', ')}.</p><div className="form-grid">
    <div className="panel"><h2>Stock by warehouse</h2><Bars label="Stock" items={d.stock_by_warehouse} /></div><div className="panel"><h2>Stock by item</h2><Bars label="Stock by item" items={d.stock_by_item} /></div>
    <div className="panel"><h2>Open purchase orders</h2><Bars label="Purchase orders" items={d.open_purchase_orders} /></div><div className="panel"><h2>Work orders</h2><Bars label="Work orders" items={d.work_orders_by_status} /></div>
    <div className="panel"><h2>Quality inspections</h2><Bars label="Inspections" items={d.quality_by_status} /></div></div></div>;
}
function Finance() {
  const [d, , e] = useLoad<{ source: string; months: { month: string; net: number; tax: number; grand: number; count: number }[]; by_customer: { key: string; value: number }[]; gst_note: string }>('/bi/finance');
  return <div><Err e={e} />{d && <><p className="notice">{d.source}. {d.gst_note}</p><div className="panel"><table className="grid"><caption>Sales by month (actual, base currency)</caption><thead><tr><th>Month</th><th>Invoices</th><th>Net</th><th>Tax</th><th>Total</th></tr></thead>
    <tbody>{d.months.map((m) => <tr key={m.month}><td>{m.month}</td><td>{m.count}</td><td>{m.net}</td><td>{m.tax}</td><td>{m.grand}</td></tr>)}</tbody></table>{d.months.length === 0 && <p>No submitted invoices in ERPNext yet.</p>}</div>
    <div className="panel"><h2>By customer</h2><Bars label="By customer" items={d.by_customer} /></div></>}</div>;
}
function Trends() {
  const [d] = useLoad<{ actual: { date: string; value: number }[]; projection: { method: string; label: string; next_7_days_per_day: number[] } | null; note: string }>('/bi/trends');
  if (!d) return null;
  return <div className="panel"><h2>Website visitors trend</h2><Line label="Actual daily visitors" series={d.actual} /><p><strong>Actual</strong> figures above.</p>
    {d.projection ? <p><span className="pill warn">{d.projection.label}</span> {d.projection.method}: {d.projection.next_7_days_per_day.join(', ')} visitors/day.</p> : null}<p><small>{d.note}</small></p></div>;
}

// ------------------------------------------------------------------ settings
export function Settings() {
  return <Tabs tabs={['Feature switches', 'Commerce', 'Regions', 'Languages', 'Role mapping', 'Pipelines']}>{(t) => t === 'Feature switches' ? <Flags /> : t === 'Commerce' ? <CommerceSettings /> : t === 'Regions' ? <ResourceView name="regions" />
    : t === 'Languages' ? <><p className="notice">Enable a language when its interface text and content have been translated and reviewed.</p><ResourceView name="locales" /></>
    : t === 'Role mapping' ? <><p className="notice">Assign roles to people in ERPNext. This table only maps ERPNext roles to HONEISH capabilities.</p><ResourceView name="role-capabilities" /><Caps /></>
    : <PipelineStages />}</Tabs>;
}
function Caps() {
  const [d] = useLoad<{ items: { key: string; label: string; privileged: boolean }[] }>('/auth/capabilities');
  return <details className="panel"><summary>Capability reference</summary><ul>{d?.items.map((c) => <li key={c.key}><code>{c.key}</code> {c.label}{c.privileged && ' (privileged)'}</li>)}</ul></details>;
}
function Flags() {
  const [d, reload, e] = useLoad<{ items: { key: string; value: Record<string, unknown>; description: string; locked: string[] }[] }>('/settings');
  const [msg, setMsg] = useState('');
  return <div><Err e={e} />{msg && <p className="notice" role="status">{msg}</p>}{d?.items.map((s) => <form key={s.key} className="panel form" onSubmit={async (ev) => {
    ev.preventDefault(); const fd = new FormData(ev.currentTarget); const value: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(s.value)) value[k] = typeof v === 'boolean' ? fd.get(k) === 'on' : typeof v === 'number' ? Number(fd.get(k)) : (fd.get(k) || null);
    try { await put(`/settings/${s.key}`, value); setMsg(`Saved ${s.key}`); reload(); } catch (x) { setMsg((x as Error).message); }
  }}><h3>{s.key}</h3><p style={{ margin: 0, color: 'var(--ink-soft)' }}>{s.description}</p><div className="form-grid">
    {Object.entries(s.value).map(([k, v]) => typeof v === 'boolean'
      ? <label key={k} style={{ display: 'flex', gap: 8 }}><input type="checkbox" name={k} defaultChecked={v} disabled={s.locked.includes(k)} />{k}{s.locked.includes(k) && ' (locked: needs business approval)'}</label>
      : typeof v === 'object' && v !== null ? <div key={k} className="field"><label>{k}</label><code>{JSON.stringify(v)}</code></div>
      : <div key={k} className="field"><label htmlFor={`${s.key}-${k}`}>{k}</label><input id={`${s.key}-${k}`} name={k} defaultValue={v === null ? '' : String(v)} disabled={s.key === 'notifications'} /></div>)}</div>
    {s.key !== 'notifications' && <div><button className="btn ghost">Save {s.key}</button></div>}</form>)}</div>;
}
function PipelineStages() {
  const [b, reload] = useLoad<Board>('/crm/board');
  const [text, setText] = useState('');
  return <div className="panel"><h2>{b?.pipeline?.name} stages</h2><p>One stage per line: <code>Name|won|lost|ERPNext status</code> (outcome optional).</p>
    <textarea aria-label="Stages" rows={9} style={{ width: '100%' }} value={text || (b?.stages.map((s) => `${s.name}|${s.outcome ?? ''}|`).join('\n') ?? '')} onChange={(e) => setText(e.target.value)} />
    <button className="btn" onClick={async () => { try { await put(`/crm/pipelines/${b?.pipeline?.id}/stages`, (text || '').split('\n').filter(Boolean).map((l) => { const [name, outcome, erp] = l.split('|'); return { name: name.trim(), outcome: outcome?.trim() || null, erp_status: erp?.trim() || null }; })); setText(''); reload(); } catch (e) { alert((e as Error).message); } }}>Save stages</button></div>;
}

// ------------------------------------------------------------------ security & sync
export function Security({ session }: { session: Session }) {
  const can = (c: string) => session.capabilities.includes(c);
  return <Tabs tabs={['My account', ...(can('audit.view') ? ['Audit trail', 'Security events'] : []), ...(can('security.manage') ? ['Sessions'] : [])]}>{(t) => t === 'My account' ? <Mfa session={session} />
    : t === 'Audit trail' ? <Audit /> : t === 'Security events' ? <Events /> : <Sessions />}</Tabs>;
}
function Mfa({ session }: { session: Session }) {
  const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null); const [msg, setMsg] = useState('');
  return <div className="panel"><h2>Two-factor authentication</h2><p>Roles from ERPNext: {session.user.erp_roles.join(', ') || (session.user.break_glass ? 'break-glass administrator' : 'none')}. Last role sync {fmt(session.user.roles_synced_at)}.</p>
    {session.user.mfa ? <p className="notice ok">Enabled.</p> : setup ? <form className="form" onSubmit={async (e) => { e.preventDefault(); try { await postA('/auth/mfa/confirm', { secret: setup.secret, otp: new FormData(e.currentTarget).get('otp') }); setMsg('Enabled. It will be required at your next sign-in.'); } catch (x) { setMsg((x as Error).message); } }}>
      <p>Add this key to your authenticator app: <code>{setup.secret}</code></p><p style={{ overflowWrap: 'anywhere' }}><small>{setup.otpauth_uri}</small></p>
      <div className="field"><label htmlFor="otp">6-digit code</label><input id="otp" name="otp" inputMode="numeric" autoComplete="one-time-code" required /></div><div><button className="btn">Confirm</button></div></form>
      : <button className="btn" onClick={async () => setSetup(await postA('/auth/mfa/begin'))}>Enable two-factor authentication</button>}
    {msg && <p role="status">{msg}</p>}</div>;
}
function Audit() {
  const [d] = useLoad<{ items: Row[] }>('/audit'); const [v, check] = useLoad<{ valid: boolean; checked: number; broken_at: number | null }>('/audit/verify');
  return <div><div className={`notice ${v?.valid ? 'ok' : 'bad'}`}>{v ? (v.valid ? `Audit chain intact (${v.checked} entries verified).` : `Audit chain broken at entry ${v.broken_at}. Investigate immediately.`) : 'Verifying…'} <button className="btn ghost" onClick={check}>Re-verify</button></div>
    <div className="panel scroll"><table className="grid"><thead><tr><th>When</th><th>Who</th><th>Action</th><th>Record</th><th>Detail</th></tr></thead>
      <tbody>{d?.items.map((r) => <tr key={String(r.id)}><td>{fmt(r.at)}</td><td>{String(r.actor_label)}</td><td>{fmt(r.action)} {r.severity !== 'info' && fmt(r.severity)}</td><td>{String(r.entity)} {String(r.entity_id ?? '').slice(0, 12)}</td><td>{JSON.stringify(r.detail)}</td></tr>)}</tbody></table></div></div>;
}
function Events() {
  const [d, reload] = useLoad<{ items: Row[]; last_24h: Record<string, number>; suspicious_sources: { fingerprint: string; failures: number }[] }>('/security/events');
  return <div>{d?.suspicious_sources.length ? <p className="notice bad">Suspicious: {d.suspicious_sources.map((s) => `${s.fingerprint}… (${s.failures} failures in the last hour)`).join(', ')}</p> : null}
    <p>Last 24 hours: {Object.entries(d?.last_24h ?? {}).map(([k, v]) => `${k} ${v}`).join(', ') || 'no events'}</p>
    <div className="panel scroll"><table className="grid"><thead><tr><th>When</th><th>Kind</th><th>Severity</th><th>Status</th><th /></tr></thead><tbody>{d?.items.map((e) => <tr key={String(e.id)}><td>{fmt(e.at)}</td><td>{String(e.kind)}</td><td>{fmt(e.severity)}</td><td>{fmt(e.status)}</td>
      <td>{e.status !== 'resolved' && <button className="btn ghost" onClick={async () => { const r = prompt('Resolution note'); if (r !== null) { await postA(`/security/events/${e.id}`, { status: 'resolved', resolution: r }); reload(); } }}>Resolve</button>}</td></tr>)}</tbody></table></div></div>;
}
function Sessions() {
  const [d, reload] = useLoad<{ items: Row[] }>('/auth/sessions');
  return <div className="panel"><table className="grid"><thead><tr><th>User</th><th>Signed in</th><th>Expires</th><th /></tr></thead><tbody>{d?.items.map((s) => <tr key={String(s.id)}><td>{String(s.user)}{s.current ? ' (this session)' : ''}</td><td>{fmt(s.created_at)}</td><td>{fmt(s.expires_at)}</td>
    <td>{!s.current && <button className="btn ghost" onClick={async () => { await postA(`/auth/sessions/${s.id}/revoke`); reload(); }}>Revoke</button>}</td></tr>)}</tbody></table></div>;
}
export function Sync() {
  const [st] = useLoad<{ cursors: Row[]; outbox: Record<string, number>; conflicts_open: number }>('/sync');
  const [ev, reload] = useLoad<{ items: Row[]; conflicts: Row[] }>('/sync/events');
  return <section><div className="topbar"><h1>ERPNext synchronisation</h1></div>
    <p className="notice">The connector runs beside ERPNext and only makes outbound calls. ERPNext owns items, prices, batches, inspections, customers and roles; the website owns presentation, enquiries and CRM stages.</p>
    <div className="cards">{Object.entries(st?.outbox ?? {}).map(([k, v]) => <div className="card" key={k}>Outbox {k}<div className="v">{v}</div></div>)}</div>
    <div className="panel scroll"><h2>Pull cursors</h2><table className="grid"><thead><tr><th>Doctype</th><th>Last modified seen</th><th>Last run</th><th>Status</th><th>Error</th></tr></thead>
      <tbody>{st?.cursors.map((c) => <tr key={String(c.doctype)}><td>{String(c.doctype)}</td><td>{String(c.last_modified ?? '')}</td><td>{fmt(c.last_run_at)}</td><td>{fmt(c.last_status)}</td><td>{String(c.last_error ?? '')}</td></tr>)}</tbody></table></div>
    <div className="panel scroll"><h2>Outbound events</h2><table className="grid"><thead><tr><th>Created</th><th>Topic</th><th>Status</th><th>Attempts</th><th>Last error</th><th /></tr></thead>
      <tbody>{ev?.items.map((e) => <tr key={String(e.id)}><td>{fmt(e.created_at)}</td><td>{String(e.topic)}</td><td>{fmt(e.status)}</td><td>{String(e.attempts)}</td><td>{String(e.last_error ?? '')}</td>
        <td>{['failed', 'dead'].includes(String(e.status)) && <button className="btn ghost" onClick={async () => { await postA(`/sync/events/${e.id}/retry`); reload(); }}>Retry</button>}</td></tr>)}</tbody></table></div>
    <div className="panel scroll"><h2>Conflicts and resolutions</h2><table className="grid"><thead><tr><th>When</th><th>Record</th><th>Field</th><th>Website</th><th>ERPNext</th><th>Resolution</th></tr></thead>
      <tbody>{ev?.conflicts.map((c) => <tr key={String(c.id)}><td>{fmt(c.created_at)}</td><td>{String(c.doctype)} {String(c.name)}</td><td>{String(c.field)}</td><td>{JSON.stringify(c.website_value)}</td><td>{JSON.stringify(c.erp_value)}</td><td>{String(c.resolution)}</td></tr>)}</tbody></table></div></section>;
}
