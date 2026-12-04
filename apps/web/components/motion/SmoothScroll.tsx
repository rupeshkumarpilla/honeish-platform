'use client';
import { useEffect } from 'react';
import Lenis from 'lenis';

/** Smooth, weighted wheel scrolling on desktop (Lenis keeps native scroll, so pinned sections, scroll-linked motion
 *  and the browser's scrollbar keep working). Off for touch devices and under reduced motion. */
export function SmoothScroll() {
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches || !matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    const lenis = new Lenis({ lerp: 0.09, wheelMultiplier: 0.9, anchors: true });
    let raf = requestAnimationFrame(function loop(t) { lenis.raf(t); raf = requestAnimationFrame(loop); });
    return () => { cancelAnimationFrame(raf); lenis.destroy(); };
  }, []);
  return null;
}
