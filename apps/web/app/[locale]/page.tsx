import Link from 'next/link';
import { apiOr, type ContentItem } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { HoneyDrip } from '@/components/media/HoneyDrip';
import { ProductFilm } from '@/components/story/ProductFilm';
import { Develop, WordHighlight } from '@/components/story/Moments';
import { plain } from '@/lib/tokens';
import { Txt } from '@/components/site/Txt';

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const m = await getMessages(locale);
  const h = m.home;
  const articles = await apiOr<{ items: ContentItem[] }>(`/content?kind=article&locale=${locale}&size=3`, { items: [] });
  const ld = { '@context': 'https://schema.org', '@type': 'WebSite', name: 'HONEISH', inLanguage: locale };
  return (
    <>
      {/* Hero (Taste Skill dealt "product": head row, then the product big on the page's own ground). */}
      <section className="snap-hero" aria-labelledby="hero-title">
        <div className="wrap snap-head enter">
          <h1 id="hero-title" className="snap-title">{plain(h.title)}</h1>
          <div className="snap-side">
            <p className="lede">{h.intro}</p>
            <div className="actions">
              <Link className="button" href={`/${locale}/collection?format=snapcard`}><Txt>{h.snapCta}</Txt></Link>
              <Link className="button secondary" href={`/${locale}/b2b`}><Txt>{h.bizCta}</Txt></Link>
            </div>
            <p className="snap-note">{h.heroNote}</p>
          </div>
        </div>
        <div className="wrap snap-stage enter late">
          <picture>
            <source media="(max-width: 899px)" srcSet="/renders/site/snapcard-hero-m.webp" width={748} height={748} />
            <img src="/renders/site/snapcard-hero.webp" srcSet="/renders/site/snapcard-hero-1200.webp 1200w, /renders/site/snapcard-hero.webp 2200w"
              sizes="(min-width: 1360px) 1280px, calc(100vw - 2 * var(--gutter))" alt={h.heroAlt} width={2200} height={975} fetchPriority="high" decoding="async" />
          </picture>
        </div>
      </section>
      <div style={{ position: 'relative', zIndex: 2 }}>
        <ProductFilm locale={locale} chapters={h.chapters} t={{ lineupAlt: h.lineupAlt, flavoursCta: h.flavoursCta, formatsCta: h.formatsCta,
          labReports: m.nav.labReports, b2b: m.nav.b2b, batch: h.batchBadge, snapCta: h.snapCta }} />
        <HoneyDrip className="honey-drip" />
      </div>
      <section className="section wrap statement-section" aria-label="SnapCard in one line">
        <WordHighlight text={h.statement} accent={['bend', 'Honey']} />
      </section>
      <section className="counter-band" aria-labelledby="counter-h">
        <div className="wrap counter-grid">
          <div className="counter-copy">
            <h2 id="counter-h"><Txt>{h.counter.title}</Txt></h2>
            <p className="lede">{h.counter.body}</p>
            <div className="actions"><Link className="button" href={`/${locale}/b2b`}><Txt>{h.counter.cta}</Txt></Link></div>
          </div>
          <Develop src="/renders/site/snapcard-counter.webp" srcSet="/renders/site/snapcard-counter-900.webp 900w, /renders/site/snapcard-counter.webp 992w"
            sizes="(min-width: 900px) 55vw, 100vw" alt={h.counter.alt} width={992} height={1096} />
        </div>
      </section>
      {articles.items.length > 0 && (
        <section className="section wrap" aria-labelledby="journal-h">
          <h2 id="journal-h"><Txt>{m.journal.title}</Txt></h2>
          <div className="article-list">{articles.items.map((a) => (
            <article className="article-card" key={a.id}><h3><Link href={`/${locale}/journal/${a.slug}`}>{a.title}</Link></h3>
              <p className="muted">{a.excerpt}</p><p className="tag">{fmtDate(a.published_at, locale)}</p></article>))}</div>
        </section>
      )}
      <section className="section wrap home-close" aria-labelledby="close-h">
        <h2 id="close-h">{h.close.title}</h2>
        <p className="lede">{h.close.body}</p>
        <div className="actions">
          <Link className="button" href={`/${locale}/collection?format=snapcard`}><Txt>{h.snapCta}</Txt></Link>
          <Link className="button secondary" href={`/${locale}/enquiry`}><Txt>{m.common.requestQuote}</Txt></Link>
        </div>
      </section>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld) }} />
    </>
  );
}
