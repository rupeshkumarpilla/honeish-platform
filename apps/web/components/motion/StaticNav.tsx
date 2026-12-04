'use client';
import { useEffect } from 'react';
import { STATIC_SITE } from '@/lib/site-mode';

/** Static GitHub Pages preview: a static host cannot answer the app router's in-page data requests, so internal
 *  links load the next page normally (the page cross-fade comes from the CSS @view-transition). */
export function StaticNav() {
  useEffect(() => {
    if (!STATIC_SITE) return;
    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as Element).closest?.('a[href]') as HTMLAnchorElement | null;
      if (!a || a.target === '_blank' || a.hasAttribute('download') || a.origin !== location.origin) return;
      if (a.pathname === location.pathname && a.hash) return; // in-page anchor
      e.preventDefault(); e.stopPropagation();
      location.assign(a.href);
    };
    document.addEventListener('click', onClick, true);
    return () => document.removeEventListener('click', onClick, true);
  }, []);
  return null;
}
