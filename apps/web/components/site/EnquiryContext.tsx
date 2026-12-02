'use client';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

export type EnquiryLine = { slug: string; name: string; quantity: number; unit: 'units' | 'cases' | 'kg' | 'litres'; packaging?: string };
type Ctx = { lines: EnquiryLine[]; add: (l: Omit<EnquiryLine, 'quantity' | 'unit'>) => void; update: (slug: string, patch: Partial<EnquiryLine>) => void; remove: (slug: string) => void; clear: () => void; has: (slug: string) => boolean };
const EnquiryCtx = createContext<Ctx | null>(null);
const KEY = 'honeish_enquiry_v1';

/** The enquiry list lives only in this browser until the visitor submits it (no account, no cookie). */
export function EnquiryProvider({ children }: { children: ReactNode }) {
  const [lines, setLines] = useState<EnquiryLine[]>([]);
  useEffect(() => {
    try {
      const raw = localStorage.getItem(KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- hydrate from browser storage once
      if (raw) setLines(JSON.parse(raw).filter((l: EnquiryLine) => typeof l.slug === 'string').slice(0, 50));
    } catch { /* storage unavailable: list works for this page view only */ }
  }, []);
  const persist = useCallback((next: EnquiryLine[]) => {
    setLines(next);
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* ignore */ }
  }, []);
  const value = useMemo<Ctx>(() => ({
    lines,
    add: (l) => { if (!lines.some((x) => x.slug === l.slug)) persist([...lines, { ...l, quantity: 1, unit: 'units' }]); },
    update: (slug, patch) => persist(lines.map((l) => (l.slug === slug ? { ...l, ...patch } : l))),
    remove: (slug) => persist(lines.filter((l) => l.slug !== slug)),
    clear: () => persist([]),
    has: (slug) => lines.some((l) => l.slug === slug),
  }), [lines, persist]);
  return <EnquiryCtx.Provider value={value}>{children}</EnquiryCtx.Provider>;
}

export function useEnquiry(): Ctx {
  const ctx = useContext(EnquiryCtx);
  if (!ctx) throw new Error('useEnquiry outside EnquiryProvider');
  return ctx;
}
