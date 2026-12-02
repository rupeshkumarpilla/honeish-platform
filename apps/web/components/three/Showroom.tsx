'use client';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { track } from '@/lib/client';
import { TIER_KEY, type Tier } from '@/lib/quality';
import type { Piece } from './ShowroomScene';
import { useTier } from './useTier';

const ShowroomScene = dynamic(() => import('./ShowroomScene'), { ssr: false });

type T = { title: string; lede: string; listLabel: string; controls: string; quality: string; auto: string; high: string; balanced: string; light: string; concept: string };

export function Showroom({ pieces, locale, t }: { pieces: Piece[]; locale: string; t: T }) {
  const { ready, webgl, settings, reduced, tier, setTier } = useTier();
  const [selected, setSelected] = useState(0);
  useEffect(() => { track('showroom_enter', { from: 'page' }); }, []);
  const choose = (v: string) => {
    try { if (v === 'auto') localStorage.removeItem(TIER_KEY); else localStorage.setItem(TIER_KEY, v); } catch { /* ignore */ }
    if (v !== 'auto') setTier(v as Tier); else location.reload();
  };
  const current = pieces[selected];
  return (
    <div className="showroom">
      {ready && webgl
        ? <ShowroomScene pieces={pieces} selected={selected} onSelect={setSelected} tier={settings} still={reduced} label={`${t.title}: ${current?.name ?? ''}`} onDegrade={() => setTier(tier === 'high' ? 'balanced' : 'light')} />
        : <div style={{ display: 'grid', placeItems: 'center', height: '100%' }}><img src={`/renders/${current?.model ?? 'jar'}-${(current?.flavour ?? 'original-honey').replace('-honey', '')}.webp`} alt={current?.name ?? ''} width={600} height={600} /></div>}
      <aside className="showroom-panel on-dark" aria-labelledby="showroom-title">
        <h1 id="showroom-title" style={{ fontSize: 'var(--step-3)' }}>{t.title}</h1>
        <p className="muted" style={{ fontSize: 'var(--step--1)' }}>{t.controls}</p>
        <h2 className="visually-hidden">{t.listLabel}</h2>
        <ol aria-label={t.listLabel}>
          {pieces.map((p, i) => (
            <li key={p.slug}><button type="button" aria-current={i === selected} onClick={() => setSelected(i)}>{p.name}</button></li>
          ))}
        </ol>
        {current && <p style={{ marginTop: '0.8rem' }}><Link href={`/${locale}/collection/${current.slug}`}>{current.name}</Link> <span className="concept-flag">{t.concept}</span></p>}
        <label style={{ display: 'flex', gap: '0.6rem', alignItems: 'center', marginTop: '0.6rem', fontSize: 'var(--step--1)' }}>
          {t.quality}
          <select className="locale-select" defaultValue="auto" onChange={(e) => choose(e.target.value)} aria-describedby="q-now">
            <option value="auto">{t.auto}</option><option value="high">{t.high}</option><option value="balanced">{t.balanced}</option><option value="light">{t.light}</option>
          </select>
          <span id="q-now" className="visually-hidden">{tier}</span>
        </label>
      </aside>
    </div>
  );
}
