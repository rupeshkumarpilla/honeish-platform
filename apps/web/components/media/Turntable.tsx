'use client';
import { useEffect, useRef, useState } from 'react';
import { frameFor, TURN_FRAMES, type ModelKey } from '@/lib/catalogue';
import { Icon } from '@/components/icons/Icon';

type Props = { model: ModelKey; /** render key, see renderKey() */ flavour: string; scale: number; tone: string; label: string;
  t: { turntable: string; turnLeft: string; turnRight: string; concept: string } };

// 48-angle "story" sequences exist for these packs; everything else uses the 16-angle set.
const FINE = new Set(['jar-original', 'jar-ginger', 'jar-lemon', 'jar-cinnamon', 'jar-cardamom', 'stick-tube-ginger', 'portion-box-lemon']);

/** 360° packaging view made of pre-rendered photos. Turns with drag, arrow keys, buttons and gently as the page scrolls;
    the angle is eased every frame so motion stays smooth. No WebGL. */
export function Turntable({ model, flavour, scale, tone, label, t }: Props) {
  const fine = FINE.has(`${model}-${flavour}`);
  const n = fine ? 48 : TURN_FRAMES;
  const src = (i: number) => (fine ? `/renders/site/story/${model}-${flavour}-${String(i).padStart(2, '0')}.webp` : frameFor(model, flavour, i));
  const [frame, setFrame] = useState(fine ? 3 : 1);
  const [warm, setWarm] = useState(false);
  const [view, setView] = useState(1); // announced view index (0..15), follows deliberate turns only, not scroll drift
  const box = useRef<HTMLDivElement>(null);
  const manual = useRef(fine ? 3 / 48 : 1 / 16);   // angle set by drag / keys / buttons (turns)
  const drag = useRef<{ x: number; a: number } | null>(null);
  const shown = useRef(fine ? 3 / 48 : 1 / 16);

  useEffect(() => {
    const ric = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
    const id = ric ? ric(() => setWarm(true), { timeout: 3000 }) : window.setTimeout(() => setWarm(true), 1500);
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let raf = 0; let last = performance.now();
    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      const el = box.current;
      let scrollTurn = 0;
      if (el && !reduced) { const r = el.getBoundingClientRect(); scrollTurn = ((innerHeight - r.top) / (innerHeight + r.height) - 0.5) * 0.35; }
      const target = manual.current + scrollTurn;
      shown.current += (target - shown.current) * (reduced ? 1 : 1 - Math.exp(-dt * 9));
      const f = ((Math.round(shown.current * n) % n) + n) % n;
      setFrame((prev) => (prev === f ? prev : f));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); (window as Window & { cancelIdleCallback?: (x: number) => void }).cancelIdleCallback?.(id as number); clearTimeout(id as number); };
  }, [n]);

  const sync = () => setView(((Math.round(manual.current * 16) % 16) + 16) % 16);
  const turn = (d: number) => { setWarm(true); manual.current += d / 16; sync(); };
  const text = label.replace('{n}', String(view + 1)).replace('{total}', '16');
  return (
    <figure style={{ margin: 0 }}>
      <div ref={box} className="viewer turntable" style={{ ['--tone' as string]: tone }} tabIndex={0} role="group" aria-roledescription="360° view" aria-label={text}
        aria-describedby="turn-hint"
        onKeyDown={(e) => { if (e.key === 'ArrowLeft') { e.preventDefault(); turn(-1); } if (e.key === 'ArrowRight') { e.preventDefault(); turn(1); } }}
        onPointerDown={(e) => { if ((e.target as Element).closest('button')) return; drag.current = { x: e.clientX, a: manual.current }; (e.currentTarget as Element).setPointerCapture?.(e.pointerId); setWarm(true); }}
        onPointerMove={(e) => { if (drag.current) manual.current = drag.current.a - (e.clientX - drag.current.x) / 360; }}
        onPointerUp={() => { drag.current = null; sync(); }} onPointerCancel={() => { drag.current = null; }}>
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
