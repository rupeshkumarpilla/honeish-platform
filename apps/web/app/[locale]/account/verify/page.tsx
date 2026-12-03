import type { Metadata } from 'next';
import { Suspense } from 'react';
import { VerifyEmail } from '@/components/shop/Account';

export const metadata: Metadata = { title: 'Confirm your email', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Confirm your email</h1></header>
      <Suspense fallback={<p>Loading…</p>}><VerifyEmail locale={locale} /></Suspense>
    </div>
  );
}
