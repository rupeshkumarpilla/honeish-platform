'use client';
import dynamic from 'next/dynamic';
import { useRef, useState } from 'react';
import { track } from '@/lib/client';
import type { ModelKey } from './ProductModel';
import { SIZE_SCALE } from './ProductModel';
import { useDeferredStart, useNearViewport, useTier } from './useTier';

const ViewerScene = dynamic(() => import('./ViewerScene'), { ssr: false });

type Props = { model: ModelKey; flavour: string; size: string | null; tone: string; still: string; label: string; t: { rotateHint: string; viewIn3d: string; staticView: string; concept: string } };

/** 3D viewer with an always-available still image, keyboard rotation buttons and a static mode. */
export function ProductViewer({ model, flavour, size, tone, still, label, t }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const { ready, webgl, settings, reduced } = useTier();
  const { near } = useNearViewport(box);
  const [mode, setMode] = useState<'3d' | 'still'>('3d');
  const [rotateBy, setRotateBy] = useState(0);
  const tracked = useRef(false);
  const interact = () => { if (!tracked.current) { tracked.current = true; track('model_interact', { model }); } };
  const fine = typeof window !== 'undefined' && matchMedia('(pointer: fine)').matches;
  const { started, start } = useDeferredStart(ready && fine && settings.lod === 'hero', ready, false);
  const show3d = ready && webgl && near && started && mode === '3d';
  return (
    <figure style={{ margin: 0 }}>
      <div className="viewer" ref={box} style={{ ['--tone' as string]: tone }}
        onKeyDown={(e) => { if (e.key === 'ArrowLeft') setRotateBy((r) => r - 0.3 + 1e-6 * Math.random()); if (e.key === 'ArrowRight') setRotateBy((r) => r + 0.3 + 1e-6 * Math.random()); }}>
        <span className="concept-flag">{t.concept}</span>
        {show3d
          ? <div style={{ position: 'absolute', inset: 0 }} tabIndex={0} aria-describedby="viewer-hint"><ViewerScene model={model} flavour={flavour} scale={SIZE_SCALE[size ?? ''] ?? 1} tier={settings} still={reduced} label={label} onInteract={interact} rotateBy={rotateBy} /></div>
          : <img src={still} alt={label} width={900} height={900} style={{ width: '100%', height: '100%', objectFit: 'contain' }} />}
        {ready && webgl && (
          <div className="viewer-toolbar on-dark">
            {mode === '3d' && <>
              <button type="button" className="icon-button" onClick={() => { start(); interact(); setRotateBy((r) => r - 0.5 + 1e-6 * Math.random()); }} aria-label="Turn left">◀</button>
              <button type="button" className="icon-button" onClick={() => { start(); interact(); setRotateBy((r) => r + 0.5 + 1e-6 * Math.random()); }} aria-label="Turn right">▶</button>
            </>}
            <button type="button" className="icon-button" onClick={() => { if (!started) { start(); setMode('3d'); return; } setMode(mode === '3d' ? 'still' : '3d'); }}>{mode === '3d' && started ? t.staticView : t.viewIn3d}</button>
          </div>
        )}
      </div>
      <figcaption id="viewer-hint" className="muted" style={{ fontSize: 'var(--step--1)', marginTop: '0.6rem' }}>{t.rotateHint}</figcaption>
    </figure>
  );
}
