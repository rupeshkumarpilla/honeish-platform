'use client';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ClientApiError, idempotencyKey, post } from '@/lib/client';
import type { Messages } from '@/lib/i18n';
import { Txt } from '@/components/site/Txt';
import { STATIC_SITE } from '@/lib/site-mode';
import { StaticNotice } from '@/components/site/StaticNotice';

function TicketFormLive({ m, batch }: { m: Messages; batch?: string }) {
  const s = m.support; const f = m.form;
  const [state, setState] = useState<'idle' | 'busy' | 'done' | 'error'>('idle');
  const [msg, setMsg] = useState('');
  const started = useRef(0); useEffect(() => { started.current = Date.now(); }, []); const key = useRef(idempotencyKey());
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const fd = new FormData(e.currentTarget); const v = (k: string) => String(fd.get(k) ?? '').trim();
    setState('busy');
    try {
      const r = await post<{ reference: string; tracking_code: string }>('/tickets', { name: v('name'), email: v('email'), phone: v('phone') || null, category: v('category'),
        subject: v('subject'), message: v('message'), batch_no: v('batch_no') || null, consent_contact: !!fd.get('consent'), website: v('website') || null,
        elapsed_ms: Date.now() - started.current }, { 'Idempotency-Key': key.current });
      setMsg(s.created.replace('{ref}', r.reference).replace('{code}', r.tracking_code ?? '')); setState('done');
    } catch (err) {
      const d = err instanceof ClientApiError ? err.body?.error.details?.map((x) => x.field).join(', ') : '';
      setMsg((err instanceof ClientApiError && err.status === 429 ? f.rateLimited : (err as Error).message) + (d ? ` (${d})` : '')); setState('error');
    }
  }
  if (state === 'done') return <div className="notice success" role="status"><p style={{ margin: 0 }}><Txt>{msg}</Txt></p></div>;
  return (
    <form className="form" onSubmit={submit}>
      <div className="form-row">
        <div className="field"><label htmlFor="t-name">{f.name}</label><input id="t-name" name="name" required minLength={2} maxLength={120} autoComplete="name" /></div>
        <div className="field"><label htmlFor="t-email">{f.email}</label><input id="t-email" name="email" type="email" required autoComplete="email" /></div>
      </div>
      <div className="form-row">
        <div className="field"><label htmlFor="t-cat">{s.category}</label><select id="t-cat" name="category" defaultValue={batch ? 'batch' : 'general'}>{Object.entries(s.categories).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
        <div className="field"><label htmlFor="t-batch">{s.batchNo} <span className="hint">({m.common.optional})</span></label><input id="t-batch" name="batch_no" defaultValue={batch} maxLength={140} /></div>
      </div>
      <div className="field"><label htmlFor="t-subject">{f.subject}</label><input id="t-subject" name="subject" required minLength={3} maxLength={200} /></div>
      <div className="field"><label htmlFor="t-message">{f.message}</label><textarea id="t-message" name="message" required minLength={10} maxLength={5000} /></div>
      <div className="field"><label htmlFor="t-phone">{f.phone} <span className="hint">({m.common.optional})</span></label><input id="t-phone" name="phone" type="tel" maxLength={40} autoComplete="tel" /></div>
      <div className="hp" aria-hidden="true"><label htmlFor="t-website">{f.honeypot}</label><input id="t-website" name="website" tabIndex={-1} autoComplete="off" /></div>
      <div className="check"><input id="t-consent" name="consent" type="checkbox" required /><label htmlFor="t-consent">{f.consentContact}</label></div>
      {state === 'error' && <p className="notice error" role="alert">{msg}</p>}
      <div><button className="button" disabled={state === 'busy'}>{state === 'busy' ? m.common.sending : s.submit}</button></div>
    </form>
  );
}

type Thread = { reference: string; subject: string; status: keyof Messages['support']['status']; messages: { from: string; body: string; at: string }[] };

function TrackFormLive({ m }: { m: Messages }) {
  const s = m.support;
  const [thread, setThread] = useState<Thread | null>(null);
  const [creds, setCreds] = useState({ reference: '', tracking_code: '' });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  async function load(reply?: string) {
    setBusy(true); setErr('');
    try { setThread(await post<Thread>('/tickets/track', { ...creds, reply: reply || null })); }
    catch (e) { setThread(null); setErr(e instanceof ClientApiError && e.status === 404 ? s.notFound : m.common.error); }
    finally { setBusy(false); }
  }
  return (
    <div>
      <form className="form" onSubmit={(e) => { e.preventDefault(); load(); }}>
        <div className="form-row">
          <div className="field"><label htmlFor="tr-ref">{s.reference}</label><input id="tr-ref" required maxLength={20} autoCapitalize="characters" value={creds.reference} onChange={(e) => setCreds({ ...creds, reference: e.target.value })} /></div>
          <div className="field"><label htmlFor="tr-code">{s.trackingCode}</label><input id="tr-code" required maxLength={40} autoComplete="off" value={creds.tracking_code} onChange={(e) => setCreds({ ...creds, tracking_code: e.target.value })} /></div>
        </div>
        <div><button className="button secondary" disabled={busy}><Txt>{s.check}</Txt></button></div>
      </form>
      <div aria-live="polite">
        {err && <p className="notice error" style={{ marginTop: '1rem' }}>{err}</p>}
        {thread && (
          <section className="batch-card" style={{ marginTop: '1.5rem' }} aria-labelledby="thread-h">
            <h3 id="thread-h">{thread.subject}</h3>
            <p><strong>{s.status[thread.status] ?? thread.status}</strong></p>
            <ol style={{ listStyle: 'none', padding: 0, display: 'grid', gap: '0.8rem' }}>{thread.messages.map((x, i) => (
              <li key={i} className="notice" style={{ borderLeftColor: x.from === 'you' ? 'var(--sage)' : 'var(--propolis)' }}>
                <strong>{x.from === 'you' ? s.you : s.team}</strong> <time className="tag" dateTime={x.at}>{new Date(x.at).toLocaleString()}</time>
                <p style={{ whiteSpace: 'pre-wrap', margin: '0.4rem 0 0' }}>{x.body}</p></li>))}</ol>
            {thread.status !== 'closed' && <form className="form" onSubmit={(e) => { e.preventDefault(); const t = (e.currentTarget.elements.namedItem('reply') as HTMLTextAreaElement); load(t.value).then(() => { t.value = ''; }); }}>
              <div className="field"><label htmlFor="tr-reply">{s.reply}</label><textarea id="tr-reply" name="reply" required minLength={2} maxLength={5000} /></div>
              <div><button className="button" disabled={busy}><Txt>{s.sendReply}</Txt></button></div>
            </form>}
          </section>
        )}
      </div>
    </div>
  );
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function TicketForm(props: Parameters<typeof TicketFormLive>[0]) {
  return STATIC_SITE ? <StaticNotice kind="message" /> : <TicketFormLive {...props} />;
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function TrackForm(props: Parameters<typeof TrackFormLive>[0]) {
  return STATIC_SITE ? null : <TrackFormLive {...props} />;
}
