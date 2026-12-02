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

/** Starts heavy 3D only when it won't compete with page load: after load + idle on capable devices (`auto`), otherwise on
    the visitor's first interaction. The static render stays visible until then, so nothing is lost visually. */
export function useDeferredStart(auto: boolean, ready: boolean, onInteraction = true) {
  const [started, setStarted] = useState(false);
  useEffect(() => {
    if (!ready || started) return;
    let cancelled = false;
    const go = () => { if (!cancelled) setStarted(true); };
    const events = ['pointerdown', 'keydown', 'wheel', 'touchstart', 'scroll'] as const;
    if (onInteraction) events.forEach((e) => addEventListener(e, go, { once: true, passive: true }));
    let idleId: number | undefined; let timer: ReturnType<typeof setTimeout> | undefined;
    const schedule = () => {
      timer = setTimeout(() => {
        const ric = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
        if (ric) idleId = ric(go, { timeout: 4000 }); else go();
      }, 1200);
    };
    if (auto) { if (document.readyState === 'complete') schedule(); else addEventListener('load', schedule, { once: true }); }
    return () => {
      cancelled = true;
      events.forEach((e) => removeEventListener(e, go));
      removeEventListener('load', schedule);
      if (timer) clearTimeout(timer);
      const cic = (window as Window & { cancelIdleCallback?: (id: number) => void }).cancelIdleCallback;
      if (idleId && cic) cic(idleId);
    };
  }, [auto, ready, started, onInteraction]);
  return { started, start: () => setStarted(true) };
}
