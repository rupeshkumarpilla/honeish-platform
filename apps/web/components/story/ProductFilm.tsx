'use client';
import Link from 'next/link';
import { useEffect, useRef, type ReactNode } from 'react';
import { Txt } from '@/components/site/Txt';
import { Icon } from '@/components/icons/Icon';

/* A scroll-driven "product film" made of pre-rendered photographs (no WebGL, no 3D models).
   Scrolling moves a playhead through six chapters; the playhead is eased every animation frame, so motion stays
   smooth with native scrolling. Product views are drawn on a 2D canvas from rendered turntable frames. */

/** A frame sequence: a 48-angle turntable (story/) or a scrubbed sequence of n frames in its own folder (e.g. snap/). */
type Seq = { model: string; key: string; n?: number; dir?: string; turn?: boolean };
const STORY_FRAMES = 48;
const FLAVOURS: { key: string; glow: string }[] = [
  { key: 'original', glow: '229 173 50' }, { key: 'ginger', glow: '217 138 46' }, { key: 'lemon', glow: '240 200 80' },
  { key: 'cinnamon', glow: '201 122 42' }, { key: 'cardamom', glow: '170 178 110' },
];
const JAR = (key: string): Seq => ({ model: 'jar', key });
const STICKS: Seq = { model: 'stick-tube', key: 'ginger' };
const BOX: Seq = { model: 'portion-box', key: 'lemon' };
const SNAP: Seq = { model: 'snapcard', key: 'snap', n: 36, dir: 'snap' };   // the portion bends at its line, honey appears
const CARD: Seq = { model: 'snapcard', key: 'original' };                   // SnapCard turning
const CARD_F = (key: string): Seq => ({ model: 'snapcard', key, n: 16, dir: 'spin', turn: true }); // a flavour's SnapCard turning
const count = (s: Seq) => s.n ?? STORY_FRAMES;
const url = (s: Seq, i: number) => `/renders/site/${s.dir ?? 'story'}/${s.model}-${s.key}-${String(i).padStart(2, '0')}.webp`;
const id = (s: Seq) => `${s.model}-${s.key}`;

const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const smooth = (a: number, b: number, v: number) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
// product position per chapter: x as a fraction of stage width (product sits opposite the text), and scale
const XS = [0.24, 0.22, -0.22, 0.2, -0.22, 0.22];
const SC = [1.08, 1.12, 1.0, 1.0, 1.04, 0.9];

/** What the film shows at playhead p (0..5). */
function view(p: number) {
  const c = Math.min(4, Math.floor(p)); const f = p - c;
  const e = smooth(0, 1, f);
  const x = lerp(XS[c], XS[c + 1], e); const scale = lerp(SC[c], SC[c + 1], e);
  let a: Seq = CARD; let b: Seq | null = null; let mix = 0; let glow = FLAVOURS[0].glow; let scrub = -1;
  if (p < 1) { a = SNAP; scrub = smooth(0.05, 0.85, p); }                    // scroll plays the snap
  else if (p < 2) { if (p > 1.84) { b = CARD_F('original'); mix = smooth(1.86, 1.97, p); } } // SnapCard turns, then the jar line
  else if (p >= 2 && p < 3) {
    const idx = (p - 2) * FLAVOURS.length; const i = Math.min(FLAVOURS.length - 1, Math.floor(idx)); const t = idx - i;
    a = CARD_F(FLAVOURS[i].key); glow = FLAVOURS[i].glow;
    if (i < FLAVOURS.length - 1) { b = CARD_F(FLAVOURS[i + 1].key); mix = smooth(0.62, 0.98, t); }
  } else if (p >= 3 && p < 4) {
    const t = p - 3;
    if (t < 0.34) { a = CARD_F('cardamom'); b = JAR('original'); mix = smooth(0.06, 0.3, t); }
    else if (t < 0.67) { a = JAR('original'); b = STICKS; mix = smooth(0.4, 0.62, t); } else { a = STICKS; b = BOX; mix = smooth(0.72, 0.94, t); }
    glow = '217 150 70';
  } else if (p >= 4) { a = BOX; glow = '229 173 50'; }
  return {
    a, b, mix, glow, x, scale,
    angle: p * 0.55,                                    // turns: the pack keeps rotating while you scroll
    scrub,                                              // 0..1 through a scrubbed sequence (snap), -1 otherwise
    film: 1 - smooth(4.55, 4.95, p),
    badge: smooth(4.1, 4.5, p) * (1 - smooth(4.75, 4.95, p)),
    lineup: smooth(4.55, 4.95, p),
  };
}

