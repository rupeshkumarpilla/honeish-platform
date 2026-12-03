import type { Metadata } from 'next';
import { Suspense } from 'react';
import { RegisterForm } from '@/components/shop/Account';

export const metadata: Metadata = { title: 'Create an account', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Create an account</h1><p className="lede muted">Track orders, save addresses and keep a wishlist.</p></header>
      <Suspense fallback={<p>Loading…</p>}><RegisterForm locale={locale} /></Suspense>
    </div>
  );
}
