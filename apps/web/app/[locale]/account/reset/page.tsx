import type { Metadata } from 'next';
import { Suspense } from 'react';
import { ResetForm } from '@/components/shop/Account';

export const metadata: Metadata = { title: 'Choose a new password', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Choose a new password</h1></header>
      <Suspense fallback={<p>Loading…</p>}><ResetForm locale={locale} /></Suspense>
    </div>
  );
}
