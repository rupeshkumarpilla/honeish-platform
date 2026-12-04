'use client';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { shop, type Cart, type Me } from '@/lib/shop';
import { STATIC_SITE } from '@/lib/site-mode';

type Ctx = { enabled: boolean; me: Me | null; cartCount: number; ready: boolean; refresh: () => Promise<void>; setCart: (c: Cart) => void; setMe: (m: Me | null) => void };
const ShopCtx = createContext<Ctx>({ enabled: false, me: null, cartCount: 0, ready: false, refresh: async () => {}, setCart: () => {}, setMe: () => {} });

/** Knows whether the shop is switched on, who is signed in and how many items are in the cart. */
export function ShopProvider({ children }: { children: ReactNode }) {
  const [enabled, setEnabled] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [cartCount, setCount] = useState(0);
  const [ready, setReady] = useState(false);
  const refresh = useCallback(async () => {
    if (STATIC_SITE) { setReady(true); return; }
    try {
      const cfg = await shop<{ enabled: boolean }>('GET', '/config');
      setEnabled(cfg.enabled);
      const [m, c] = await Promise.all([shop<{ customer: Me | null }>('GET', '/session').catch(() => ({ customer: null })), shop<Cart>('GET', '/cart').catch(() => null)]);
      setMe(m.customer); setCount(c?.count ?? 0);
    } catch { setEnabled(false); }
    finally { setReady(true); }
  }, []);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- initial session/cart load
  useEffect(() => { refresh(); }, [refresh]);
  const value = useMemo(() => ({ enabled, me, cartCount, ready, refresh, setCart: (c: Cart) => setCount(c.count), setMe }), [enabled, me, cartCount, ready, refresh]);
  return <ShopCtx.Provider value={value}>{children}</ShopCtx.Provider>;
}
export const useShop = () => useContext(ShopCtx);
