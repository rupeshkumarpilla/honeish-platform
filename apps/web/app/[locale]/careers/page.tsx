import type { Metadata } from 'next';
import Link from 'next/link';
import { apiOr, type Job } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { ApplicationForm } from '@/components/forms/ApplicationForm';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: m.careers.title, description: m.careers.lede, alternates: { canonical: `/${locale}/careers` } };
}

export default async function Careers({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params; const m = await getMessages(locale);
  const jobs = await apiOr<{ items: Job[] }>('/jobs', { items: [] });
  return (
    <div className="wrap">
      <header className="page-head"><h1>{m.careers.title}</h1><p className="lede muted">{m.careers.lede}</p></header>
      <section aria-labelledby="open"><h2 id="open" style={{ fontSize: 'var(--step-3)' }}>{m.careers.open}</h2>
        {jobs.items.length === 0 ? <p className="muted">{m.careers.none}</p> : (
          <ul className="article-list" style={{ listStyle: 'none', padding: 0 }}>{jobs.items.map((j) => (
            <li className="article-card" key={j.slug}><h3><Link href={`/${locale}/careers/${j.slug}`}>{j.title}</Link></h3>
              <dl className="spec">{j.department && <><dt>{m.careers.department}</dt><dd>{j.department}</dd></>}{j.location && <><dt>{m.careers.location}</dt><dd>{j.location}</dd></>}{j.employment_type && <><dt>{m.careers.type}</dt><dd>{j.employment_type}</dd></>}</dl></li>))}</ul>)}
      </section>
      <section className="section" aria-labelledby="gen"><h2 id="gen" style={{ fontSize: 'var(--step-3)' }}>{m.careers.general}</h2><ApplicationForm locale={locale} m={m} /></section>
    </div>
  );
}
