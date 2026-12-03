'use client';
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { AdminError, del, get, patch, postA, type ListResult, type Row } from '@/lib/admin/api';
import { RESOURCES, type Field } from './fields';

export function fmt(v: unknown): ReactNode {
  if (v === null || v === undefined || v === '') return <span style={{ color: '#8A7A68' }}>—</span>;
  if (typeof v === 'boolean') return <span className={`pill ${v ? 'ok' : ''}`}>{v ? 'Yes' : 'No'}</span>;
  if (Array.isArray(v)) return v.join(', ');
  if (typeof v === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(v)) return new Date(v).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
  if (typeof v === 'object') return JSON.stringify(v).slice(0, 80);
  const s = String(v);
  const tone: Record<string, string> = { published: 'ok', approved: 'ok', open: 'ok', synced: 'ok', done: 'ok', new: 'warn', pending: 'warn', in_review: 'warn', failed: 'bad', dead: 'bad', spam: 'bad', rejected: 'bad' };
  return tone[s] ? <span className={`pill ${tone[s]}`}>{s.replace('_', ' ')}</span> : s;
}

function toInput(f: Field, v: unknown): string {
  if (v === null || v === undefined) return '';
  if (f.type === 'json') return JSON.stringify(v, null, 2);
  if (f.type === 'tags') return (v as string[]).join(', ');
  if (f.type === 'datetime') return String(v).slice(0, 16);
  return String(v);
}
function fromInput(f: Field, raw: string | boolean): unknown {
  if (f.type === 'bool') return raw === true;
  const s = String(raw);
  if (f.type === 'tags') return s.split(',').map((x) => x.trim()).filter(Boolean);
  if (f.type === 'json') return s.trim() ? JSON.parse(s) : {};
  if (f.type === 'datetime') return s ? new Date(s).toISOString() : null;
  return s === '' ? null : s;
}

export function RecordForm({ fields, initial, editable, onSave, onCancel, saveLabel = 'Save', extra }: {
  fields: Field[]; initial: Row; editable: string[]; onSave: (data: Row) => Promise<void>; onCancel?: () => void; saveLabel?: string; extra?: ReactNode;
}) {
  const [vals, setVals] = useState<Record<string, string | boolean>>(() => Object.fromEntries(fields.map((f) => [f.key, f.type === 'bool' ? !!initial[f.key] : toInput(f, initial[f.key])])));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const shown = fields.filter((f) => editable.includes(f.key));
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const data: Row = {}; const errs: Record<string, string> = {};
    for (const f of shown) {
      const before = f.type === 'bool' ? !!initial[f.key] : toInput(f, initial[f.key]);
      if (vals[f.key] === before && initial.id) continue;
      if (!initial.id && !initial.code && (vals[f.key] === '' || vals[f.key] === false) && !f.required) continue; // new record: send only what was filled
      try { data[f.key] = fromInput(f, vals[f.key]); } catch { errs[f.key] = 'Invalid JSON'; }
      if (f.required && (data[f.key] === null || data[f.key] === '')) errs[f.key] = 'Required';
    }
    setErrors(errs); if (Object.keys(errs).length) return;
    setBusy(true); setMsg('');
    try { await onSave(data); setMsg('Saved'); }
    catch (err) {
      if (err instanceof AdminError && err.details) setErrors(Object.fromEntries(err.details.map((d) => [d.field, d.message])));
      setMsg(err instanceof Error ? err.message : 'Failed');
    } finally { setBusy(false); }
  }
  return (
    <form className="form" onSubmit={submit}>
      <div className="form-grid">
        {shown.map((f) => {
          const id = `fld-${f.key}`; const wide = ['textarea', 'markdown', 'json'].includes(f.type ?? '');
          return (
            <div className="field" key={f.key} style={wide ? { gridColumn: '1 / -1' } : undefined}>
              {f.type === 'bool' ? (
                <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start', fontWeight: 500 }}>
                  <input id={id} type="checkbox" checked={!!vals[f.key]} onChange={(e) => setVals({ ...vals, [f.key]: e.target.checked })} style={{ width: 18, minHeight: 18, marginTop: 3 }} />{f.label}</label>
              ) : (<>
                <label htmlFor={id}>{f.label}{f.required && ' *'}</label>
                {f.type === 'select' ? <select id={id} value={String(vals[f.key])} onChange={(e) => setVals({ ...vals, [f.key]: e.target.value })}><option value="">—</option>{f.options?.map((o) => <option key={o}>{o}</option>)}</select>
                  : wide ? <textarea id={id} value={String(vals[f.key])} rows={f.type === 'markdown' ? 16 : 6} onChange={(e) => setVals({ ...vals, [f.key]: e.target.value })} />
                  : <input id={id} type={f.type === 'number' ? 'number' : f.type === 'date' ? 'date' : f.type === 'datetime' ? 'datetime-local' : f.type === 'color' ? 'color' : 'text'} step={f.type === 'number' ? 'any' : undefined}
                      value={String(vals[f.key])} onChange={(e) => setVals({ ...vals, [f.key]: e.target.value })} aria-invalid={!!errors[f.key]} />}
              </>)}
              {f.help && <small style={{ color: 'var(--ink-soft)' }}>{f.help}</small>}
              {errors[f.key] && <span className="err" role="alert">{errors[f.key]}</span>}
            </div>
          );
        })}
      </div>
      {extra}
      <div className="row"><button className="btn" disabled={busy}>{busy ? 'Saving…' : saveLabel}</button>{onCancel && <button type="button" className="btn ghost" onClick={onCancel}>Close</button>}
        {msg && <span role="status" style={{ color: msg === 'Saved' ? 'var(--ok)' : 'var(--danger)' }}>{msg}</span>}</div>
    </form>
  );
}

