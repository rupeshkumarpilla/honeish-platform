import { CONTACT_EMAIL } from '@/lib/site-mode';

/** Shown in place of a form or the buy box on the static GitHub Pages preview, where nothing can be sent. */
const TEXT = {
  order: 'Ordering opens soon. This is a preview of the HONEISH website.',
  message: 'Online messages open soon. This is a preview of the HONEISH website.',
  subscribe: 'Updates by email open soon.',
  lookup: 'Batch lookup opens with the live site.',
};
export function StaticNotice({ kind }: { kind: keyof typeof TEXT }) {
  return (
    <p className="static-note" role="note">
      {TEXT[kind]}{CONTACT_EMAIL && kind !== 'lookup' && <> Write to <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>.</>}
    </p>
  );
}
