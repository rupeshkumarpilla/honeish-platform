'use client';
import { useEffect, useRef } from 'react';

/** Decorative bees (renders of the owner's bee model) that drift at different speeds while the page scrolls.
 *  Purely decorative: hidden from assistive tech, static under reduced motion, paused off-screen. */
type Bee = { src: string; className: string; speed: number; width: number; height: number };

export function HomeBees({ bees }: { bees: Bee[] }) {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = root.current;
    if (!el || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let raf = 0; let visible = true;
    const apply = () => { raf = 0; const top = el.getBoundingClientRect().top; el.style.setProperty('--scroll', String(Math.max(-1200, Math.min(1200, -top)))); };
    const onScroll = () => { if (visible && !raf) raf = requestAnimationFrame(apply); };
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) onScroll(); });
    io.observe(el); addEventListener('scroll', onScroll, { passive: true }); apply();
    return () => { io.disconnect(); removeEventListener('scroll', onScroll); cancelAnimationFrame(raf); };
  }, []);
  return (
    <div ref={root} className="h-bees" aria-hidden="true">
      {bees.map((b) => (
        <img key={b.className} src={b.src} alt="" width={b.width} height={b.height} className={`h-bee ${b.className}`} style={{ ['--speed' as string]: b.speed }} decoding="async" />
      ))}
    </div>
  );
}
