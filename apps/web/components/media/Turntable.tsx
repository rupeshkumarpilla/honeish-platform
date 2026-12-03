'use client';
import { useEffect, useRef, useState } from 'react';
import { frameFor, TURN_FRAMES, type ModelKey } from '@/lib/catalogue';

type Props = { model: ModelKey; /** render key, see renderKey() */ flavour: string; scale: number; tone: string; label: string;
  t: { turntable: string; turnLeft: string; turnRight: string; concept: string } };

/** 360° packaging view made of pre-rendered photos: drag, swipe, arrow keys or buttons. No WebGL. Frames beyond the
    first load only after the page is idle or on first interaction. */
export function Turntable({ model, flavour, scale, tone, label, t }: Props) {
  const [frame, setFrame] = useState(1);
  const [warm, setWarm] = useState(false);
  const drag = useRef<{ x: number; f: number } | null>(null);
  useEffect(() => {
    const go = () => setWarm(true);
    const ric = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
    const id = ric ? ric(go, { timeout: 3000 }) : window.setTimeout(go, 1500);
    return () => { (window as Window & { cancelIdleCallback?: (n: number) => void }).cancelIdleCallback?.(id as number); clearTimeout(id as number); };
  }, []);
  const step = (d: number) => { setWarm(true); setFrame((f) => (f + d + TURN_FRAMES) % TURN_FRAMES); };
  const text = label.replace('{n}', String(frame + 1)).replace('{total}', String(TURN_FRAMES));
  return (
    <figure style={{ margin: 0 }}>
      <div className="viewer turntable" style={{ ['--tone' as string]: tone }} tabIndex={0} role="group" aria-roledescription="360° view" aria-label={text}
        aria-describedby="turn-hint"
        onKeyDown={(e) => { if (e.key === 'ArrowLeft') { e.preventDefault(); step(-1); } if (e.key === 'ArrowRight') { e.preventDefault(); step(1); } }}
        onPointerDown={(e) => { drag.current = { x: e.clientX, f: frame }; (e.target as Element).setPointerCapture?.(e.pointerId); setWarm(true); }}
        onPointerMove={(e) => { if (!drag.current) return; const d = Math.round((e.clientX - drag.current.x) / 22); setFrame(((drag.current.f - d) % TURN_FRAMES + TURN_FRAMES) % TURN_FRAMES); }}
        onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}>
        <span className="concept-flag">{t.concept}</span>
        <img src={frameFor(model, flavour, frame)} alt={text} width={720} height={720} draggable={false} fetchPriority="high"
          style={{ transform: `scale(${scale})` }} />
        {warm && <div hidden>{Array.from({ length: TURN_FRAMES }, (_, i) => <img key={i} src={frameFor(model, flavour, i)} alt="" loading="eager" />)}</div>}
        <div className="viewer-toolbar on-dark">
          <button type="button" className="icon-button" onClick={() => step(-1)} aria-label={t.turnLeft}>◀</button>
          <button type="button" className="icon-button" onClick={() => step(1)} aria-label={t.turnRight}>▶</button>
        </div>
      </div>
      <figcaption id="turn-hint" className="muted" style={{ fontSize: 'var(--step--1)', marginTop: '0.6rem' }}>{t.turntable}</figcaption>
    </figure>
  );
}
