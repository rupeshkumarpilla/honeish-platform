import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { api, ApiNotFound, type BatchInfo } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { BatchView } from '@/components/lab/BatchView';
import { TrackView } from '@/components/site/TrackView';
import { Txt } from '@/components/site/Txt';

export const metadata: Metadata = { robots: { index: false } };

/** Landing page for the QR code on the batch sticker: mobile-first, one batch, nothing else to load. */
export default async function Trace({ params }: { params: Promise<{ locale: string; token: string }> }) {
  const { locale, token } = await params; const m = await getMessages(locale);
  if (!/^[A-Za-z0-9_-]{6,32}$/.test(token)) notFound();
  let b: BatchInfo;
  try { b = await api<BatchInfo>(`/trace/${token}?locale=${locale}`, { revalidate: 60 }); }
  catch (e) { if (e instanceof ApiNotFound) notFound(); throw e; }
  return (
    <div className="wrap" style={{ paddingTop: 'calc(var(--header-h) + var(--space-3))', paddingBottom: 'var(--space-5)' }}>
      <TrackView name="batch_lookup" props={{ via: 'qr_link' }} />
      <p className="muted">{m.lab.title}</p>
      <BatchView b={b} m={m} locale={locale} headingLevel={1} />
      <p className="muted" style={{ fontSize: 'var(--step--1)', marginTop: '1rem' }}>{m.lab.stickerNote}</p>
      <p><Link href={`/${locale}/support?batch=${encodeURIComponent(b.batch_no)}`}><Txt>{m.support.newRequest}</Txt></Link></p>
    </div>
  );
}
