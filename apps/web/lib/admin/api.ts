'use client';
/** Admin API client: same-origin, session cookie (HttpOnly, SameSite=Strict) + CSRF header on writes. */
export type Session = { user: { id: string; email: string; name: string; erp_roles: string[]; break_glass: boolean; mfa: boolean; roles_synced_at: string | null };
  capabilities: string[]; privileged: string[]; elevated_until: string | null; csrf_token: string | null };

let csrf: string | null = null;
let reauthHandler: (() => Promise<boolean>) | null = null;
export const setCsrf = (t: string | null) => { csrf = t; };
export const onReauth = (fn: () => Promise<boolean>) => { reauthHandler = fn; };

export class AdminError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: { field: string; message: string }[]) { super(message); }
}

export async function call<T>(method: string, path: string, body?: unknown, retried = false, extra: Record<string, string> = {}): Promise<T> {
  const isForm = typeof FormData !== 'undefined' && body instanceof FormData;
  const headers: Record<string, string> = { ...extra };
  if (method !== 'GET' && csrf) headers['x-csrf-token'] = csrf;
  if (body !== undefined && !isForm) headers['content-type'] = 'application/json';
  const res = await fetch(`/api/v1/admin${path}`, { method, headers, credentials: 'same-origin',
    body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body) });
  if (res.ok) {
    const type = res.headers.get('content-type') ?? '';
    return (type.includes('json') ? await res.json() : await res.blob()) as T;
  }
  const err = await res.json().catch(() => ({ error: { code: 'http_error', message: `HTTP ${res.status}` } }));
  if (err.error?.code === 'reauth_required' && !retried && reauthHandler && (await reauthHandler())) return call<T>(method, path, body, true, extra);
  throw new AdminError(res.status, err.error?.code ?? 'error', err.error?.message ?? 'Request failed', err.error?.details);
}

export const get = <T,>(p: string) => call<T>('GET', p);
export const postA = <T,>(p: string, b?: unknown) => call<T>('POST', p, b ?? {});
export const patch = <T,>(p: string, b: unknown) => call<T>('PATCH', p, b);
export const put = <T,>(p: string, b: unknown) => call<T>('PUT', p, b);
export const del = <T,>(p: string) => call<T>('DELETE', p);
export type Row = Record<string, unknown> & { id?: string };
export type ListResult = { items: Row[]; total: number; page: number; size: number; editable: string[]; can_write: boolean; can_create: boolean; can_delete: boolean };
