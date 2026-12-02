'use client';
import { usePathname } from 'next/navigation';
import { useEffect } from 'react';
import { track } from '@/lib/client';

/** Pageviews + Core Web Vitals (real-user monitoring) to the first-party endpoint. */
export function Analytics() {
  const pathname = usePathname();
  useEffect(() => { track('pageview'); }, [pathname]);
  useEffect(() => {
    if (typeof PerformanceObserver === 'undefined') return;
    const report = (metric: string, value: number) => track('web_vital', { metric, value: Math.round(value * 1000) / 1000 });
    const observers: PerformanceObserver[] = [];
    const observe = (type: string, cb: (e: PerformanceEntry[]) => void) => {
      try { const o = new PerformanceObserver((l) => cb(l.getEntries())); o.observe({ type, buffered: true }); observers.push(o); } catch { /* unsupported */ }
    };
    let lcp = 0; let cls = 0; let inp = 0;
    observe('largest-contentful-paint', (es) => { lcp = es[es.length - 1].startTime; });
    observe('layout-shift', (es) => { for (const e of es as (PerformanceEntry & { value: number; hadRecentInput: boolean })[]) if (!e.hadRecentInput) cls += e.value; });
    observe('event', (es) => { for (const e of es as (PerformanceEntry & { duration: number })[]) inp = Math.max(inp, e.duration); });
    const nav = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming | undefined;
    const send = () => {
      if (document.visibilityState !== 'hidden') return;
      if (lcp) report('LCP', lcp / 1000);
      report('CLS', cls);
      if (inp) report('INP', inp / 1000);
      if (nav) report('TTFB', nav.responseStart / 1000);
      removeEventListener('visibilitychange', send);
    };
    addEventListener('visibilitychange', send);
    return () => { observers.forEach((o) => o.disconnect()); removeEventListener('visibilitychange', send); };
  }, []);
  return null;
}
