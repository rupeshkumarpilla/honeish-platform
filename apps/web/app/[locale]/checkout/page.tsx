import type { Metadata } from 'next';
import { Suspense } from 'react';
import { CheckoutView } from '@/components/shop/Shop';

export const metadata: Metadata = { title: 'Checkout', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Checkout</h1></header>
      <Suspense fallback={<p>Loading…</p>}><CheckoutView locale={locale} /></Suspense>
    </div>
  );
}
