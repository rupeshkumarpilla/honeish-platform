import type { Metadata } from 'next';
import { apiOr, EMPTY_SITE, type ContentItem, type Site } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { FaqSearch } from '@/components/forms/FaqSearch';
import { TicketForm, TrackForm } from '@/components/forms/SupportForms';
import { Txt } from '@/components/site/Txt';
import { plain } from '@/lib/tokens';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: plain(m.support.title), description: m.support.lede, alternates: { canonical: `/${locale}/support` } };
}

export default async function Support({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ batch?: string }> }) {
  const { locale } = await params; const { batch } = await searchParams; const m = await getMessages(locale);
  const [faqs, site] = await Promise.all([apiOr<{ items: ContentItem[] }>(`/content?kind=faq&locale=${locale}&size=50`, { items: [] }), apiOr<Site>('/site', EMPTY_SITE)]);
  const ld = { '@context': 'https://schema.org', '@type': 'FAQPage', mainEntity: faqs.items.map((f) => ({ '@type': 'Question', name: f.title, acceptedAnswer: { '@type': 'Answer', text: f.body } })) };
  const wa = site.contact.whatsapp?.replace(/[^0-9]/g, '');
  return (
    <div className="wrap">
      <header className="page-head"><h1><Txt>{m.support.title}</Txt></h1><p className="lede muted">{m.support.lede}</p></header>
      <section aria-labelledby="faq-h" className="split"><h2 id="faq-h" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.support.faq}</Txt></h2><FaqSearch faqs={faqs.items} t={m.support} /></section>
      <section aria-labelledby="new-h" className="section split"><h2 id="new-h" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.support.newRequest}</Txt></h2><TicketForm m={m} batch={batch?.slice(0, 140)} /></section>
      <section aria-labelledby="track-h" className="section split" style={{ paddingTop: 0 }}><h2 id="track-h" style={{ fontSize: 'var(--step-3)' }}><Txt>{m.support.track}</Txt></h2><TrackForm m={m} /></section>
      {(site.contact.email || wa) && <section className="section" style={{ paddingTop: 0 }}><h2 style={{ fontSize: 'var(--step-2)' }}><Txt>{m.support.channels}</Txt></h2>
        <ul>{site.contact.email && <li><a href={`mailto:${site.contact.email}`}>{site.contact.email}</a></li>}{wa && <li><a href={`https://wa.me/${wa}`} rel="noopener noreferrer">{m.contact.whatsapp}</a></li>}</ul></section>}
      {faqs.items.length > 0 && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld).replace(/</g, '\\u003c') }} />}
    </div>
  );
}
