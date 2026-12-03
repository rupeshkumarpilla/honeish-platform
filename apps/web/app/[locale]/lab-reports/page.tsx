import type { Metadata } from 'next';
import { api, ApiNotFound, apiOr, type BatchInfo } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { BatchLookup } from '@/components/lab/BatchLookup';
import { BatchView } from '@/components/lab/BatchView';
import { Txt } from '@/components/site/Txt';
import { plain } from '@/lib/tokens';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.lab.title), description: m.lab.lede, alternates: { canonical: `/${locale}/lab-reports` } };
}

export default async function LabReports({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ batch?: string; product?: string }> }) {
  const { locale } = await params; const sp = await searchParams; const m = await getMessages(locale);
  let found: BatchInfo | null = null; let missing = false;
  if (sp.batch) {
    try { found = await api<BatchInfo>(`/batches/${encodeURIComponent(sp.batch.slice(0, 140))}?locale=${locale}`, { revalidate: false }); }
    catch (e) { if (e instanceof ApiNotFound) missing = true; else throw e; }
  }
  const list = await apiOr<{ items: BatchInfo[] }>(`/lab-reports${sp.product ? `?product=${encodeURIComponent(sp.product)}` : ''}`, { items: [] }, { revalidate: 120 });
  return (
    <div className="wrap">
      <header className="page-head"><h1><Txt>{m.lab.title}</Txt></h1><p className="lede muted">{m.lab.lede}</p></header>
      <BatchLookup locale={locale} initial={sp.batch} t={m.lab} />
      <div aria-live="polite" style={{ marginTop: 'var(--space-4)' }}>
        {missing && <p className="notice error">{m.lab.notFound}</p>}
        {found && <BatchView b={found} m={m} locale={locale} />}
      </div>
      <section className="section" aria-labelledby="pub">
        <h2 id="pub" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.lab.published}</Txt></h2>
        {list.items.length === 0 ? <p className="muted">{m.lab.nonePublished}</p> : <div style={{ display: 'grid', gap: 'var(--space-3)' }}>{list.items.map((b) => <BatchView key={b.batch_no} b={b} m={m} locale={locale} />)}</div>}
        <p className="muted" style={{ marginTop: 'var(--space-4)', fontSize: 'var(--step--1)', maxWidth: '60ch' }}>{m.lab.stickerNote}</p>
      </section>
    </div>
  );
}
