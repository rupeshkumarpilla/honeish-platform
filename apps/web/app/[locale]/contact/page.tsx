import type { Metadata } from 'next';
import Link from 'next/link';
import { apiOr, EMPTY_SITE, type Site } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { LeadForm } from '@/components/forms/LeadForm';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: m.contact.title, description: m.contact.lede, alternates: { canonical: `/${locale}/contact` } };
}

export default async function Contact({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params; const m = await getMessages(locale);
  const site = await apiOr<Site>('/site', EMPTY_SITE);
  const c = site.contact;
  const wa = c.whatsapp?.replace(/[^0-9]/g, '');
  return (
    <div className="wrap">
      <header className="page-head"><h1>{m.contact.title}</h1><p className="lede muted">{m.contact.lede}</p></header>
      <div className="split section" style={{ paddingTop: 0 }}>
        <aside>
          <h2 style={{ fontSize: 'var(--step-2)' }}>{m.contact.details}</h2>
          {Object.keys(c).length === 0 ? <p className="muted">{m.contact.detailsPending}</p> : (
            <dl className="spec">
              {c.email && <><dt>{m.form.email}</dt><dd><a href={`mailto:${c.email}`}>{c.email}</a></dd></>}
              {c.phone && <><dt>{m.form.phone}</dt><dd><a href={`tel:${c.phone}`}>{c.phone}</a></dd></>}
              {c.address && <><dt>Address</dt><dd>{c.address}</dd></>}
              {c.hours && <><dt>Hours</dt><dd>{c.hours}</dd></>}
            </dl>
          )}
          {wa && <p><a className="button secondary" href={`https://wa.me/${wa}`} rel="noopener noreferrer">{m.contact.whatsapp}</a></p>}
          <ul><li><Link href={`/${locale}/support`}>{m.nav.support}</Link></li><li><Link href={`/${locale}/b2b`}>{m.nav.b2b}</Link></li></ul>
        </aside>
        <LeadForm kind="contact" locale={locale} m={m} />
      </div>
    </div>
  );
}
