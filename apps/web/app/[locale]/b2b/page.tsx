import type { Metadata } from 'next';
import { getMessages } from '@/lib/i18n';
import { LeadForm } from '@/components/forms/LeadForm';
import { Txt } from '@/components/site/Txt';
import { plain } from '@/lib/tokens';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.b2b.title), description: m.b2b.lede, alternates: { canonical: `/${locale}/b2b` } };
}

export default async function B2B({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params; const m = await getMessages(locale);
  return (
    <>
      <div className="on-dark"><div className="wrap page-head"><h1><Txt>{m.b2b.title}</Txt></h1><p className="lede muted">{m.b2b.lede}</p></div></div>
      <section className="wrap section">
        <dl className="values" style={{ color: 'var(--ink)' }}>{m.b2b.segments.map((s) => <div key={s.name}><dt style={{ color: 'var(--propolis)' }}><Txt>{s.name}</Txt></dt><dd style={{ color: 'var(--ink-soft)' }}>{s.text}</dd></div>)}</dl>
      </section>
      <section className="wrap section split" style={{ paddingTop: 0 }}>
        <div>
          <h2 style={{ fontSize: 'var(--step-3)' }}><Txt>{m.b2b.how}</Txt></h2>
          <ol className="prose">{m.b2b.steps.map((s) => <li key={s}>{s}</li>)}</ol>
          <p className="notice">{m.b2b.termsNote}</p>
        </div>
        <div><h2 style={{ fontSize: 'var(--step-3)' }}>{m.b2b.form}</h2><LeadForm kind="b2b" locale={locale} m={m} withLines /></div>
      </section>
    </>
  );
}
