/** Server-side API access. Public reads are cached briefly (ISR) so pages stay fast and the API stays quiet. */
const BASE = process.env.HONEISH_API_INTERNAL_URL ?? 'http://127.0.0.1:8000';
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'http://localhost:3000').replace(/\/$/, '');

export class ApiNotFound extends Error {}

export async function api<T>(path: string, { revalidate = 60, tags }: { revalidate?: number | false; tags?: string[] } = {}): Promise<T> {
  const res = await fetch(`${BASE}/v1/public${path}`, {
    next: revalidate === false ? undefined : { revalidate, tags },
    cache: revalidate === false ? 'no-store' : undefined,
    headers: { accept: 'application/json' },
  });
  if (res.status === 404) throw new ApiNotFound(path);
  if (!res.ok) throw new Error(`API ${res.status} for ${path}`);
  return (await res.json()) as T;
}

/** Like api() but returns a fallback when the API is unreachable (e.g. during a build without services). */
export async function apiOr<T>(path: string, fallback: T, opts?: Parameters<typeof api>[1]): Promise<T> {
  try {
    return await api<T>(path, opts);
  } catch (e) {
    if (e instanceof ApiNotFound) throw e;
    return fallback;
  }
}

export type Price = { kind: string; region: string; currency: string; amount: string; min_qty: string | null };
export type Product = {
  id: string; slug: string; name: string; summary: string | null; story: string | null;
  seo_title: string | null; seo_description: string | null;
  family: { slug: string; name: string; model_key: string | null; format_note: string | null };
  flavour: { slug: string; name: string; accent: string; approved: boolean };
  size_label: string | null; pack_label: string | null; is_concept: boolean;
  model_url: string | null; image_url: string | null; gallery: string[]; prices: Price[];
  availability: string | null; shop?: { price: string; currency: string; stock: 'in_stock' | 'low_stock' | 'out_of_stock'; max_qty: number } | null;
  related?: { slug: string; flavour: string; family: string; size: string | null; pack: string | null }[];
  public_batches?: number;
};
export type ContentItem = {
  id: string; kind: string; slug: string; locale: string; title: string; excerpt: string | null; tags: string[];
  author: string | null; category: { slug: string; name: string } | null; published_at: string | null;
  updated_at: string | null; cover_url: string | null; seo: Record<string, unknown>; body?: string;
  data?: { sources?: { title: string; url: string }[]; topic?: string };
  alternates?: { locale: string; slug: string }[]; related?: ContentItem[];
};
export type Site = {
  contact: Partial<Record<'email' | 'phone' | 'whatsapp' | 'address' | 'hours' | 'grievance_officer', string>>;
  regions: { code: string; name: string; currency: string; operating: boolean }[];
  locales: { code: string; name: string; dir: string }[];
  banners: { id: string; text: string; href: string | null }[];
};
export type BatchInfo = {
  batch_no: string; product: { slug: string; name: string; is_concept: boolean } | null;
  manufactured_on: string | null; expires_on: string | null; note: string | null;
  reports: { laboratory: string; report_number: string; issued_on: string | null; summary: string | null;
    results: { parameter: string; result: string; unit?: string; method?: string }[]; pdf_url: string | null }[];
  inspections: { type: string | null; status: string | null; date: string | null }[]; trace_path: string;
};
export type Job = { slug: string; title: string; department: string | null; location: string | null;
  employment_type: string | null; closes_on: string | null; description?: string; requirements?: string;
  compensation?: string | null };

export const EMPTY_SITE: Site = { contact: {}, regions: [], locales: [{ code: 'en', name: 'English', dir: 'ltr' }], banners: [] };
