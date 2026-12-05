'use client';
/** Demo cart and wishlist for the static GitHub Pages preview (owner request, 2026-12-05). Kept only in this browser
 *  (localStorage); nothing is sent anywhere and no order can be placed. The live site uses the shop API instead. */
import { useSyncExternalStore } from 'react';

export type DemoLine = { slug: string; name: string; price: string; qty: number };
export type DemoSaved = { slug: string; name: string; price: string };
type State = { cart: DemoLine[]; wishlist: DemoSaved[] };

const KEY = 'honeish-demo-cart-v1';
const EVENT = 'honeish-demo-cart';
const EMPTY: State = { cart: [], wishlist: [] };
export const DEMO_MAX_QTY = 20;
let cache: State | null = null;

function read(): State {
  if (cache) return cache;
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? 'null');
    cache = v && Array.isArray(v.cart) && Array.isArray(v.wishlist) ? v : EMPTY;
  } catch { cache = EMPTY; }
  return cache!;
}
function write(next: State) {
  cache = next;
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private window: keep in memory */ }
  window.dispatchEvent(new Event(EVENT));
}
function subscribe(fn: () => void) {
  const onStorage = (e: StorageEvent) => { if (e.key === KEY) { cache = null; fn(); } };
  window.addEventListener(EVENT, fn); window.addEventListener('storage', onStorage);
  return () => { window.removeEventListener(EVENT, fn); window.removeEventListener('storage', onStorage); };
}
/** The demo state; empty during server render and before hydration. */
export const useDemo = () => useSyncExternalStore(subscribe, read, () => EMPTY);

const clamp = (q: number) => Math.max(0, Math.min(DEMO_MAX_QTY, Math.round(q) || 0));
export const demo = {
  add(item: Omit<DemoLine, 'qty'>, qty = 1) {
    const s = read(); const hit = s.cart.find((l) => l.slug === item.slug);
    const cart = hit ? s.cart.map((l) => (l.slug === item.slug ? { ...l, qty: clamp(l.qty + qty) } : l)) : [...s.cart, { ...item, qty: clamp(qty) }];
    write({ ...s, cart });
  },
  setQty(slug: string, qty: number) {
    const s = read(); const q = clamp(qty);
    write({ ...s, cart: q ? s.cart.map((l) => (l.slug === slug ? { ...l, qty: q } : l)) : s.cart.filter((l) => l.slug !== slug) });
  },
  clear() { write({ ...read(), cart: [] }); },
  toggleSaved(item: DemoSaved) {
    const s = read(); const has = s.wishlist.some((w) => w.slug === item.slug);
    write({ ...s, wishlist: has ? s.wishlist.filter((w) => w.slug !== item.slug) : [...s.wishlist, item] });
  },
};
export const demoCount = (s: State) => s.cart.reduce((n, l) => n + l.qty, 0);
export const demoSubtotal = (s: State) => s.cart.reduce((n, l) => n + Number(l.price) * l.qty, 0);
