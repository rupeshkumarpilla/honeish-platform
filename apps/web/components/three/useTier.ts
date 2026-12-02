'use client';
import { useEffect, useState } from 'react';
import { detectTier, prefersReducedMotion, TIERS, webglAvailable, type Tier } from '@/lib/quality';

export function useTier() {
  const [state, setState] = useState<{ ready: boolean; webgl: boolean; tier: Tier; reduced: boolean }>({ ready: false, webgl: true, tier: 'balanced', reduced: false });
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- capability detection must run in the browser
    setState({ ready: true, webgl: webglAvailable(), tier: detectTier(), reduced: prefersReducedMotion() });
  }, []);
  return { ...state, settings: TIERS[state.tier], setTier: (t: Tier) => setState((s) => ({ ...s, tier: t })) };
}

/** True once the element is near the viewport; 3D bundles and models load only then. */
export function useNearViewport(ref: React.RefObject<Element | null>, margin = '300px') {
  const [near, setNear] = useState(false);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === 'undefined') { setNear(true); setVisible(true); return; }
    const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) setNear(true); }, { rootMargin: margin });
    const v = new IntersectionObserver(([e]) => setVisible(e.isIntersecting));
    o.observe(el); v.observe(el);
    return () => { o.disconnect(); v.disconnect(); };
  }, [ref, margin]);
  return { near, visible };
}
