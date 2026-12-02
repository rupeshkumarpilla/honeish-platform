import en from '@/messages/en.json';

/** Locales the code supports. Which ones are live is controlled in the admin (Settings → Locales). */
export const LOCALES = ['en', 'te', 'hi'] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = 'en';
export type Messages = typeof en;

const dictionaries: Record<Locale, () => Promise<Partial<Messages>>> = {
  en: async () => en,
  te: async () => (await import('@/messages/te.json')).default as Partial<Messages>,
  hi: async () => (await import('@/messages/hi.json')).default as Partial<Messages>,
};

export function isLocale(v: string): v is Locale {
  return (LOCALES as readonly string[]).includes(v);
}

/** Missing keys fall back to English so a partial translation never breaks a page. */
export async function getMessages(locale: string): Promise<Messages> {
  const loc = isLocale(locale) ? locale : DEFAULT_LOCALE;
  const partial = await dictionaries[loc]();
  return deepMerge(en, partial) as Messages;
}

function deepMerge(base: unknown, over: unknown): unknown {
  if (over === undefined || over === null) return base;
  if (Array.isArray(base) || Array.isArray(over)) return Array.isArray(over) ? over : base;
  if (typeof base !== 'object' || base === null || typeof over !== 'object') return over;
  const out: Record<string, unknown> = { ...(base as Record<string, unknown>) };
  for (const [k, v] of Object.entries(over)) out[k] = deepMerge((base as Record<string, unknown>)[k], v);
  return out;
}
