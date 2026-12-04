import type { Metadata } from 'next';
import Link from 'next/link';
import { apiOr, type ContentItem } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { Txt } from '@/components/site/Txt';
import { plain } from '@/lib/tokens';
import { STATIC_SITE } from '@/lib/site-mode';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.journal.title), description: m.journal.lede, alternates: { canonical: `/${locale}/journal` } };
}

type SP = { q?: string; category?: string; tag?: string; page?: string };
export default async function Journal({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<SP> }) {
  const { locale } = await params; const sp = await searchParams; const m = await getMessages(locale);
  const page = Math.max(1, Number(sp.page) || 1);
  const q = new URLSearchParams({ kind: 'article', locale, page: String(page), size: '12' });
  if (sp.q) q.set('q', sp.q.slice(0, 100)); if (sp.category) q.set('category', sp.category); if (sp.tag) q.set('tag', sp.tag);
  const [res, cats] = await Promise.all([
    apiOr<{ items: ContentItem[]; total: number }>(`/content?${q}`, { items: [], total: 0 }, { revalidate: sp.q ? false : 60 }),
    apiOr<{ items: { slug: string; name: string }[] }>('/categories', { items: [] }),
  ]);
  const pages = Math.ceil(res.total / 12);
  const link = (patch: Partial<SP>) => { const n = new URLSearchParams(Object.entries({ ...sp, ...patch }).filter(([, v]) => v) as [string, string][]); return `/${locale}/journal${n.size ? `?${n}` : ''}`; };
  return (
    <div className="wrap">
      <header className="page-head"><h1><Txt>{m.journal.title}</Txt></h1><p className="lede muted">{m.journal.lede}</p></header>
      {!STATIC_SITE && <form role="search" action={`/${locale}/journal`} className="filters">
        <div className="field" style={{ minWidth: 'min(100%, 22rem)' }}><label htmlFor="q">{m.journal.search}</label><input id="q" name="q" type="search" defaultValue={sp.q} maxLength={100} /></div>
        {sp.category && <input type="hidden" name="category" value={sp.category} />}
        <button className="button secondary"><Txt>{m.journal.search}</Txt></button>
      </form>}
      {cats.items.length > 0 && <nav aria-label={m.journal.allCategories} className="chips" style={{ marginBottom: 'var(--space-4)' }}>
        <Link className="chip" href={link({ category: undefined, page: undefined })} aria-current={!sp.category ? 'true' : undefined}><Txt>{m.journal.allCategories}</Txt></Link>
        {cats.items.map((c) => <Link key={c.slug} className="chip" href={link({ category: c.slug, page: undefined })} aria-current={sp.category === c.slug ? 'true' : undefined}><Txt>{c.name}</Txt></Link>)}
      </nav>}
      <div aria-live="polite">
        {res.items.length === 0 ? <p className="muted">{sp.q || sp.category ? m.journal.noResults : m.journal.empty}</p> : (
          <div className="article-list section" style={{ paddingTop: 0 }}>{res.items.map((a) => (
            <article className="article-card" key={a.id}>
              {a.category && <p className="tag">{a.category.name}</p>}
              <h2 style={{ fontSize: 'var(--step-2)' }}><Link href={`/${locale}/journal/${a.slug}`}>{a.title}</Link></h2>
              <p className="muted">{a.excerpt}</p><p className="tag">{fmtDate(a.published_at, locale)}</p>
            </article>))}</div>)}
      </div>
      {pages > 1 && <nav aria-label="Pagination" className="chips section">{Array.from({ length: pages }, (_, i) => <Link key={i} className="chip" href={link({ page: String(i + 1) })} aria-current={page === i + 1 ? 'page' : undefined}>{i + 1}</Link>)}</nav>}
    </div>
  );
}
