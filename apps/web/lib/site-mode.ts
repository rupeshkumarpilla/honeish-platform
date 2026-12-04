/** Build mode. The GitHub Pages preview is a static snapshot of the public site (no API behind it): ordering,
 *  accounts and forms are replaced by a short notice. Set by next.config when PAGES_BASE_PATH is given. */
export const STATIC_SITE = process.env.NEXT_PUBLIC_STATIC_SITE === '1';
/** Optional contact address for the static preview (owner to set NEXT_PUBLIC_CONTACT_EMAIL; never invented). */
export const CONTACT_EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL ?? '';
