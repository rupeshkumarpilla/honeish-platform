'use client';
import Link from 'next/link';
import { track } from '@/lib/client';
import { useEnquiry } from './EnquiryContext';
import { plain } from '@/lib/tokens';
import { Txt } from '@/components/site/Txt';
import { STATIC_SITE } from '@/lib/site-mode';

function AddToEnquiryLive({ slug, name, locale, t }: { slug: string; name: string; locale: string; t: { add: string; added: string; view: string } }) {
  const { add, has } = useEnquiry();
  const inList = has(slug);
  return (
    <div className="actions">
      <button type="button" className="button" aria-pressed={inList} onClick={() => { if (!inList) { add({ slug, name }); track('enquiry_add', { slug }); } }}>
        <Txt>{inList ? t.added : t.add}</Txt>
      </button>
      <Link className="button secondary" href={`/${locale}/enquiry`}><Txt>{t.view}</Txt></Link>
      <span role="status" className="visually-hidden">{inList ? plain(t.added) : ''}</span>
    </div>
  );
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function AddToEnquiry(props: Parameters<typeof AddToEnquiryLive>[0]) {
  return STATIC_SITE ? null : <AddToEnquiryLive {...props} />;
}