type Chapter = { id: string; title: string; body: string };
type Props = {
  locale: string; chapters: Chapter[];
  t: { lineupAlt: string; flavoursCta: string; formatsCta: string; labReports: string; b2b: string; batch: string; snapCta: string };
};

export function ProductFilm({ locale, chapters, t }: Props) {
  const root = useRef<HTMLDivElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const lineup = useRef<HTMLImageElement>(null);
  const badge = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = root.current, st = stage.current, cv = canvas.current;
    if (!el || !st || !cv) return;
    const ctx = cv.getContext('2d');
    if (!ctx) return;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const nav = navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } };
    const lite = !!nav.connection?.saveData || /(^|-)2g|3g/.test(nav.connection?.effectiveType ?? '');
    const step = lite ? 3 : 1; // on slow connections load every 3rd angle (16 views) instead of 48
    const cache = new Map<string, HTMLImageElement>();
    const ready = new Set<string>();
    // Frames are decoded off the main thread (img.decode) before first use, so drawing never blocks scrolling.
    const want = (s: Seq) => {
      for (let i = 0; i < count(s); i += s.n ? 1 : step) { // turntables of 16 views and scrubbed sequences load every frame
        const u = url(s, i); if (cache.has(u)) continue;
        const im = new Image(); im.decoding = 'async'; im.src = u; cache.set(u, im);
        im.decode().then(() => { ready.add(u); dirty = true; }).catch(() => {});
      }
    };
    const frame = (s: Seq, angle: number, scrub = -1) => {
      if (s.n && !s.turn) { // scrubbed sequence: nearest ready frame to the playhead, never wrapping
        const want = Math.round(clamp(scrub) * (s.n - 1));
        for (let d = 0; d < s.n; d++) for (const k of [want - d, want + d]) { if (k < 0 || k >= s.n) continue; const u = url(s, k); if (ready.has(u)) return cache.get(u)!; }
        return null;
      }
      const N = count(s);
      const n = ((Math.round((angle % 1) * N) % N) + N) % N;
      for (let d = 0; d < N; d++) { // nearest ready angle
        for (const k of [n - d, n + d]) { const u = url(s, ((k % N) + N) % N); if (ready.has(u)) return cache.get(u)!; }
      }
      return null;
    };
    // Load each sequence just ahead of its chapter, starting with the first jar once the page is idle.
    const plan: { at: number; seqs: Seq[] }[] = [
      { at: -1, seqs: [SNAP, CARD] }, { at: 0.6, seqs: FLAVOURS.map((f) => CARD_F(f.key)) }, { at: 1.1, seqs: [JAR('original')] },
      { at: 2.3, seqs: [STICKS, BOX] },
    ];
    let started = false;
    const loadAhead = (p: number) => { if (!started) return; for (const step2 of plan) if (p >= step2.at) step2.seqs.forEach(want); };
    const idle = (cb: () => void) => ((window as Window & { requestIdleCallback?: (f: () => void, o?: { timeout: number }) => number }).requestIdleCallback ?? ((f) => setTimeout(f, 600)))(cb, { timeout: 2500 });
    const begin = () => idle(() => { started = true; loadAhead(target); });
    if (document.readyState === 'complete') begin(); else addEventListener('load', begin, { once: true });

    let target = 0, cur = 0, last = performance.now(), raf = 0, dirty = true, visible = true;
    const readScroll = () => { const r = el.getBoundingClientRect(); target = clamp(-r.top / innerHeight, 0, 5); loadAhead(target); };
    const resize = () => {
      const dpr = Math.min(devicePixelRatio || 1, 2); const w = st.clientWidth, h = st.clientHeight;
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); dirty = true;
    };
    const draw = (p: number, now: number) => {
      const v = view(p); const w = st.clientWidth, h = st.clientHeight; const narrow = w / h < 0.9;
      st.style.setProperty('--p', p.toFixed(4));
      st.style.setProperty('--glow', v.glow);
      st.style.setProperty('--gx', `${(narrow ? 0 : v.x * 100).toFixed(1)}%`);
      if (lineup.current) { lineup.current.style.opacity = String(v.lineup); lineup.current.style.transform = `translate(-50%, -50%) scale(${0.9 + 0.1 * v.lineup})`; }
      if (badge.current) { badge.current.style.opacity = String(v.badge); badge.current.style.transform = `translateY(${(1 - v.badge) * 24}px)`; }
      ctx.clearRect(0, 0, w, h);
      if (v.film <= 0.001) return;
      const size = Math.min(w * (narrow ? 0.66 : 0.56), h * (narrow ? 0.34 : 0.86)) * v.scale;
      const bob = reduced ? 0 : Math.sin(now / 1400) * 4;                 // gentle float
      const cx = w / 2 + (narrow ? 0 : v.x * w); const cy = (narrow ? h * 0.27 : h * 0.52) + bob;
      const paint = (s: Seq, alpha: number) => {
        const im = frame(s, v.angle, s.n && !s.turn ? v.scrub : -1); if (!im || alpha <= 0) return;
        ctx.globalAlpha = alpha * v.film; ctx.drawImage(im, cx - size / 2, cy - size / 2, size, size);
        // floor reflection for depth
        ctx.save(); ctx.globalAlpha = alpha * v.film * 0.14; ctx.translate(cx, cy + size * 0.98); ctx.scale(1, -0.42);
        ctx.drawImage(im, -size / 2, -size / 2, size, size); ctx.restore();
      };
      paint(v.a, v.b ? 1 - v.mix : 1);
      if (v.b) paint(v.b, v.mix);
      ctx.globalAlpha = 1;
    };
    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      const k = reduced ? 1 : 1 - Math.exp(-dt * 7);                     // critically damped easing towards the scroll position
      const prev = cur; cur += (target - cur) * k;
      if (Math.abs(cur - prev) > 0.00005 || dirty || !reduced) { draw(cur, now); dirty = false; }
      if (visible) raf = requestAnimationFrame(tick);
    };
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) { cancelAnimationFrame(raf); last = performance.now(); raf = requestAnimationFrame(tick); } });
    io.observe(el);
    readScroll(); cur = target; resize();
    addEventListener('scroll', readScroll, { passive: true });
    addEventListener('resize', () => { readScroll(); resize(); });
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); io.disconnect(); removeEventListener('scroll', readScroll); };
  }, []);

  const [snap, card, flavours, formats, trace, trade] = chapters;
  const L = (p: string) => `/${locale}${p}`;
  const chapter = (c: Chapter, side: 'left' | 'right', action?: ReactNode) => (
    <section className={`film-chapter ${side}`} key={c.id} aria-labelledby={`ch-${c.id}`}>
      <div className="wrap"><div className="film-card"><h2 id={`ch-${c.id}`}><Txt>{c.title}</Txt></h2><p className="lede">{c.body}</p>{action}</div></div>
    </section>
  );
  return (
    <div className="film on-dark" ref={root}>
      <div className="film-track">
        <div className="film-stage" ref={stage}>
          <div className="film-glow" aria-hidden="true" />
          <div className="film-comb" aria-hidden="true" />
          <canvas ref={canvas} className="film-canvas" aria-hidden="true" />
          <img ref={lineup} className="film-lineup" src="/renders/site/lineup-flavours.webp" alt={t.lineupAlt} width={2200} height={1100} loading="lazy" decoding="async" />
          <div ref={badge} className="film-badge" aria-hidden="true"><Icon name="qr" /><span>{t.batch}</span></div>
        </div>
      </div>
      {chapter(snap, 'left')}
      {chapter(card, 'left', <div className="actions"><Link className="button" href={L('/collection?format=snapcard')}><Txt>{t.snapCta}</Txt></Link></div>)}
      {chapter(flavours, 'right', <div className="actions"><Link className="button" href={L('/flavours')}><Txt>{t.flavoursCta}</Txt></Link></div>)}
      {chapter(formats, 'left', <div className="actions"><Link className="button secondary" href={L('/collection')}><Txt>{t.formatsCta}</Txt></Link></div>)}
      {chapter(trace, 'right', <div className="actions"><Link className="button" href={L('/lab-reports')}><Txt>{t.labReports}</Txt></Link></div>)}
      {chapter(trade, 'left', <div className="actions"><Link className="button secondary" href={L('/b2b')}><Txt>{t.b2b}</Txt></Link></div>)}
    </div>
  );
}
