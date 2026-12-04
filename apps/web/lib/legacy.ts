/** Maps URLs of the previous HONEISH site (GitHub Pages, base path /Website-for-testing-/) to their new homes, so
    existing links and search rankings carry over with permanent redirects. Returns null when the path is not legacy. */
const BASE = '/Website-for-testing-';
const FAMILIES = new Set(['glass-jars', 'honey-sticks']); // portion packs were retired (owner, 2026-12-04): old links fall back to the collection
const SIZE: Record<string, string> = { '250-g': '250-g', '500-g': '500-g', '1-litre': '1-l' };
const SIMPLE: Record<string, string> = {
  '': '', about: 'story', products: 'collection', packaging: 'collection', flavours: 'flavours', journal: 'journal',
  contact: 'contact', 'use-cases': 'b2b', 'case-studies': 'b2b',
};

export function legacyRedirect(pathname: string, locale = 'en'): string | null {
  const hadBase = pathname === BASE || pathname.startsWith(`${BASE}/`);
  const path = hadBase ? pathname.slice(BASE.length) || '/' : pathname;
  const parts = path.split('/').filter(Boolean);
  const L = (p: string) => `/${locale}${p ? `/${p}` : ''}`;
  if (parts[0] === 'login') return '/admin';
  if (parts[0] === 'products' && parts.length >= 2 && FAMILIES.has(parts[1])) {
    if (parts.length === 2) return `${L('collection')}?format=${parts[1]}`;
    const [, family, flavour, size] = parts;
    if (family === 'glass-jars' && size && SIZE[size]) return L(`collection/${flavour}-${family}-${SIZE[size]}`);
    if (family !== 'glass-jars' && !size) return L(`collection/${flavour}-${family}`);
  }
  if (parts[0] === 'products' && hadBase) return L('collection'); // retired formats (e.g. portion packs) land on the collection
  if (parts[0] === 'flavours' && parts.length === 2) return L('flavours');
  if (parts[0] === 'journal' && parts.length === 2) return L(`journal/${parts[1]}`);
  if (parts.length <= 1 && (parts[0] ?? '') in SIMPLE && (hadBase || ['about', 'products', 'packaging', 'use-cases', 'case-studies'].includes(parts[0] ?? '')))
    return L(SIMPLE[parts[0] ?? '']);
  return hadBase ? L('') : null;
}
