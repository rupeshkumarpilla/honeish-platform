'use client';
import { useEffect } from 'react';

/** One motion controller for the page (owner asked for more 3D movement, 2026-12-04). Drives CSS only:
 *  - `--mx` / `--my` on <html>: pointer position, -1..1 (fine pointers only), eased
 *  - `[data-scroll]`: `--p` = progress of the element through the viewport, 0 (entering) .. 1 (leaving)
 *  - `[data-tilt]`: `--tx` / `--ty` = pointer position inside the element, -1..1 (cards tilt toward the cursor)
 *  - `[data-reveal]`: gets `.in` once it scrolls into view (CSS glides it up; hidden only after this runs)
 *  Nothing runs under prefers-reduced-motion, so the page stays static and fully readable. One rAF loop, paused
 *  when nothing is changing. */
export function MotionFX() {
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const root = document.documentElement;
    root.classList.add('motion-ready');

    const io = new IntersectionObserver((entries) => {
      for (const e of entries) if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 });
    document.querySelectorAll('[data-reveal]').forEach((el) => io.observe(el));

    const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
    let tx = 0, ty = 0, mx = 0, my = 0, raf = 0;
    const tick = () => {
      raf = 0;
      mx += (tx - mx) * 0.08; my += (ty - my) * 0.08;
      root.style.setProperty('--mx', mx.toFixed(4)); root.style.setProperty('--my', my.toFixed(4));
      const vh = innerHeight;
      document.querySelectorAll<HTMLElement>('[data-scroll]').forEach((el) => {
        const r = el.getBoundingClientRect();
        if (r.bottom < -200 || r.top > vh + 200) return;
        const p = Math.min(1, Math.max(0, (vh - r.top) / (vh + r.height)));
        el.style.setProperty('--p', p.toFixed(4));
      });
      if (Math.abs(tx - mx) > 0.001 || Math.abs(ty - my) > 0.001) raf = requestAnimationFrame(tick);
    };
    const kick = () => { if (!raf) raf = requestAnimationFrame(tick); };
    const onMove = (e: PointerEvent) => { tx = (e.clientX / innerWidth) * 2 - 1; ty = (e.clientY / innerHeight) * 2 - 1; kick(); };
    if (fine) addEventListener('pointermove', onMove, { passive: true });
    addEventListener('scroll', kick, { passive: true });
    addEventListener('resize', kick);
    kick();

    // card tilt: local pointer position, reset on leave
    const tilts = fine ? [...document.querySelectorAll<HTMLElement>('[data-tilt]')] : [];
    const offs = tilts.map((el) => {
      const move = (e: PointerEvent) => { const r = el.getBoundingClientRect();
        el.style.setProperty('--tx', (((e.clientX - r.left) / r.width) * 2 - 1).toFixed(3));
        el.style.setProperty('--ty', (((e.clientY - r.top) / r.height) * 2 - 1).toFixed(3)); };
      const leave = () => { el.style.setProperty('--tx', '0'); el.style.setProperty('--ty', '0'); };
      el.addEventListener('pointermove', move); el.addEventListener('pointerleave', leave);
      return () => { el.removeEventListener('pointermove', move); el.removeEventListener('pointerleave', leave); };
    });

    return () => {
      io.disconnect(); cancelAnimationFrame(raf); offs.forEach((f) => f());
      removeEventListener('pointermove', onMove); removeEventListener('scroll', kick); removeEventListener('resize', kick);
      root.classList.remove('motion-ready');
    };
  }, []);
  return null;
}
