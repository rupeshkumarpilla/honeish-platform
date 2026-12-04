'use client';
import { useEffect, useRef, useState } from 'react';

/** A pack that really turns: pre-rendered angles (frame 0 = front). By default it turns slowly by itself while on
 *  screen, follows the scroll and can be dragged (flavour showcase). With `auto={false} drag={false}` it turns only
 *  with the scroll and faces front when centred in the viewport (product cards). Decorative: names and links carry
 *  the meaning. Reduced motion: the front view only. Frames load only when it is about to appear. */
export function SpinJar({ frames, className, auto = true, drag: draggable = true, turns = 0.9, sizes }:
  { frames: string[]; className?: string; auto?: boolean; drag?: boolean; turns?: number; sizes?: [number, number] }) {
  const n = frames.length;
  const box = useRef<HTMLDivElement>(null);
  const [frame, setFrame] = useState(0);
  const [warm, setWarm] = useState(false);
  const drag = useRef<{ x: number; a: number } | null>(null);
  const manual = useRef(0);

  useEffect(() => {
    const el = box.current;
    if (!el || n < 2 || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let raf = 0, visible = false, last = 0, spun = 0, shown = 0, base: number | null = null;
    const tick = (now: number) => {
      raf = 0;
      const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60; last = now;
      if (auto && !drag.current) spun += dt / 14; // one slow turn every 14 s
      const r = el.getBoundingClientRect();
      const raw = (innerHeight - r.top) / (innerHeight + r.height);
      if (base === null) base = auto ? raw : 0.5; // scroll-only packs face front when centred
      const target = spun + manual.current + (raw - base) * turns;
      shown += (target - shown) * (1 - Math.exp(-dt * 8));
      const f = ((Math.round(shown * n) % n) + n) % n;
      setFrame((p) => (p === f ? p : f));
      if (visible && (auto || drag.current || Math.abs(target - shown) > 1e-3)) raf = requestAnimationFrame(tick); else last = 0;
    };
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (e.intersectionRatio > 0 || e.isIntersecting) setWarm(true);
      if (visible && !raf) raf = requestAnimationFrame(tick);
    }, { rootMargin: '300px 0px' });
    io.observe(el);
    const kick = () => { if (visible && !raf) raf = requestAnimationFrame(tick); };
    addEventListener('scroll', kick, { passive: true });
    return () => { io.disconnect(); cancelAnimationFrame(raf); removeEventListener('scroll', kick); };
  }, [n, auto, turns]);

  const down = (e: React.PointerEvent) => { if (!draggable) return; drag.current = { x: e.clientX, a: manual.current }; (e.target as Element).setPointerCapture?.(e.pointerId); };
  const move = (e: React.PointerEvent) => { if (drag.current) manual.current = drag.current.a - (e.clientX - drag.current.x) / 420; };
  const up = () => { drag.current = null; };

  return (
    <div ref={box} className={`spin-jar${draggable ? '' : ' no-drag'} ${className ?? ''}`} aria-hidden="true" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
      <img src={frames[frame]} alt="" width={sizes?.[0] ?? 720} height={sizes?.[1] ?? 720} draggable={false} decoding="async" />
      {warm && <div hidden>{frames.map((s) => <link key={s} rel="preload" as="image" href={s} />)}</div>}
    </div>
  );
}