/** Generic list + drawer editor. `actions` renders extra workflow buttons for the open record. */
export function ResourceView({ name, baseFilter, actions, detail, title }: { name: string; baseFilter?: string; title?: string;
  actions?: (row: Row, reload: () => void) => ReactNode; detail?: (row: Row) => ReactNode }) {
  const def = RESOURCES[name];
  const [data, setData] = useState<ListResult | null>(null);
  const [q, setQ] = useState(''); const [filters, setFilters] = useState<Record<string, string>>({});
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<Row | null>(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    const f = [baseFilter, ...Object.entries(filters).filter(([, v]) => v).map(([k, v]) => `${k}:${v}`)].filter(Boolean).join(',');
    try { setData(await get<ListResult>(`/r/${name}?page=${page}&size=50${q ? `&q=${encodeURIComponent(q)}` : ''}${f ? `&f=${encodeURIComponent(f)}` : ''}`)); setError(''); }
    catch (e) { setError((e as Error).message); }
  }, [name, page, q, filters, baseFilter]);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- data fetching
  useEffect(() => { load(); }, [load]);
  const close = () => setOpen(null);
  return (
    <section>
      <div className="topbar"><h1>{title ?? def.title}</h1>
        <div className="row">
          <label className="visually-hidden" htmlFor={`s-${name}`}>Search</label>
          <input id={`s-${name}`} className="field" placeholder="Search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} style={{ minHeight: 36, padding: '0 0.6rem', borderRadius: 8, border: '1px solid var(--line)' }} />
          {def.filters?.map((f) => <select key={f.key} aria-label={f.label} value={filters[f.key] ?? ''} onChange={(e) => { setFilters({ ...filters, [f.key]: e.target.value }); setPage(1); }} style={{ minHeight: 36, borderRadius: 8 }}>
            <option value="">{f.label}: all</option>{f.options?.map((o) => <option key={o}>{o}</option>)}</select>)}
          {data?.can_create && data.can_write && <button className="btn" onClick={() => setOpen({ ...(def.defaults ?? {}) })}>New</button>}
        </div></div>
      {error && <p className="notice bad" role="alert">{error}</p>}
      <div className="panel scroll">
        <table className="grid"><caption className="visually-hidden">{def.title}</caption>
          <thead><tr>{def.columns.map((c) => <th key={c} scope="col">{c.replace(/_/g, ' ')}</th>)}<th><span className="visually-hidden">Open</span></th></tr></thead>
          <tbody>{data?.items.map((r) => <tr key={String(r.id ?? r.code ?? r.key)}>{def.columns.map((c) => <td key={c}>{fmt(r[c])}</td>)}
            <td><button className="btn ghost" onClick={() => setOpen(r)}>Open<span className="visually-hidden"> {String(r[def.columns[0]])}</span></button></td></tr>)}</tbody>
        </table>
        {data && data.items.length === 0 && <p style={{ padding: '1rem' }}>Nothing here yet.</p>}
        {data && data.total > data.size && <div className="row" style={{ marginTop: '0.8rem' }}>
          <button className="btn ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page} of {Math.ceil(data.total / data.size)}</span>
          <button className="btn ghost" disabled={page * data.size >= data.total} onClick={() => setPage(page + 1)}>Next</button></div>}
      </div>
      {open && data && (<>
        <div className="drawer-backdrop" onClick={close} />
        <div className="drawer" role="dialog" aria-modal="true" aria-label={`${def.title} record`} onKeyDown={(e) => e.key === 'Escape' && close()}>
          <div className="topbar"><h2>{open.id || open.code ? String(open[def.columns[0]] ?? 'Record') : `New ${def.title.toLowerCase()}`}</h2><button className="btn ghost" onClick={close} autoFocus>Close</button></div>
          {!!(open.id || open.code) && actions?.(open, async () => { await load(); const fresh = await get<Row>(`/r/${name}/${open.id ?? open.code}`); setOpen(fresh); })}
          {!!(open.id || open.code) && detail?.(open)}
          {data.can_write ? (
            <RecordForm key={String(open.id ?? open.code ?? 'new') + String(open.updated_at ?? '')} fields={def.fields} initial={open} editable={data.editable}
              onSave={async (d) => { const saved = open.id || open.code ? await patch<Row>(`/r/${name}/${open.id ?? open.code}`, d) : await postA<Row>(`/r/${name}`, d); setOpen(saved); await load(); }} />
          ) : <pre style={{ whiteSpace: 'pre-wrap' }}>{JSON.stringify(open, null, 2)}</pre>}
          {data.can_delete && !!(open.id || open.code) && <p style={{ marginTop: '2rem' }}><button className="btn danger" onClick={async () => { if (confirm('Delete this record? This cannot be undone.')) { await del(`/r/${name}/${open.id ?? open.code}`); close(); load(); } }}>Delete</button></p>}
        </div>
      </>)}
    </section>
  );
}
