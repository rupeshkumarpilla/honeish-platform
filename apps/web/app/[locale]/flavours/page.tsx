import type { Metadata } from 'next';
import { apiOr, type Product } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { FlavourExplorer } from '@/components/flavours/FlavourExplorer';
import { Txt } from '@/components/site/Txt';
import { plain } from '@/lib/tokens';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.flavours.title), description: m.flavours.lede, alternates: { canonical: `/${locale}/flavours` } };
}

export default async function Flavours({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params; const m = await getMessages(locale); const t = m.flavours;
  const { items } = await apiOr<{ items: Product[] }>(`/products?locale=${locale}`, { items: [] });
  const flavours = [...new Map(items.map((p) => [p.flavour.slug, { ...p.flavour }])).values()];
  const formatsFor = (slug: string) => [...new Set(items.filter((p) => p.flavour.slug === slug).map((p) => p.family.name))];
  return (
    <div className="wrap">
      <header className="page-head"><h1><Txt>{t.title}</Txt></h1><p className="lede muted">{t.lede}</p><p className="muted" style={{ fontSize: 'var(--step--1)', maxWidth: '60ch' }}>{t.statusNote}</p></header>
      <FlavourExplorer flavours={flavours} locale={locale} t={t} />
      <section className="section" aria-labelledby="cmp">
        <h2 id="cmp" style={{ fontSize: 'var(--step-3)' }}><Txt>{t.compare}</Txt></h2>
        <div className="table-wrap"><table className="data stack">
          <thead><tr><th scope="col">{t.colFlavour}</th><th scope="col">{t.colStatus}</th><th scope="col">{t.colFormats}</th><th scope="col">{t.colDetails}</th></tr></thead>
          <tbody>{flavours.map((f) => (
            <tr key={f.slug}><th scope="row"><span className="swatch" style={{ background: f.accent, display: 'inline-block', marginRight: 8 }} />{f.name}</th>
              <td data-label={plain(t.colStatus)}>{f.approved ? '' : <Txt>{t.status}</Txt>}</td><td data-label={plain(t.colFormats)}>{formatsFor(f.slug).join(', ')}</td><td data-label={plain(t.colDetails)}><Txt>{t.pending}</Txt></td></tr>
          ))}</tbody>
        </table></div>
      </section>
    </div>
  );
}
