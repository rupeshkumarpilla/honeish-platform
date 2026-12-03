'use client';
/** Shop API client: same-origin, HttpOnly session/cart cookies (SameSite=Lax) + a custom header on every call,
 *  which a cross-site form or image cannot send — the CSRF defence for the JSON-only shop API. */
export type ShopError = { status: number; code: string; message: string; details?: unknown };

export async function shop<T>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const res = await fetch(`/api/v1/shop${path}`, {
    method, credentials: 'same-origin', cache: 'no-store',
    headers: { 'x-honeish-shop': '1', ...(body !== undefined ? { 'content-type': 'application/json' } : {}), ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw { status: res.status, code: data?.error?.code ?? 'error', message: data?.error?.message ?? `HTTP ${res.status}`, details: data?.error?.details } as ShopError;
  return data as T;
}
export const isShopError = (e: unknown): e is ShopError => typeof e === 'object' && e !== null && 'code' in e && 'status' in e;
export const errText = (e: unknown, fallback = 'Something went wrong. Please try again.') => (isShopError(e) ? e.message : fallback);

export type Me = { id: string; email: string; name: string; phone: string | null; verified: boolean; kind: 'retail' | 'wholesale'; company: string | null;
  marketing_consent: boolean; preferences: Record<string, unknown> };
export type CartLine = { id: string; slug: string; name: string; flavour: string; flavour_slug: string; format: string; model: string; size: string | null; pack: string | null;
  price: string | null; available: number; quantity: number; line_total: string; problems: string[] };
export type ShipMethod = { code: string; label: string; price: number; free_over: number | null };
export type Cart = { items: CartLine[]; count: number; subtotal: string; discount: string; shipping: string; tax: string; total: string; tax_label: string;
  coupon: string | null; coupon_error: string | null; ok: boolean; shipping_method?: string; shipping_methods: ShipMethod[] };
export type Address = { id: string; label: string | null; name: string; phone: string; line1: string; line2: string | null; city: string; state: string; postal_code: string;
  country: string; is_default: boolean };
export type OrderSummary = { number: string; placed_at: string; status: string; status_label: string; payment_status: string; fulfilment_status: string; total: string; currency: string;
  items: { name: string; quantity: number; unit_price: string; line_total: string }[] };
export type OrderFull = OrderSummary & { subtotal: string; discount: string; shipping: string; tax: string; tax_label: string; refunded: string; coupon: string | null;
  shipping_method: string; address: Record<string, string | null>; invoice_available: boolean; can_cancel: boolean; can_return: boolean;
  shipments: { carrier: string; tracking: string | null; status: string; shipped_at: string | null }[]; timeline: { at: string; kind: string; message: string }[] };
export type Payment = { provider: string; redirect?: string; key_id?: string; razorpay_order_id?: string; amount?: number };

export const inr = (v: string | number | null | undefined) =>
  v === null || v === undefined ? '—' : new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(Number(v));
export const newKey = () => crypto.randomUUID().replace(/-/g, '');
