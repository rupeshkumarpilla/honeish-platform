import type { Metadata } from 'next';
import Link from 'next/link';
import { apiOr, type Product } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { interpolate } from '@/lib/format';
import { MODEL_SCALE, modelFor, stillFor } from '@/lib/catalogue';
import { Txt } from '@/components/site/Txt';
import { Icon } from '@/components/icons/Icon';
import { flavourIcon, FORMAT_ICON, plain } from '@/lib/tokens';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.collection.title), description: m.collection.lede, alternates: { canonical: `/${locale}/collection` } };
}

export default async function Collection({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ flavour?: string; format?: string }> }) {
  const { locale } = await params; const sp = await searchParams; const m = await getMessages(locale);
  const all = await apiOr<{ items: Product[] }>(`/products?locale=${locale}`, { items: [] });
  const flavours = [...new Map(all.items.map((p) => [p.flavour.slug, p.flavour])).values()];
  const families = [...new Map(all.items.map((p) => [p.family.slug, p.family])).values()];
  const items = all.items.filter((p) => (!sp.flavour || p.flavour.slug === sp.flavour) && (!sp.format || p.family.slug === sp.format));
  const href = (k: 'flavour' | 'format', v?: string) => {
    const q = new URLSearchParams({ ...(sp.flavour ? { flavour: sp.flavour } : {}), ...(sp.format ? { format: sp.format } : {}) });
    if (v) q.set(k, v); else q.delete(k);
    const s = q.toString(); return `/${locale}/collection${s ? `?${s}` : ''}`;
  };
  const ld = { '@context': 'https://schema.org', '@type': 'ItemList', itemListElement: items.map((p, i) => ({ '@type': 'ListItem', position: i + 1, url: `/${locale}/collection/${p.slug}`, name: p.name })) };
  return (
    <div className="wrap">
      <header className="page-head"><h1><Txt>{m.collection.title}</Txt></h1><p className="lede muted">{m.collection.lede}</p></header>
      <div className="filters" role="group" aria-label="Filters">
        <div><p id="f-flav" style={{ fontWeight: 600, marginBottom: '0.5rem' }}>{m.collection.filterFlavour}</p>
          <div className="chips" aria-labelledby="f-flav">
            <Link className="chip" href={href('flavour')} aria-current={!sp.flavour ? 'true' : undefined}><Txt>{m.collection.all}</Txt></Link>
            {flavours.map((f) => <Link key={f.slug} className="chip" href={href('flavour', f.slug)} aria-current={sp.flavour === f.slug ? 'true' : undefined}><Icon name={flavourIcon(f)} className="chip-icon" /><Txt>{f.name}</Txt></Link>)}
          </div></div>
        <div><p id="f-fmt" style={{ fontWeight: 600, marginBottom: '0.5rem' }}>{m.collection.filterFormat}</p>
          <div className="chips" aria-labelledby="f-fmt">
            <Link className="chip" href={href('format')} aria-current={!sp.format ? 'true' : undefined}><Txt>{m.collection.all}</Txt></Link>
            {families.map((f) => <Link key={f.slug} className="chip" href={href('format', f.slug)} aria-current={sp.format === f.slug ? 'true' : undefined}><Icon name={FORMAT_ICON[f.slug] ?? 'jar'} className="chip-icon" /><Txt>{f.name}</Txt></Link>)}
          </div></div>
      </div>
      <p role="status" className="muted">{interpolate(m.collection.count, { n: items.length })}</p>
      {items.length === 0 ? <p>{m.collection.empty}</p> : families.filter((f) => items.some((p) => p.family.slug === f.slug)).map((f) => (
        <section className="family-group" key={f.slug} aria-labelledby={`fam-${f.slug}`}>
          <h2 id={`fam-${f.slug}`}><Txt>{f.name}</Txt></h2>
          {f.format_note && <p className="muted">{f.format_note}</p>}
          <ul className="product-grid" style={{ listStyle: 'none', padding: 0 }}>
            {items.filter((p) => p.family.slug === f.slug).map((p) => (
              <li key={p.slug} className="product-tile">
                <div className="stage" style={{ ['--tone' as string]: p.flavour.accent }}>
                  <img src={stillFor(p)} alt="" loading="lazy" decoding="async" width={300} height={300} style={{ width: '82%', transform: `scale(${MODEL_SCALE[modelFor(p)] ?? 1})` }} />
                </div>
                <h3><Link href={`/${locale}/collection/${p.slug}`}>{p.name}</Link></h3>
                <span className="tag">{p.size_label ?? p.pack_label}{!p.flavour.approved && <><br />{m.common.proposedFlavour}</>}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}
      <p className="muted section" style={{ fontSize: 'var(--step--1)' }}>{m.common.conceptNote}</p>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld).replace(/</g, '\\u003c') }} />
    </div>
  );
}
