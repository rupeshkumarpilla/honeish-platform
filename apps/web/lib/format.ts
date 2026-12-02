export function fmtDate(iso: string | null | undefined, locale = 'en'): string {
  if (!iso) return '';
  return new Intl.DateTimeFormat(locale === 'en' ? 'en-IN' : locale, { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' }).format(new Date(iso));
}
export function fmtMoney(amount: string, currency: string, locale = 'en'): string {
  return new Intl.NumberFormat(locale === 'en' ? 'en-IN' : locale, { style: 'currency', currency }).format(Number(amount));
}
export function interpolate(s: string, vars: Record<string, string | number>): string {
  return s.replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? ''));
}
