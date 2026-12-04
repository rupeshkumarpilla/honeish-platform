'use client';
import { useState } from 'react';
import { post } from '@/lib/client';
import { Txt } from '@/components/site/Txt';
import { STATIC_SITE } from '@/lib/site-mode';
import { StaticNotice } from '@/components/site/StaticNotice';

function SubscribeFormLive({ locale, t }: { locale: string; t: { subscribe: string; subscribed: string; email: string; consent: string; error: string } }) {
  const [state, setState] = useState<'idle' | 'busy' | 'done' | 'error'>('idle');
  if (state === 'done') return <p role="status"><Txt>{t.subscribed}</Txt></p>;
  return (
    <form className="form" onSubmit={async (e) => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      setState('busy');
      try { await post('/subscribe', { email: fd.get('email'), consent: fd.get('consent') === 'on', locale }); setState('done'); }
      catch { setState('error'); }
    }}>
      <div className="field"><label htmlFor="sub-email">{t.email}</label><input id="sub-email" name="email" type="email" required autoComplete="email" /></div>
      <div className="check"><input id="sub-consent" name="consent" type="checkbox" required /><label htmlFor="sub-consent">{t.consent}</label></div>
      <div><button className="button secondary" disabled={state === 'busy'}><Txt>{t.subscribe}</Txt></button></div>
      {state === 'error' && <p role="alert">{t.error}</p>}
    </form>
  );
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function SubscribeForm(props: Parameters<typeof SubscribeFormLive>[0]) {
  return STATIC_SITE ? <StaticNotice kind="subscribe" /> : <SubscribeFormLive {...props} />;
}
