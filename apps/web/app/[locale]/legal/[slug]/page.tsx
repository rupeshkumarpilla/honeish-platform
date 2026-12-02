import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { api, ApiNotFound, type ContentItem } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { Markdown } from '@/components/site/Markdown';

const KNOWN: Record<string, string> = { 'privacy-policy': 'Privacy Notice', 'terms-of-use': 'Terms of Use', 'cookie-notice': 'Cookie and Analytics Notice', 'grievance-redressal': 'Grievance Redressal', disclaimer: 'Product Information' };

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { slug } = await params; return { title: KNOWN[slug] ?? 'Legal' };
}

/** Legal texts are published from the admin after professional review. Until then a holding page is shown. */
export default async function Legal({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params; const m = await getMessages(locale);
  let doc: ContentItem | null = null;
  try { doc = await api<ContentItem>(`/content/legal/${encodeURIComponent(slug)}?locale=${locale}`); }
  catch (e) { if (!(e instanceof ApiNotFound)) throw e; if (!KNOWN[slug]) notFound(); }
  return (
    <div className="wrap">
      <header className="page-head"><h1 style={{ fontSize: 'var(--step-4)' }}>{doc?.title ?? KNOWN[slug]}</h1>
        {doc?.updated_at && <p className="tag">{m.legal.updated} {fmtDate(doc.updated_at, locale)}</p>}</header>
      <div className="prose section" style={{ paddingTop: 0 }}>{doc ? <Markdown>{doc.body ?? ''}</Markdown> : <p className="notice">{m.legal.pending}</p>}</div>
    </div>
  );
}
