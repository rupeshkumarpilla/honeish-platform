import Link from 'next/link';
import { apiOr, type ContentItem } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { HoneyDrip } from '@/components/media/HoneyDrip';
import { Txt } from '@/components/site/Txt';
import { plain } from '@/lib/emoji';

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const m = await getMessages(locale);
  const h = m.home; const [light, flavours, formats, trace, trade] = h.chapters;
  const L = (p: string) => `/${locale}${p}`;
  const articles = await apiOr<{ items: ContentItem[] }>(`/content?kind=article&locale=${locale}&size=3`, { items: [] });
  const ld = { '@context': 'https://schema.org', '@type': 'WebSite', name: 'HONEISH', inLanguage: locale };
  return (
    <>
      <section className="home-hero on-dark" aria-labelledby="hero-title">
        <div className="wrap home-hero-grid">
          <div className="home-hero-copy">
            <h1 id="hero-title" className="hero-title"><Txt>{h.title}</Txt></h1>
            <p className="lede muted">{h.intro}</p>
            <div className="actions">
              <Link className="button" href={L('/collection')}><Txt>{h.exploreCollection}</Txt></Link>
              <Link className="button secondary" href={L('/b2b')}><Txt>{h.quoteCta}</Txt></Link>
            </div>
            <p className="muted hero-note">{m.common.conceptNote}</p>
          </div>
          <div className="home-hero-art">
            <img src="/renders/site/hero-pour.webp" alt={h.heroAlt} width={1500} height={1700} fetchPriority="high" decoding="async" />
          </div>
        </div>
        <HoneyDrip className="honey-drip" />
      </section>

      <section className="wrap section home-band" aria-labelledby="ch-light">
        <h2 id="ch-light"><Txt>{light.title}</Txt></h2>
        <p className="lede">{light.body}</p>
      </section>

      <section className="home-feature reveal" aria-labelledby="ch-flavours">
        <div className="wrap">
          <img className="feature-art" src="/renders/site/lineup-flavours.webp" alt={h.lineupAlt} width={2200} height={1100} loading="lazy" decoding="async" />
          <div className="feature-copy">
            <h2 id="ch-flavours"><Txt>{flavours.title}</Txt></h2>
            <p className="lede">{flavours.body}</p>
            <div className="actions"><Link className="button" href={L('/flavours')}><Txt>{h.flavoursCta}</Txt></Link></div>
          </div>
        </div>
      </section>

      <section className="home-feature reverse reveal" aria-labelledby="ch-formats">
        <div className="wrap">
          <img className="feature-art" src="/renders/site/formats-trio.webp" alt={h.formatsAlt} width={2000} height={1200} loading="lazy" decoding="async" />
          <div className="feature-copy">
            <h2 id="ch-formats"><Txt>{formats.title}</Txt></h2>
            <p className="lede">{formats.body}</p>
            <div className="actions"><Link className="button secondary" href={L('/collection')}><Txt>{h.formatsCta}</Txt></Link></div>
          </div>
        </div>
      </section>

      <section className="on-dark section" aria-label={plain(`${trace.title}. ${trade.title}`)}>
        <div className="wrap split">
          <div className="reveal"><h2><Txt>{trace.title}</Txt></h2><p className="lede muted">{trace.body}</p>
            <div className="actions"><Link className="button" href={L('/lab-reports')}><Txt>{m.nav.labReports}</Txt></Link></div></div>
          <div className="reveal"><h2><Txt>{trade.title}</Txt></h2><p className="lede muted">{trade.body}</p>
            <div className="actions"><Link className="button secondary" href={L('/b2b')}>{m.nav.b2b}</Link></div></div>
        </div>
      </section>

      {articles.items.length > 0 && (
        <section className="section wrap" aria-labelledby="journal-h">
          <h2 id="journal-h"><Txt>{m.journal.title}</Txt></h2>
          <div className="article-list">{articles.items.map((a) => (
            <article className="article-card" key={a.id}><h3><Link href={L(`/journal/${a.slug}`)}>{a.title}</Link></h3>
              <p className="muted">{a.excerpt}</p><p className="tag">{fmtDate(a.published_at, locale)}</p></article>))}</div>
        </section>
      )}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld) }} />
    </>
  );
}
