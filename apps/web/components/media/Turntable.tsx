'use client';
import { useEffect, useRef, useState } from 'react';
import { frameFor, TURN_FRAMES, type ModelKey } from '@/lib/catalogue';
import { Icon } from '@/components/icons/Icon';

type Props = { model: ModelKey; /** render key, see renderKey() */ flavour: string; scale: number; tone: string; label: string;
  t: { turntable: string; turnLeft: string; turnRight: string; concept: string } };


/** 360° packaging view made of pre-rendered photos. Turns with drag, arrow keys, buttons and gently as the page scrolls;
    the angle is eased every frame so motion stays smooth. No WebGL. */
export function Turntable({ model, flavour, scale, tone, label, t }: Props) {
  // every format has one 16-angle set (frame 0 = front), rendered by assets/3d/scripts/skill_turntables.py
  const n = TURN_FRAMES;
  const src = (i: number) => frameFor(model, flavour, i);
  const [frame, setFrame] = useState(0);
  const [warm, setWarm] = useState(false);
  const [view, setView] = useState(0); // announced view index (0..15), follows deliberate turns only, not scroll drift
  const box = useRef<HTMLDivElement>(null);
  const manual = useRef(0);   // angle set by drag / keys / buttons (turns)
  const drag = useRef<{ x: number; a: number } | null>(null);
  const shown = useRef(0);
  const kickRef = useRef<() => void>(() => {});

  useEffect(() => {
    const ric = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
    const id = ric ? ric(() => setWarm(true), { timeout: 3000 }) : window.setTimeout(() => setWarm(true), 1500);
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    // The loop runs only while the viewer is on screen and the angle is still easing; it sleeps otherwise and is woken
    // by scrolling, dragging or the turn buttons (kick), so an idle product page costs no frames.
    let raf = 0; let last = 0; let visible = false;
    // Scroll drift is measured from where the viewer first appears, so every screen size opens on the front (frame 0);
    // on phones the viewer starts higher in the viewport, which used to show an already-turned frame.
    let scrollBase: number | null = null;
    const tick = (now: number) => {
      raf = 0;
      const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60; last = now;
      const el = box.current;
      let scrollTurn = 0;
      if (el && !reduced) {
        const r = el.getBoundingClientRect();
        const raw = ((innerHeight - r.top) / (innerHeight + r.height) - 0.5) * 0.35;
        if (scrollBase === null) scrollBase = raw;
        scrollTurn = raw - scrollBase;
      }
      const target = manual.current + scrollTurn;
      const gap = target - shown.current;
      shown.current += gap * (reduced ? 1 : 1 - Math.exp(-dt * 9));
      const f = ((Math.round(shown.current * n) % n) + n) % n;
      setFrame((prev) => (prev === f ? prev : f));
      if (visible && (drag.current || Math.abs(gap) > 1e-4)) raf = requestAnimationFrame(tick); else last = 0;
    };
    const kick = () => { if (visible && !raf) raf = requestAnimationFrame(tick); };
    kickRef.current = kick;
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; kick(); });
    if (box.current) io.observe(box.current);
    addEventListener('scroll', kick, { passive: true });
    return () => { io.disconnect(); removeEventListener('scroll', kick); cancelAnimationFrame(raf); kickRef.current = () => {};
      (window as Window & { cancelIdleCallback?: (x: number) => void }).cancelIdleCallback?.(id as number); clearTimeout(id as number); };
  }, [n]);

  const sync = () => setView(((Math.round(manual.current * 16) % 16) + 16) % 16);
  const turn = (d: number) => { setWarm(true); manual.current += d / 16; sync(); kickRef.current(); };
  const text = label.replace('{n}', String(view + 1)).replace('{total}', '16');
  return (
    <figure style={{ margin: 0 }}>
      <div ref={box} className="viewer turntable" style={{ ['--tone' as string]: tone }} tabIndex={0} role="group" aria-roledescription="360° view" aria-label={text}
        aria-describedby="turn-hint"
        onKeyDown={(e) => { if (e.key === 'ArrowLeft') { e.preventDefault(); turn(-1); } if (e.key === 'ArrowRight') { e.preventDefault(); turn(1); } }}
        onPointerDown={(e) => { if ((e.target as Element).closest('button')) return; drag.current = { x: e.clientX, a: manual.current }; (e.currentTarget as Element).setPointerCapture?.(e.pointerId); setWarm(true); }}
        onPointerMove={(e) => { if (drag.current) { manual.current = drag.current.a - (e.clientX - drag.current.x) / 360; kickRef.current(); } }}
        onPointerUp={() => { drag.current = null; sync(); kickRef.current(); }} onPointerCancel={() => { drag.current = null; }}>
        <span className="concept-flag">{t.concept}</span>
        <div className="turntable-floor" aria-hidden="true" />
        <img src={src(frame)} alt={text} width={720} height={720} draggable={false} fetchPriority="high" style={{ transform: `scale(${scale})` }} />
        {warm && <div hidden>{Array.from({ length: n }, (_, i) => <img key={i} src={src(i)} alt="" />)}</div>}
        <div className="viewer-toolbar on-dark">
          <button type="button" className="icon-button" onClick={() => turn(-1)} aria-label={t.turnLeft}><Icon name="refresh" className="flip-x" /></button>
          <button type="button" className="icon-button" onClick={() => turn(1)} aria-label={t.turnRight}><Icon name="refresh" /></button>
        </div>
      </div>
      <figcaption id="turn-hint" className="muted" style={{ fontSize: 'var(--step--1)', marginTop: '0.6rem' }}>{t.turntable}</figcaption>
    </figure>
  );
}
