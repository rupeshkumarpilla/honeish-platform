import type { Metadata } from 'next';
import { Suspense } from 'react';
import { OrderView } from '@/components/shop/Shop';

export const metadata: Metadata = { title: 'Order', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string; number: string }> }) {
  const { locale, number } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Order {number}</h1></header>
      <Suspense fallback={<p>Loading…</p>}><OrderView locale={locale} number={number} /></Suspense>
    </div>
  );
}
