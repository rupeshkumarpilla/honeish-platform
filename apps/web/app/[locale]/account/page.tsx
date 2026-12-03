import type { Metadata } from 'next';
import { Suspense } from 'react';
import { AccountHome } from '@/components/shop/Account';

export const metadata: Metadata = { title: 'Your account', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Your account</h1></header>
      <Suspense fallback={<p>Loading…</p>}><AccountHome locale={locale} /></Suspense>
    </div>
  );
}
