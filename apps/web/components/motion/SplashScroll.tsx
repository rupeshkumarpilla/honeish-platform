'use client';
import { useEffect, useRef, useState } from 'react';

/** "One drop" — the pinned scroll story between the hero and the flavours (owner: use the models with logic, 2026-12-04).
 *  The stage stays pinned while its section scrolls past:
 *    0.00–0.28  a drop swells at the tip of the honey dipper      ("One drop.")
 *    0.28–0.48  it lets go and falls, stretching
 *    0.48–0.73  where it lands, the owner's splash bursts up       ("One splash.")
 *    0.48–1.00  the splash turns a full circle in 3D (24 angles)   ("Five flavours." → the flavour showcase follows)
 *  Phases are written as CSS variables (--grow, --fall, --burst, --l1..--l3); the heading holds all three lines for
 *  assistive tech. Reduced motion: no pinning, the dipper and the finished splash with all lines shown. */
type Lines = { kicker: string; drop: string; burst: string; flavours: string };
const clamp = (v: number) => Math.min(1, Math.max(0, v));

export function SplashScroll({ frames, dipper, drop, lines }: { frames: string[]; dipper: string; drop: string; lines: Lines }) {
  const n = frames.length;
  const sec = useRef<HTMLElement>(null);
  const [frame, setFrame] = useState(0);
  const [warm, setWarm] = useState(false);

  useEffect(() => {
    const el = sec.current;
    if (!el || n < 2 || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let raf = 0, visible = false, shown = 0, last = 0;
    const set = (k: string, v: number) => el.style.setProperty(k, v.toFixed(4));
    const tick = (now: number) => {
      raf = 0;
      const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60; last = now;
      const r = el.getBoundingClientRect();
      const stage = el.firstElementChild as HTMLElement;
      const p = clamp(-r.top / Math.max(1, r.height - stage.offsetHeight));
      shown += (p - shown) * (1 - Math.exp(-dt * 10));
      const s = shown;
      set('--grow', clamp(s / 0.28)); set('--fall', clamp((s - 0.28) / 0.2)); set('--burst', clamp((s - 0.48) / 0.25));
      set('--l1', 1 - clamp((s - 0.4) / 0.08));
      set('--l2', clamp((s - 0.46) / 0.06) * (1 - clamp((s - 0.72) / 0.06)));
      set('--l3', clamp((s - 0.76) / 0.06));
      set('--kick', 1 - clamp(s * 4));
      const f = Math.round(clamp((s - 0.48) / 0.52) * n) % n;
      setFrame((x) => (x === f ? x : f));
      if (visible && Math.abs(p - shown) > 1e-3) raf = requestAnimationFrame(tick); else last = 0;
    };
    const kick = () => { if (visible && !raf) raf = requestAnimationFrame(tick); };
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) { setWarm(true); kick(); } },
      { rootMargin: '400px 0px' });
    io.observe(el);
    addEventListener('scroll', kick, { passive: true });
    addEventListener('resize', kick);
    return () => { io.disconnect(); cancelAnimationFrame(raf); removeEventListener('scroll', kick); removeEventListener('resize', kick); };
  }, [n]);

  return (
    <section ref={sec} className="h-splash" aria-labelledby="h-splash-title">
      <div className="h-splash-stage">
        <p className="h-splash-kicker">{lines.kicker}</p>
        <h2 id="h-splash-title" className="h-display h-story-lines">
          <span className="h-story-line l1">{lines.drop}</span>{' '}
          <span className="h-story-line l2">{lines.burst}</span>{' '}
          <span className="h-story-line l3">{lines.flavours}</span>
        </h2>
        <img className="h-story-dipper" src={dipper} alt="" aria-hidden="true" width={147} height={802} decoding="async" />
        <img className="h-story-drop" src={drop} alt="" aria-hidden="true" width={288} height={408} decoding="async" />
        <img className="h-splash-img" src={frames[frame]} alt="" aria-hidden="true" width={856} height={664} decoding="async" />
        {warm && <div hidden>{frames.map((s) => <link key={s} rel="preload" as="image" href={s} />)}</div>}
      </div>
    </section>
  );
}
