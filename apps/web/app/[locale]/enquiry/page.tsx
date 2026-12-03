import type { Metadata } from 'next';
import { getMessages } from '@/lib/i18n';
import { LeadForm } from '@/components/forms/LeadForm';
import { Txt } from '@/components/site/Txt';
import { plain } from '@/lib/tokens';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.enquiry.title), robots: { index: false } };
}

export default async function Enquiry({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params; const m = await getMessages(locale);
  return (
    <div className="wrap">
      <header className="page-head"><h1><Txt>{m.enquiry.title}</Txt></h1><p className="lede muted">{m.enquiry.lede}</p></header>
      <section className="section" style={{ paddingTop: 0 }}><LeadForm kind="quote" locale={locale} m={m} withLines /></section>
    </div>
  );
}
