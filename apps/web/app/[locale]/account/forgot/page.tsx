import type { Metadata } from 'next';
import { Suspense } from 'react';
import { ForgotForm } from '@/components/shop/Account';

export const metadata: Metadata = { title: 'Reset your password', robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return (
    <div className="wrap shop-page">
      <header className="page-head"><h1>Reset your password</h1><p className="lede muted">Enter your email and we will send you a reset link.</p></header>
      <Suspense fallback={<p>Loading…</p>}><ForgotForm locale={locale} /></Suspense>
    </div>
  );
}
