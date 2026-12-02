'use client';
import { useMemo, useState } from 'react';
import { track } from '@/lib/client';

type Faq = { slug: string; title: string; body?: string; data?: { topic?: string } };
export function FaqSearch({ faqs, t }: { faqs: Faq[]; t: { searchFaq: string; noFaq: string } }) {
  const [q, setQ] = useState('');
  const shown = useMemo(() => { const n = q.trim().toLowerCase(); return n ? faqs.filter((f) => `${f.title} ${f.body}`.toLowerCase().includes(n)) : faqs; }, [q, faqs]);
  return (
    <div>
      <div className="field" style={{ maxWidth: '30rem', marginBottom: '1.5rem' }}><label htmlFor="faq-q">{t.searchFaq}</label>
        <input id="faq-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} onBlur={() => { if (q.trim()) track('search', { query: q.trim().slice(0, 80), results: shown.length, scope: 'faq' }); }} /></div>
      <p role="status" className="visually-hidden">{shown.length}</p>
      {shown.length === 0 ? <p className="muted">{t.noFaq}</p> : (
        <div>{shown.map((f) => <details key={f.slug} style={{ borderTop: '1px solid rgb(107 58 18 / .25)', padding: '0.9rem 0' }}>
          <summary style={{ cursor: 'pointer', fontWeight: 600, minHeight: 32 }}>{f.title}</summary><p style={{ marginTop: '0.6rem' }}>{f.body}</p></details>)}</div>
      )}
    </div>
  );
}
