import type { MetadataRoute } from 'next';
import { SITE_URL } from '@/lib/api';

export default function robots(): MetadataRoute.Robots {
  // Non-production environments are never indexed.
  if (process.env.HONEISH_INDEXABLE !== 'true') return { rules: [{ userAgent: '*', disallow: '/' }] };
  return { rules: [{ userAgent: '*', allow: '/', disallow: ['/admin', '/api/', '/en/enquiry', '/en/trace/'] }], sitemap: `${SITE_URL}/sitemap.xml`, host: SITE_URL };
}
