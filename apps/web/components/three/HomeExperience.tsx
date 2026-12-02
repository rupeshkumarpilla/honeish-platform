'use client';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useEffect, useRef } from 'react';
import { useDeferredStart, useNearViewport, useTier } from './useTier';
import { track } from '@/lib/client';

const matchMediaCoarse = () => typeof window !== 'undefined' && matchMedia('(pointer: coarse)').matches;

const HomeScene = dynamic(() => import('./HomeScene'), { ssr: false });

type Chapter = { id: string; title: string; body: string };
type Props = { locale: string; t: { title: string; intro: string; exploreCollection: string; enterShowroom: string; accessibleScene: string; conceptNote: string }; chapters: Chapter[] };

/** Scroll-driven story. The canvas is decorative (role=img with a description); every message is in the HTML. */
export function HomeExperience({ locale, t, chapters }: Props) {
  const root = useRef<HTMLDivElement>(null);
  const progress = useRef(0);
  const { ready, webgl, settings, reduced } = useTier();
  const { near, visible } = useNearViewport(root, '0px');
  const { started } = useDeferredStart(ready && settings.lod === 'hero' && !matchMediaCoarse(), ready);
  useEffect(() => {
    const onScroll = () => {
      const el = root.current; if (!el) return;
      const r = el.getBoundingClientRect();
      progress.current = Math.max(0, -r.top / window.innerHeight);
    };
    onScroll();
    addEventListener('scroll', onScroll, { passive: true });
    addEventListener('resize', onScroll);
    return () => { removeEventListener('scroll', onScroll); removeEventListener('resize', onScroll); };
  }, []);
  return (
    <div className="experience on-dark" ref={root}>
      {/* The track spans the whole story, so the sticky canvas can never outlive it (no overlap with later sections). */}
      <div className="experience-track">
      <div className="experience-canvas">
        <div className="scene-fallback" aria-hidden="true"><img src="/renders/jar-original.webp" alt="" fetchPriority="high" width={900} height={900} /></div>
        {ready && webgl && near && started && <div style={{ position: 'absolute', inset: 0 }}><HomeScene progress={progress} tier={settings} still={reduced} active={visible} label={t.accessibleScene} /></div>}
      </div>
      </div>
      <section className="chapter hero" aria-labelledby="hero-title">
        <div className="wrap">
          <div className="chapter-card">
            <h1 id="hero-title" className="hero-title">{t.title}</h1>
            <p className="lede">{t.intro}</p>
            <div className="actions">
              <Link className="button" href={`/${locale}/collection`}>{t.exploreCollection}</Link>
              <Link className="button secondary" href={`/${locale}/showroom`} onClick={() => track('showroom_enter', { from: 'home' })}>{t.enterShowroom}</Link>
            </div>
            <p className="muted" style={{ marginTop: '1.5rem', fontSize: 'var(--step--1)' }}>{t.conceptNote}</p>
          </div>
        </div>
      </section>
      {chapters.map((c) => (
        <section className="chapter" key={c.id} aria-labelledby={`ch-${c.id}`}>
          <div className="wrap"><div className="chapter-card"><h2 id={`ch-${c.id}`}>{c.title}</h2><p>{c.body}</p></div></div>
        </section>
      ))}
    </div>
  );
}
