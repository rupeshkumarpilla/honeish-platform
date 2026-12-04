'use client';
import Link from 'next/link';
import { useState, type FormEvent } from 'react';
import type { Messages } from '@/lib/i18n';
import { Txt } from '@/components/site/Txt';
import { STATIC_SITE } from '@/lib/site-mode';
import { StaticNotice } from '@/components/site/StaticNotice';

const MAX = 5 * 1024 * 1024;

function ApplicationFormLive({ opening, locale, m }: { opening?: string; locale: string; m: Messages }) {
  const f = m.form;
  const [state, setState] = useState<'idle' | 'busy' | 'done' | 'error'>('idle');
  const [msg, setMsg] = useState('');
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget; const fd = new FormData(form);
    const cv = fd.get('cv') as File | null;
    if (!cv || cv.size === 0 || cv.size > MAX || !/\.(pdf|docx)$/i.test(cv.name)) { setMsg(f.cv); setState('error'); (form.elements.namedItem('cv') as HTMLElement)?.focus(); return; }
    fd.set('consent_processing', fd.get('consent_processing') ? 'true' : 'false');
    if (opening) fd.set('opening', opening);
    setState('busy');
    const res = await fetch('/api/v1/public/applications', { method: 'POST', body: fd }).catch(() => null);
    const body = await res?.json().catch(() => null);
    if (res?.ok) { setMsg(f.received.replace('{ref}', body.reference)); setState('done'); }
    else { setMsg(res?.status === 429 ? f.rateLimited : body?.error?.message ?? m.common.error); setState('error'); }
  }
  if (state === 'done') return <p className="notice success" role="status"><Txt>{msg}</Txt></p>;
  return (
    <form className="form" onSubmit={submit} encType="multipart/form-data">
      <div className="form-row">
        <div className="field"><label htmlFor="a-name">{f.name}</label><input id="a-name" name="name" required minLength={2} maxLength={120} autoComplete="name" /></div>
        <div className="field"><label htmlFor="a-email">{f.email}</label><input id="a-email" name="email" type="email" required autoComplete="email" /></div>
      </div>
      <div className="form-row">
        <div className="field"><label htmlFor="a-phone">{f.phone} <span className="hint">({m.common.optional})</span></label><input id="a-phone" name="phone" type="tel" maxLength={40} autoComplete="tel" /></div>
        <div className="field"><label htmlFor="a-location">{f.location} <span className="hint">({m.common.optional})</span></label><input id="a-location" name="location" maxLength={160} /></div>
      </div>
      <div className="field"><label htmlFor="a-cv">{f.cv}</label><input id="a-cv" name="cv" type="file" required accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" /></div>
      <div className="field"><label htmlFor="a-links">{f.links} <span className="hint">({m.common.optional})</span></label><input id="a-links" name="links" maxLength={1000} /></div>
      <div className="field"><label htmlFor="a-cover">{f.coverLetter} <span className="hint">({m.common.optional})</span></label><textarea id="a-cover" name="cover_letter" maxLength={6000} /></div>
      <div className="hp" aria-hidden="true"><label htmlFor="a-website">{f.honeypot}</label><input id="a-website" name="website" tabIndex={-1} autoComplete="off" /></div>
      <div className="check"><input id="a-consent" name="consent_processing" type="checkbox" required /><label htmlFor="a-consent">{f.consentApplication} <Link href={`/${locale}/legal/privacy-policy`}><Txt>{f.privacy}</Txt></Link></label></div>
      {state === 'error' && <p className="notice error" role="alert">{msg}</p>}
      <div><button className="button" disabled={state === 'busy'}>{state === 'busy' ? m.common.sending : f.submitApplication}</button></div>
    </form>
  );
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function ApplicationForm(props: Parameters<typeof ApplicationFormLive>[0]) {
  return STATIC_SITE ? <StaticNotice kind="message" /> : <ApplicationFormLive {...props} />;
}
