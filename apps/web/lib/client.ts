/** Browser-side API calls (same origin via the Next proxy). */
export type ApiErrorBody = { error: { code: string; message: string; details?: { field: string; message: string }[] } };

export class ClientApiError extends Error {
  constructor(public status: number, public body: ApiErrorBody | null) { super(body?.error.message ?? `HTTP ${status}`); }
}

export async function post<T>(path: string, body: unknown, headers: Record<string, string> = {}): Promise<T> {
  const res = await fetch(`/api/v1/public${path}`, { method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body) });
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ClientApiError(res.status, data);
  return data as T;
}

export function idempotencyKey(): string {
  return crypto.randomUUID().replace(/-/g, '');
}

/** Cookie-less first-party analytics; skipped entirely when the browser asks not to be tracked. */
type EventName = 'pageview' | 'product_view' | 'enquiry_add' | 'enquiry_submit' | 'batch_lookup' | 'model_interact' | 'search' | 'web_vital' | 'outbound' | 'download' | 'empty_state_click';
const queue: unknown[] = [];
let timer: ReturnType<typeof setTimeout> | null = null;
export function track(name: EventName, props: Record<string, string | number | boolean> = {}) {
  if (typeof window === 'undefined') return;
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean };
  if (nav.doNotTrack === '1' || nav.globalPrivacyControl) return;
  const params = new URLSearchParams(location.search);
  const utm: Record<string, string> = {};
  for (const k of ['source', 'medium', 'campaign', 'term', 'content']) { const v = params.get(`utm_${k}`); if (v) utm[k] = v; }
  queue.push({ name, path: location.pathname, referrer: document.referrer || null, utm, props, locale: document.documentElement.lang });
  if (!timer) timer = setTimeout(flush, 1500);
}
function flush() {
  timer = null;
  const events = queue.splice(0, 20);
  if (!events.length || process.env.NEXT_PUBLIC_STATIC_SITE === '1') return; // static preview: no API to send to
  const body = JSON.stringify({ events });
  if (!navigator.sendBeacon?.('/api/v1/public/events', new Blob([body], { type: 'application/json' }))) {
    fetch('/api/v1/public/events', { method: 'POST', body, headers: { 'content-type': 'application/json' }, keepalive: true }).catch(() => {});
  }
}
if (typeof window !== 'undefined') addEventListener('pagehide', flush);
