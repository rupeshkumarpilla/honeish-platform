import type { Metadata } from 'next';
import { Suspense } from 'react';
import { LoginForm } from '@/components/shop/Account';

export const metadata: Metadata = { title: 'Sign in', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Sign in</h1></header>
      <Suspense fallback={<p>Loading…</p>}><LoginForm locale={locale} /></Suspense>
    </div>
  );
}
