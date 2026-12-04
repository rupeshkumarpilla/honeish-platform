import type { Metadata } from 'next';
import Link from 'next/link';
import { apiOr, type Job } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { ApplicationForm } from '@/components/forms/ApplicationForm';
import { Txt } from '@/components/site/Txt';
import { plain, codeLabel } from '@/lib/tokens';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.careers.title), description: m.careers.lede, alternates: { canonical: `/${locale}/careers` } };
}

export default async function Careers({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params; const m = await getMessages(locale);
  const jobs = await apiOr<{ items: Job[] }>('/jobs', { items: [] });
  return (
    <div className="wrap">
      <header className="page-head"><h1><Txt>{m.careers.title}</Txt></h1><p className="lede muted">{m.careers.lede}</p></header>
      <section aria-labelledby="open"><h2 id="open" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.careers.open}</Txt></h2>
        {jobs.items.length === 0 ? <p className="muted">{m.careers.none}</p> : (
          <ul className="article-list" style={{ listStyle: 'none', padding: 0 }}>{jobs.items.map((j) => (
            <li className="article-card" key={j.slug}><h3><Link href={`/${locale}/careers/${j.slug}`}>{j.title}</Link></h3>
              <dl className="spec">{j.department && <><dt><Txt>{m.careers.department}</Txt></dt><dd>{j.department}</dd></>}{j.location && <><dt><Txt>{m.careers.location}</Txt></dt><dd>{j.location}</dd></>}{j.employment_type && <><dt><Txt>{m.careers.type}</Txt></dt><dd>{codeLabel(j.employment_type)}</dd></>}</dl></li>))}</ul>)}
      </section>
      <section className="section" aria-labelledby="gen"><h2 id="gen" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.careers.general}</Txt></h2><ApplicationForm locale={locale} m={m} /></section>
    </div>
  );
}
