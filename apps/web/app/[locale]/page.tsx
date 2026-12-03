import Link from 'next/link';
import { apiOr, type ContentItem } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { HoneyDrip } from '@/components/media/HoneyDrip';
import { ProductFilm } from '@/components/story/ProductFilm';
import { Txt } from '@/components/site/Txt';

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const m = await getMessages(locale);
  const h = m.home;
  const articles = await apiOr<{ items: ContentItem[] }>(`/content?kind=article&locale=${locale}&size=3`, { items: [] });
  const ld = { '@context': 'https://schema.org', '@type': 'WebSite', name: 'HONEISH', inLanguage: locale };
  return (
    <>
      <div style={{ position: 'relative', zIndex: 2 }}>
        <ProductFilm locale={locale} chapters={h.chapters} t={{ title: h.title, intro: h.intro, exploreCollection: h.exploreCollection, quoteCta: h.quoteCta,
          heroAlt: h.heroAlt, lineupAlt: h.lineupAlt, conceptNote: m.common.conceptNote, flavoursCta: h.flavoursCta, formatsCta: h.formatsCta,
          labReports: m.nav.labReports, b2b: m.nav.b2b, batch: h.batchBadge }} />
        <HoneyDrip className="honey-drip" />
      </div>
      {articles.items.length > 0 && (
        <section className="section wrap" aria-labelledby="journal-h">
          <h2 id="journal-h"><Txt>{m.journal.title}</Txt></h2>
          <div className="article-list">{articles.items.map((a) => (
            <article className="article-card" key={a.id}><h3><Link href={`/${locale}/journal/${a.slug}`}>{a.title}</Link></h3>
              <p className="muted">{a.excerpt}</p><p className="tag">{fmtDate(a.published_at, locale)}</p></article>))}</div>
        </section>
      )}
      <section className="section wrap home-close" aria-label="Next steps">
        <div className="actions" style={{ justifyContent: 'center' }}>
          <Link className="button" href={`/${locale}/collection`}><Txt>{h.exploreCollection}</Txt></Link>
          <Link className="button secondary" href={`/${locale}/enquiry`}><Txt>{m.common.requestQuote}</Txt></Link>
        </div>
      </section>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld) }} />
    </>
  );
}
