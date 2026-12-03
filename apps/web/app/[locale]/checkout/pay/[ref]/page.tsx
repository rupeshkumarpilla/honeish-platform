import type { Metadata } from 'next';
import { Suspense } from 'react';
import { PaySimulator } from '@/components/shop/Shop';

export const metadata: Metadata = { title: 'Payment', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string; ref: string }> }) {
  const { locale, ref } = await params;
  return (
    <div className="wrap shop-page">
      <Suspense fallback={<p>Loading…</p>}><PaySimulator locale={locale} refId={ref} /></Suspense>
    </div>
  );
}
