import Link from 'next/link';
import { apiOr, type ContentItem, type Product } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { frameFor, modelFor, renderKey, stillFor, RENDER_KEYS, TURN_FRAMES } from '@/lib/catalogue';
import { Txt } from '@/components/site/Txt';
import { HomeBees } from '@/components/home/HomeBees';
import { FlavourShowcase, type ShowcaseFlavour } from '@/components/home/FlavourShowcase';
import { rv } from '@/lib/renders';
import { MotionFX } from '@/components/motion/MotionFX';
import { SplashScroll } from '@/components/motion/SplashScroll';
import { SpinJar } from '@/components/motion/SpinJar';

const SPLASH = Array.from({ length: 24 }, (_, n) => rv(`/renders/site/splash/splash-${String(n).padStart(2, '0')}.webp`));
const SPINS = new Set(['jar', 'stick-tube']); // formats with 16-angle turntables

const BEES = [
  { src: rv('/renders/site/bee/bee-0.webp'), className: 'hb-0', speed: -0.18, width: 480, height: 320 },
  { src: rv('/renders/site/bee/bee-1.webp'), className: 'hb-1', speed: -0.32, width: 480, height: 369 },
  { src: rv('/renders/site/bee/bee-2.webp'), className: 'hb-2', speed: -0.5, width: 480, height: 305 },
  { src: rv('/renders/site/bee/bee-3.webp'), className: 'hb-3', speed: -0.7, width: 480, height: 397 },
];

/** Direction H (owner's choice, 2026-12-04): stone ground, huge uppercase headline with drifting bees, a full-colour
 *  flavour showcase, the collection on stone tiles, a dark details list and a giant wordmark footer. */
