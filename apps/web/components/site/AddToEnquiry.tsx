'use client';
import Link from 'next/link';
import { track } from '@/lib/client';
import { useEnquiry } from './EnquiryContext';

export function AddToEnquiry({ slug, name, locale, t }: { slug: string; name: string; locale: string; t: { add: string; added: string; view: string } }) {
  const { add, has } = useEnquiry();
  const inList = has(slug);
  return (
    <div className="actions">
      <button type="button" className="button" aria-pressed={inList} onClick={() => { if (!inList) { add({ slug, name }); track('enquiry_add', { slug }); } }}>
        {inList ? t.added : t.add}
      </button>
      <Link className="button secondary" href={`/${locale}/enquiry`}>{t.view}</Link>
      <span role="status" className="visually-hidden">{inList ? t.added : ''}</span>
    </div>
  );
}
