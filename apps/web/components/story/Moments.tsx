'use client';
/** The two dealt moments of the home page (Taste Skill: moments.mjs dealt "word-highlight" and "picture-develops").
 *  No animation library: one passive scroll listener while the statement is on screen, and one IntersectionObserver.
 *  Under prefers-reduced-motion both rest in their final state. */
import { useEffect, useRef, useState } from 'react';

/** A statement that turns from half ink to full ink word by word as it crosses the middle of the screen. */
export function WordHighlight({ text, accent = [] }: { text: string; accent?: string[] }) {
  const el = useRef<HTMLParagraphElement>(null);
  const words = text.split(' ');
  const [on, setOn] = useState(0);
  useEffect(() => {
    const p = el.current;
    if (!p) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reduced motion: show the final state at once
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { setOn(words.length); return; }
    let raf = 0;
    const read = () => {
      raf = 0;
      const r = p.getBoundingClientRect();
      const mid = innerHeight * 0.55;                       // words fill as the statement crosses just below centre
      const t = Math.min(1, Math.max(0, (mid - r.top) / Math.max(1, r.height)));
      setOn(Math.round(t * words.length));
    };
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(read); };
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { addEventListener('scroll', onScroll, { passive: true }); read(); }
      else removeEventListener('scroll', onScroll);
    });
    io.observe(p);
    return () => { io.disconnect(); removeEventListener('scroll', onScroll); cancelAnimationFrame(raf); };
  }, [words.length]);
  return (
    <p className="statement" ref={el}>
      <span className="visually-hidden">{text}</span>
      {words.map((w, i) => (
        <span key={i} aria-hidden="true" className={`${i < on ? 'on' : ''}${accent.includes(w.replace(/[.,]/g, '')) ? ' accent' : ''}`}>{w} </span>
      ))}
    </p>
  );
}

/** A large image that develops once, like a print in the tray, when it first comes on screen. */
export function Develop({ src, alt, width, height, sizes, srcSet }: { src: string; alt: string; width: number; height: number; sizes?: string; srcSet?: string }) {
  const el = useRef<HTMLImageElement>(null);
  const [done, setDone] = useState(false);
  useEffect(() => {
    const img = el.current;
    if (!img) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reduced motion: show the final state at once
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { setDone(true); return; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setDone(true); io.disconnect(); } }, { threshold: 0.35 });
    io.observe(img);
    return () => io.disconnect();
  }, []);
  return <img ref={el} className={`develop${done ? ' in' : ''}`} src={src} srcSet={srcSet} sizes={sizes} alt={alt} width={width} height={height} loading="lazy" decoding="async" />;
}
