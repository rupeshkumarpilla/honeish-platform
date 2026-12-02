import Link from 'next/link';
import { apiOr, type ContentItem } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { HomeExperience } from '@/components/three/HomeExperience';
import { fmtDate } from '@/lib/format';

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const m = await getMessages(locale);
  const articles = await apiOr<{ items: ContentItem[] }>(`/content?kind=article&locale=${locale}&size=3`, { items: [] });
  const ld = { '@context': 'https://schema.org', '@type': 'WebSite', name: 'HONEISH', inLanguage: locale };
  return (
    <>
      <HomeExperience locale={locale} chapters={m.home.chapters} t={{ ...m.home, conceptNote: m.common.conceptNote }} />
      <section className="section wrap">
        <div className="split">
          <div><h2>{m.nav.labReports}</h2><p className="lede">{m.lab.lede}</p>
            <div className="actions"><Link className="button" href={`/${locale}/lab-reports`}>{m.lab.lookup}</Link></div></div>
          <div><h2>{m.nav.b2b}</h2><p className="lede">{m.b2b.lede}</p>
            <div className="actions"><Link className="button secondary" href={`/${locale}/b2b`}>{m.common.requestQuote}</Link></div></div>
        </div>
      </section>
      {articles.items.length > 0 && (
        <section className="section wrap" aria-labelledby="journal-h">
          <h2 id="journal-h">{m.journal.title}</h2>
          <div className="article-list">{articles.items.map((a) => (
            <article className="article-card" key={a.id}><h3><Link href={`/${locale}/journal/${a.slug}`}>{a.title}</Link></h3>
              <p className="muted">{a.excerpt}</p><p className="tag">{fmtDate(a.published_at, locale)}</p></article>))}</div>
        </section>
      )}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld) }} />
    </>
  );
}
