import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { api, ApiNotFound, SITE_URL, type ContentItem } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { Markdown } from '@/components/site/Markdown';
import { Txt } from '@/components/site/Txt';

async function load(slug: string, locale: string) {
  try { return await api<ContentItem>(`/content/article/${encodeURIComponent(slug)}?locale=${locale}`); }
  catch (e) { if (e instanceof ApiNotFound) notFound(); throw e; }
}

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { locale, slug } = await params; const a = await load(slug, locale);
  const seo = a.seo as { title?: string; description?: string; noindex?: boolean; canonical?: string };
  return { title: seo.title ?? a.title, description: seo.description ?? a.excerpt ?? undefined, robots: seo.noindex ? { index: false } : undefined,
    alternates: { canonical: seo.canonical ?? `/${locale}/journal/${a.slug}`, languages: Object.fromEntries((a.alternates ?? []).map((x) => [x.locale, `/${x.locale}/journal/${x.slug}`])) },
    openGraph: { type: 'article', publishedTime: a.published_at ?? undefined, images: a.cover_url ? [a.cover_url] : undefined } };
}

export default async function Article({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params; const [a, m] = await Promise.all([load(slug, locale), getMessages(locale)]);
  const ld = { '@context': 'https://schema.org', '@type': 'Article', headline: a.title, datePublished: a.published_at, dateModified: a.updated_at, inLanguage: locale,
    author: { '@type': 'Organization', name: a.author ?? 'HONEISH' }, publisher: { '@type': 'Organization', name: 'HONEISH', logo: { '@type': 'ImageObject', url: `${SITE_URL}/icon.png` } },
    mainEntityOfPage: `${SITE_URL}/${locale}/journal/${a.slug}`, ...(a.cover_url ? { image: `${SITE_URL}${a.cover_url}` } : {}),
    ...(a.data?.sources?.length ? { citation: a.data.sources.map((s) => s.url) } : {}) };
  return (
    <article className="wrap">
      <header className="page-head" style={{ paddingBottom: 'var(--space-4)' }}>
        <p><Link href={`/${locale}/journal${a.category ? `?category=${a.category.slug}` : ''}`}>{a.category?.name ?? m.journal.title}</Link></p>
        <h1 style={{ fontSize: 'var(--step-4)', maxWidth: '20ch' }}>{a.title}</h1>
        {a.excerpt && <p className="lede muted">{a.excerpt}</p>}
        <p className="tag">{m.journal.published} {fmtDate(a.published_at, locale)}{a.author ? `, ${m.journal.by.toLowerCase()} ${a.author}` : ''}</p>
      </header>
      {a.cover_url && <img src={a.cover_url} alt="" style={{ borderRadius: 22, marginBottom: 'var(--space-4)' }} />}
      <div className="prose"><Markdown>{a.body ?? ''}</Markdown>
        {a.data?.sources?.length ? <><h2><Txt>{m.journal.sources}</Txt></h2><ul>{a.data.sources.map((s) => <li key={s.url}><a href={s.url} rel="noopener noreferrer" target="_blank">{s.title}</a></li>)}</ul></> : null}
      </div>
      {a.related && a.related.length > 0 && <section className="section" aria-labelledby="rel"><h2 id="rel" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.journal.related}</Txt></h2>
        <div className="article-list">{a.related.map((r) => <article key={r.id} className="article-card"><h3><Link href={`/${locale}/journal/${r.slug}`}>{r.title}</Link></h3><p className="muted">{r.excerpt}</p></article>)}</div></section>}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld).replace(/</g, '\\u003c') }} />
    </article>
  );
}
