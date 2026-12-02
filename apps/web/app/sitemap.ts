import type { MetadataRoute } from 'next';
import { apiOr, SITE_URL } from '@/lib/api';

export const revalidate = 3600;
type SM = { products: { slug: string; updated_at: string }[]; content: { kind: string; slug: string; locale: string; updated_at: string }[]; jobs: { slug: string }[] };

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const d = await apiOr<SM>('/sitemap', { products: [], content: [], jobs: [] });
  const L = 'en';
  const statics = ['', '/story', '/collection', '/flavours', '/lab-reports', '/journal', '/contact', '/b2b', '/careers', '/support'];
  const path: Record<string, string> = { article: 'journal', legal: 'legal', page: 'p', landing: 'l' };
  return [
    ...statics.map((s) => ({ url: `${SITE_URL}/${L}${s}`, changeFrequency: 'weekly' as const, priority: s === '' ? 1 : 0.7 })),
    ...d.products.map((p) => ({ url: `${SITE_URL}/${L}/collection/${p.slug}`, lastModified: p.updated_at, priority: 0.6 })),
    ...d.content.filter((c) => path[c.kind]).map((c) => ({ url: `${SITE_URL}/${c.locale}/${path[c.kind]}/${c.slug}`, lastModified: c.updated_at, priority: 0.5 })),
    ...d.jobs.map((j) => ({ url: `${SITE_URL}/${L}/careers/${j.slug}`, priority: 0.4 })),
  ];
}
