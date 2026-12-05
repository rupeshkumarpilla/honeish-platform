import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { api, ApiNotFound, SITE_URL, type Product } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtMoney, interpolate } from '@/lib/format';
import { modelFor, renderKey, SIZE_SCALE, stillFor } from '@/lib/catalogue';
import { Turntable } from '@/components/media/Turntable';
import { AddToEnquiry } from '@/components/site/AddToEnquiry';
import { AddToCart } from '@/components/shop/Shop';
import { WishlistButton } from '@/components/shop/Account';
import { TrackView } from '@/components/site/TrackView';
import { Txt } from '@/components/site/Txt';

async function load(slug: string, locale: string): Promise<Product> {
  try { return await api<Product>(`/products/${encodeURIComponent(slug)}?locale=${locale}`); }
  catch (e) { if (e instanceof ApiNotFound) notFound(); throw e; }
}

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { locale, slug } = await params; const p = await load(slug, locale);
  return { title: p.seo_title?.replace(/ \| HONEISH$/, '') ?? p.name, description: p.seo_description ?? p.summary ?? undefined,
    alternates: { canonical: `/${locale}/collection/${p.slug}` }, openGraph: { images: [stillFor(p)] } };
}

export default async function ProductPage({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params;
  const [p, m] = await Promise.all([load(slug, locale), getMessages(locale)]);
  const c = m.collection;
  // Structured data describes only what is confirmed: no offers unless an approved price exists, never reviews.
  const ld: Record<string, unknown> = { '@context': 'https://schema.org', '@type': 'Product', name: p.name, brand: { '@type': 'Brand', name: 'HONEISH' },
    image: `${SITE_URL}${stillFor(p)}`, description: p.summary ?? undefined, url: `${SITE_URL}/${locale}/collection/${p.slug}` };
  const retail = p.prices.find((x) => x.kind === 'retail');
  if (retail) ld.offers = { '@type': 'Offer', price: retail.amount, priceCurrency: retail.currency, availability: 'https://schema.org/InStoreOnly' };
  return (
    <>
      <TrackView name="product_view" props={{ slug: p.slug }} />
      <div className="wrap product-hero">
        <Turntable model={modelFor(p)} flavour={renderKey(p.flavour)} scale={SIZE_SCALE[p.size_label ?? ''] ?? 1} tone={p.flavour.accent}
          label={c.viewerLabel.replace('{name}', p.name)} t={{ turntable: c.turntable, turnLeft: c.turnLeft, turnRight: c.turnRight, concept: m.common.concept }} />
        <div>
          <p><Link href={`/${locale}/collection?format=${p.family.slug}`}>{p.family.name}</Link></p>
          <h1 style={{ fontSize: 'var(--step-4)' }}>{p.name}</h1>
          {p.summary && <p className="lede">{p.summary}</p>}
          <dl className="spec">
            <dt><Txt>{c.format}</Txt></dt><dd>{p.family.format_note ?? p.family.name}</dd>
            {p.size_label && <><dt><Txt>{c.size}</Txt></dt><dd>{p.size_label}</dd></>}
            {p.pack_label && <><dt><Txt>{c.pack}</Txt></dt><dd>{p.pack_label}</dd></>}
            <dt><Txt>{m.collection.filterFlavour}</Txt></dt><dd>{p.flavour.name}{!p.flavour.approved && ` (${m.common.proposedFlavour.toLowerCase()})`}</dd>
            {!p.shop && <><dt><Txt>{c.price}</Txt></dt><dd>{p.prices.length ? p.prices.map((x) => <span key={x.kind + x.region}>{fmtMoney(x.amount, x.currency, locale)} ({x.kind}{x.min_qty ? `, min ${x.min_qty}` : ''})<br /></span>) : c.priceHidden}</dd></>}
            {p.availability && <><dt><Txt>{c.availability}</Txt></dt><dd>{p.availability === 'in_stock' ? 'In stock' : 'Currently unavailable'}</dd></>}
          </dl>
          {p.shop && <AddToCart slug={p.slug} name={p.name} price={p.shop.price} stock={p.shop.stock} maxQty={p.shop.max_qty} locale={locale} />}
          {p.shop && <WishlistButton slug={p.slug} name={p.name} price={p.shop.price} locale={locale} />}
          <AddToEnquiry slug={p.slug} name={p.name} locale={locale} t={{ add: m.common.addToEnquiry, added: m.common.inEnquiry, view: m.nav.enquiry }} />
          {!!p.public_batches && <p style={{ marginTop: '1rem' }}><Link href={`/${locale}/lab-reports?product=${p.slug}`}>{interpolate(c.batchesPublished, { n: p.public_batches })}</Link></p>}
        </div>
      </div>
      <section className="wrap section split">
        <div><h2 style={{ fontSize: 'var(--step-3)' }}><Txt>{c.pending}</Txt></h2></div>
        <div>
          <ul className="prose">{c.pendingItems.map((x) => <li key={x}>{x}</li>)}</ul>
          <p className="muted">{m.common.conceptNote}</p>
        </div>
      </section>
      {p.related && p.related.length > 0 && (
        <section className="wrap section" aria-labelledby="rel"><h2 id="rel" style={{ fontSize: 'var(--step-3)' }}><Txt>{c.related}</Txt></h2>
          <ul className="chips" style={{ listStyle: 'none', padding: 0 }}>{p.related.map((r) => <li key={r.slug}><Link className="chip" href={`/${locale}/collection/${r.slug}`}>{r.flavour} {r.family}{r.size ? `, ${r.size}` : ''}</Link></li>)}</ul>
        </section>
      )}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld).replace(/</g, '\\u003c') }} />
    </>
  );
}
