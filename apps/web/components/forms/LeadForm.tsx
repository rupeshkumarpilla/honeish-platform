'use client';
import Link from 'next/link';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ClientApiError, idempotencyKey, post, track } from '@/lib/client';
import { useEnquiry, type EnquiryLine } from '../site/EnquiryContext';
import type { Messages } from '@/lib/i18n';
import { Txt } from '@/components/site/Txt';
import { STATIC_SITE } from '@/lib/site-mode';
import { StaticNotice } from '@/components/site/StaticNotice';

type Kind = 'contact' | 'quote' | 'b2b';
type Errors = Record<string, string>;

/** Contact, B2B and consolidated-quotation form. Validates client-side (with an error summary that receives focus)
    and server-side; the server's field errors are mapped back onto the inputs. */
function LeadFormLive({ kind, locale, m, withLines = false }: { kind: Kind; locale: string; m: Messages; withLines?: boolean }) {
  const f = m.form;
  const { lines, update, remove, clear } = useEnquiry();
  const [errors, setErrors] = useState<Errors>({});
  const [status, setStatus] = useState<'idle' | 'busy' | 'done' | 'error'>('idle');
  const [message, setMessage] = useState('');
  const started = useRef(0); useEffect(() => { started.current = Date.now(); }, []);
  // Prefill the subject from ?topic= (e.g. "Ask about Ginger" on Flavour Discovery).
  useEffect(() => {
    const x = new URLSearchParams(location.search).get('topic');
    const el = document.getElementById('f-subject') as HTMLInputElement | null;
    if (x && el && !el.value) el.value = x.slice(0, 120);
  }, []);
  const key = useRef(idempotencyKey());
  const summary = useRef<HTMLDivElement>(null);
  const business = kind !== 'contact';

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const v = (k: string) => String(fd.get(k) ?? '').trim();
    const errs: Errors = {};
    if (v('name').length < 2) errs.name = f.tooShort.replace('{n}', '2');
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v('email'))) errs.email = f.invalidEmail;
    if (kind === 'contact' && v('message').length < 10) errs.message = f.tooShort.replace('{n}', '10');
    if (kind === 'quote' && lines.length === 0 && v('message').length < 10) errs.message = f.tooShort.replace('{n}', '10');
    if (!fd.get('consent_contact')) errs.consent_contact = m.common.required;
    setErrors(errs);
    if (Object.keys(errs).length) { requestAnimationFrame(() => summary.current?.focus()); return; }
    setStatus('busy');
    const items = withLines ? lines.map((l: EnquiryLine) => ({ product_slug: l.slug, label: l.name, quantity: l.quantity || 1, unit: l.unit, packaging_preference: l.packaging || null })) : [];
    const requirements: Record<string, string | boolean> = {};
    for (const k of ['volumes', 'frequency', 'markets']) if (v(k)) requirements[k] = v(k);
    if (fd.get('private_label')) requirements.private_label = true;
    const params = new URLSearchParams(location.search);
    const source: Record<string, string> = { page: location.pathname };
    for (const k of ['utm_source', 'utm_medium', 'utm_campaign']) { const x = params.get(k); if (x) source[k] = x; }
    try {
      const res = await post<{ reference: string }>('/enquiries', {
        kind: items.length ? (kind === 'contact' ? 'quote' : kind) : (kind === 'quote' ? 'contact' : kind), name: v('name'), email: v('email'), phone: v('phone') || null,
        company: v('company') || null, business_type: v('business_type') || (kind === 'contact' ? 'individual' : null), country: v('country') || null,
        city: v('city') || null, tax_id: v('tax_id') || null, subject: v('subject') || null, message: v('message'), requirements, items,
        consent_contact: true, consent_marketing: !!fd.get('consent_marketing'), locale, source, website: v('website') || null,
        elapsed_ms: Date.now() - started.current,
      }, { 'Idempotency-Key': key.current });
      setMessage(f.received.replace('{ref}', res.reference));
      setStatus('done');
      track('enquiry_submit', { kind, items: items.length });
      if (withLines) clear();
    } catch (err) {
      const body = err instanceof ClientApiError ? err.body : null;
      if (body?.error.details) {
        const mapped: Errors = {};
        for (const d of body.error.details) mapped[d.field.split('.')[0]] = d.message;
        setErrors(mapped);
        requestAnimationFrame(() => summary.current?.focus());
      }
      setMessage(err instanceof ClientApiError && err.status === 429 ? f.rateLimited : body?.error.message ?? m.common.error);
      setStatus('error');
    }
  }

  if (status === 'done') return <div className="notice success" role="status" tabIndex={-1} ref={(el) => el?.focus()}><p style={{ margin: 0 }}><Txt>{message}</Txt></p></div>;

  const field = (name: string, label: string, props: Record<string, unknown> = {}, opt = false) => (
    <div className="field">
      <label htmlFor={`f-${name}`}>{label}{opt && <span className="hint"> ({m.common.optional})</span>}</label>
      <input id={`f-${name}`} name={name} aria-invalid={!!errors[name]} aria-describedby={errors[name] ? `e-${name}` : undefined} {...props} />
      {errors[name] && <span className="error" id={`e-${name}`}>{errors[name]}</span>}
    </div>
  );

  return (
    <form className="form" noValidate onSubmit={submit}>
      {Object.keys(errors).length > 0 && (
        <div className="notice error error-summary" role="alert" tabIndex={-1} ref={summary}>
          <strong>{f.errorsTitle}</strong>
          <ul>{Object.entries(errors).map(([k, msg]) => <li key={k}><a href={`#f-${k}`}>{(f as Record<string, unknown>)[k === 'consent_contact' ? 'consentContact' : k] as string ?? k}: {msg}</a></li>)}</ul>
        </div>
      )}
      {withLines && (lines.length === 0 ? <p className="notice">{m.enquiry.empty} <Link href={`/${locale}/collection`}><Txt>{m.enquiry.browse}</Txt></Link></p> : (
        <ul className="line-items" aria-label={m.enquiry.title}>
          {lines.map((l) => (
            <li className="line-item" key={l.slug}>
              <div><strong>{l.name}</strong></div>
              <div className="field"><label htmlFor={`q-${l.slug}`}>{m.enquiry.quantity}</label>
                <input id={`q-${l.slug}`} type="number" min={1} max={10000000} inputMode="numeric" value={l.quantity} onChange={(e) => update(l.slug, { quantity: Math.max(1, Number(e.target.value) || 1) })} /></div>
              <div className="field"><label htmlFor={`u-${l.slug}`}>{m.enquiry.unit}</label>
                <select id={`u-${l.slug}`} value={l.unit} onChange={(e) => update(l.slug, { unit: e.target.value as EnquiryLine['unit'] })}>
                  {Object.entries(m.enquiry.units).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
                </select></div>
              <div className="field"><label htmlFor={`p-${l.slug}`}>{m.enquiry.packaging}</label>
                <input id={`p-${l.slug}`} maxLength={200} value={l.packaging ?? ''} onChange={(e) => update(l.slug, { packaging: e.target.value })} /></div>
              <button type="button" className="button secondary" onClick={() => remove(l.slug)}>{m.enquiry.remove}<span className="visually-hidden"> {l.name}</span></button>
            </li>
          ))}
        </ul>
      ))}
      <div className="form-row">
        {field('name', f.name, { autoComplete: 'name', required: true, maxLength: 120 })}
        {field('email', f.email, { type: 'email', autoComplete: 'email', required: true, maxLength: 254 })}
      </div>
      <div className="form-row">
        {field('phone', f.phone, { type: 'tel', autoComplete: 'tel', maxLength: 40 }, true)}
        {business ? field('company', f.company, { autoComplete: 'organization', maxLength: 160 }, true) : field('subject', f.subject, { maxLength: 200 }, true)}
      </div>
      {business && (<>
        <div className="form-row">
          <div className="field"><label htmlFor="f-business_type">{f.businessType}</label>
            <select id="f-business_type" name="business_type" defaultValue={kind === 'b2b' ? 'distributor' : ''}>
              {kind !== 'b2b' && <option value="">—</option>}
              {Object.entries(f.businessTypes).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </select></div>
          {field('country', `${f.country} (ISO code, e.g. IN)`, { maxLength: 2, pattern: '[A-Za-z]{2}', autoComplete: 'country', style: { textTransform: 'uppercase' } }, true)}
        </div>
        <div className="form-row">
          {field('city', f.city, { autoComplete: 'address-level2', maxLength: 120 }, true)}
          {field('tax_id', f.taxId, { maxLength: 40 }, true)}
        </div>
        {kind === 'b2b' && (<>
          <div className="form-row">
            {field('volumes', f.volumes, { maxLength: 200 }, true)}
            {field('frequency', f.frequency, { maxLength: 200 }, true)}
          </div>
          {field('markets', f.markets, { maxLength: 300 }, true)}
          <div className="check"><input id="f-private_label" name="private_label" type="checkbox" /><label htmlFor="f-private_label">{f.privateLabel}</label></div>
        </>)}
      </>)}
      <div className="field">
        <label htmlFor="f-message">{f.message}{kind !== 'contact' && <span className="hint"> ({m.common.optional})</span>}</label>
        <textarea id="f-message" name="message" maxLength={5000} aria-invalid={!!errors.message} aria-describedby={errors.message ? 'e-message' : undefined} />
        {errors.message && <span className="error" id="e-message">{errors.message}</span>}
      </div>
      <div className="hp" aria-hidden="true"><label htmlFor="f-website">{f.honeypot}</label><input id="f-website" name="website" tabIndex={-1} autoComplete="off" /></div>
      <div className="check">
        <input id="f-consent_contact" name="consent_contact" type="checkbox" aria-invalid={!!errors.consent_contact} aria-describedby={errors.consent_contact ? 'e-consent_contact' : undefined} />
        <label htmlFor="f-consent_contact">{f.consentContact} <Link href={`/${locale}/legal/privacy-policy`}><Txt>{f.privacy}</Txt></Link></label>
      </div>
      {errors.consent_contact && <span className="error" id="e-consent_contact">{errors.consent_contact}</span>}
      <div className="check"><input id="f-consent_marketing" name="consent_marketing" type="checkbox" /><label htmlFor="f-consent_marketing">{f.consentMarketing}</label></div>
      {status === 'error' && !Object.keys(errors).length && <p className="notice error" role="alert">{message}</p>}
      <div><button className="button" disabled={status === 'busy'}>{status === 'busy' ? m.common.sending : kind === 'b2b' ? f.submitB2b : kind === 'quote' ? f.submitEnquiry : f.submitContact}</button></div>
    </form>
  );
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function LeadForm(props: Parameters<typeof LeadFormLive>[0]) {
  return STATIC_SITE ? <StaticNotice kind="message" /> : <LeadFormLive {...props} />;
}