export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const m = await getMessages(locale);
  const h = m.home;
  const [articles, all] = await Promise.all([
    apiOr<{ items: ContentItem[] }>(`/content?kind=article&locale=${locale}&size=3`, { items: [] }),
    apiOr<{ items: Product[] }>(`/products?locale=${locale}`, { items: [] }),
  ]);
  const ch = Object.fromEntries(h.chapters.map((c) => [c.id, c]));
  const L = (p: string) => `/${locale}${p}`;

  // one entry per flavour, in the order the renders exist for
  const seen = new Map<string, Product['flavour']>();
  for (const p of all.items) if (!seen.has(p.flavour.slug)) seen.set(p.flavour.slug, p.flavour);
  const flavours: ShowcaseFlavour[] = [...seen.values()]
    .map((f) => ({ ...f, key: renderKey(f) }))
    .sort((a, b) => RENDER_KEYS.indexOf(a.key as never) - RENDER_KEYS.indexOf(b.key as never))
    .map((f) => ({ slug: f.slug, name: f.name, accent: f.accent, approved: f.approved,
      jar: rv(`/renders/site/jar/jar-${f.key}.webp`), thumb: rv(`/renders/site/jar/jar-${f.key}.webp`),
      spin: Array.from({ length: TURN_FRAMES }, (_, n) => frameFor('jar', f.key, n)) }));

  // four tiles: the first of each format, then a second jar in another flavour
  const picks: Product[] = [];
  for (const p of all.items) if (!picks.some((q) => q.family.slug === p.family.slug)) picks.push(p);
  for (const p of all.items) if (picks.length < 4 && !picks.includes(p) && !picks.some((q) => q.flavour.slug === p.flavour.slug && q.family.slug === p.family.slug)) picks.push(p);

  const ld = { '@context': 'https://schema.org', '@type': 'WebSite', name: 'HONEISH', inLanguage: locale };
  return (
    <>
      <section className="h-hero" aria-labelledby="hero-title" data-scroll>
        <h1 id="hero-title" className="h-display"><Txt>{h.title}</Txt></h1>
        <HomeBees bees={BEES} />
        <img className="h-hero-jar" src={rv("/renders/site/hero-pour.webp")} alt={h.heroAlt} width={1500} height={1700} fetchPriority="high" decoding="async" />
        <div className="wrap h-hero-foot">
          <div><p className="h-lede">{h.intro}</p><p className="h-note">{m.common.conceptNote}</p></div>
          <div className="h-actions">
            <Link className="button" href={L('/collection')}><Txt>{h.exploreCollection}</Txt></Link>
            <Link className="button secondary" href={L('/b2b')}><Txt>{h.quoteCta}</Txt></Link>
          </div>
        </div>
      </section>

      <MotionFX />
      <SplashScroll frames={SPLASH} dipper={rv('/renders/site/story/dipper.webp')} drop={rv('/renders/site/story/drop.webp')}
        lines={{ kicker: h.splash.kicker, drop: h.splash.drop, burst: h.splash.burst, flavours: h.splash.flavours }} />
      <FlavourShowcase locale={locale} flavours={flavours} t={{ title: ch.flavours?.title ?? '', body: ch.flavours?.body ?? '', choose: m.flavours.choose,
        proposed: m.common.proposedFlavour, cta: h.flavoursCta, seeProducts: m.flavours.seeProducts }} />

      {picks.length > 0 && (
        <section className="section wrap h-range" aria-labelledby="range-h">
          <div className="h-range-head" data-reveal><h2 id="range-h"><Txt>{m.collection.title}</Txt></h2>
            <Link className="button secondary" href={L('/collection')}><Txt>{h.formatsCta}</Txt></Link></div>
          <ul className="h-range-grid">
            {picks.slice(0, 4).map((p, i) => (
              <li key={p.slug} className="h-tile" data-reveal style={{ ['--i' as string]: i }}>
                <div className="h-tile-stage">{SPINS.has(modelFor(p))
                  ? <SpinJar frames={Array.from({ length: TURN_FRAMES }, (_, n) => frameFor(modelFor(p), renderKey(p.flavour), n))} auto={false} drag={false} turns={1} />
                  : <img src={stillFor(p)} alt="" width={300} height={300} loading="lazy" decoding="async" />}</div>
                <div className="h-tile-row"><Link href={L(`/collection/${p.slug}`)}>{p.name}</Link>{(() => { const sz = p.size_label ?? p.pack_label; return sz && !p.name.includes(sz) ? <span>{sz}</span> : null; })()}</div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="h-details" aria-labelledby="details-h" data-scroll>
        <div className="wrap h-details-in">
          <img className="h-details-img" src={rv("/renders/site/lineup-flavours.webp")} alt={h.lineupAlt} width={2044} height={539} loading="lazy" decoding="async" />
          <div>
            <h2 id="details-h" className="h-display h-details-title" data-reveal><Txt>{ch.light?.title ?? ''}</Txt></h2>
            <p className="h-details-lede">{ch.light?.body}</p>
            <dl className="h-list">
              {[['formats', L('/collection'), h.formatsCta], ['trace', L('/lab-reports'), m.nav.labReports], ['trade', L('/b2b'), m.nav.b2b]].map(([id, href, cta]) => ch[id] && (
                <div key={id} data-reveal><dt><Txt>{ch[id].title}</Txt></dt><dd><p>{ch[id].body}</p><Link href={href}><Txt>{cta}</Txt></Link></dd></div>
              ))}
            </dl>
          </div>
        </div>
      </section>

      {articles.items.length > 0 && (
        <section className="section wrap" aria-labelledby="journal-h">
          <h2 id="journal-h"><Txt>{m.journal.title}</Txt></h2>
          <div className="article-list">{articles.items.map((a) => (
            <article className="article-card" key={a.id} data-reveal><h3><Link href={`/${locale}/journal/${a.slug}`}>{a.title}</Link></h3>
              <p className="muted">{a.excerpt}</p><p className="tag">{fmtDate(a.published_at, locale)}</p></article>))}</div>
        </section>
      )}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld) }} />
    </>
  );
}
