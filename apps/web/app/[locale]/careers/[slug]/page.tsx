import type { Metadata } from 'next';
import { codeLabel } from '@/lib/tokens';
import { notFound } from 'next/navigation';
import { api, ApiNotFound, type Job } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { Markdown } from '@/components/site/Markdown';
import { ApplicationForm } from '@/components/forms/ApplicationForm';
import { Txt } from '@/components/site/Txt';

async function load(slug: string) { try { return await api<Job>(`/jobs/${encodeURIComponent(slug)}`); } catch (e) { if (e instanceof ApiNotFound) notFound(); throw e; } }

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const j = await load((await params).slug); return { title: j.title };
}

export default async function JobPage({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params; const [j, m] = await Promise.all([load(slug), getMessages(locale)]);
  // JobPosting data only from fields the business entered; no invented salary.
  const ld = { '@context': 'https://schema.org', '@type': 'JobPosting', title: j.title, description: j.description, hiringOrganization: { '@type': 'Organization', name: 'HONEISH' },
    ...(j.closes_on ? { validThrough: j.closes_on } : {}), ...(j.employment_type ? { employmentType: j.employment_type } : {}),
    ...(j.location ? { jobLocation: { '@type': 'Place', address: j.location } } : {}) };
  return (
    <div className="wrap">
      <header className="page-head"><h1 style={{ fontSize: 'var(--step-4)' }}>{j.title}</h1>
        <dl className="spec">{j.department && <><dt><Txt>{m.careers.department}</Txt></dt><dd>{j.department}</dd></>}{j.location && <><dt><Txt>{m.careers.location}</Txt></dt><dd>{j.location}</dd></>}
          {j.employment_type && <><dt><Txt>{m.careers.type}</Txt></dt><dd>{codeLabel(j.employment_type)}</dd></>}{j.compensation && <><dt>Compensation</dt><dd>{j.compensation}</dd></>}
          {j.closes_on && <><dt><Txt>{m.careers.closes}</Txt></dt><dd>{fmtDate(j.closes_on, locale)}</dd></>}</dl></header>
      <div className="prose"><Markdown>{j.description ?? ''}</Markdown><Markdown>{j.requirements ?? ''}</Markdown></div>
      <section className="section" aria-labelledby="apply"><h2 id="apply" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.careers.apply}</Txt></h2><ApplicationForm opening={j.slug} locale={locale} m={m} /></section>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld).replace(/</g, '\\u003c') }} />
    </div>
  );
}
