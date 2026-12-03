# Visual & motion audit — honeycomb background (2026-12-03)

## Stack found
No Framer Motion and no WebGL on the public site. Motion = one `ProductFilm` component (2D canvas frame sequences, a single
passive `scroll` listener + `requestAnimationFrame` loop paused by an `IntersectionObserver`, eased playhead), CSS custom
property `--p` (0 → 5 across six chapters) driving decorative transforms, and CSS hover transitions. Honeycomb = SVG data-URI
tile on `body` (light) and on `.on-dark` sections (dark).

## Root cause (measured, not assumed)
1. **Two grids moving at different speeds in the home film.** The film section is `.on-dark`, so it painted the dark
   honeycomb that scrolls with the page; the sticky stage on top had a *transparent* background and painted a second
   honeycomb (`.film-comb`) that stays fixed in the viewport. Both were visible at once → doubled, shimmering, "jumping" grid.
2. **Uncovered strip.** `.film-comb` drifted by `--p × 48px`, written for `--p` 0–1, but `--p` runs 0–5 → up to 240 px of
   drift against only ~77 px of overhang. Measured: its bottom edge at 676–721 px on a 768 px viewport → a 50–90 px band where
   only the scrolling grid showed (the grid "changed/disappeared" near the bottom).
3. Same 0–1 assumption on the floating hexagons → they travelled up to 800 px and rotated 150°.
4. `body` used a radial vignette sized to the **whole document** (`120% 70%`), so its proportions changed with page length;
   the tile was drawn at 27.7 × 48 and scaled ×1.5, blurring 1 px strokes.

Not causes: fixed/absolute misuse, `background-attachment`, Framer Motion, overflow containers, pointer-events (layers are
`pointer-events: none`), multiple scroll listeners (only one, passive).

## Fix
- Film section no longer paints its own grid (`.film.on-dark { background-image: none }`); the sticky layer is the only grid.
- `.film-comb` overhangs by 80 px and drifts `--p × 14.4px` = exactly one cell (72 px) over the film: seamless, never exposes
  an edge (measured ≥ 9 px cover at every position).
- Floating hexagon factors divided by 5 (gentle 8–32 px drift); all decorative transforms disabled under
  `prefers-reduced-motion`.
- One crisp tile at native size; document-proportional vignette removed; dark sections use a fixed-height top glow.
- Trade chapter: product moved to the right so it no longer sits under the left-hand text.

## Verification
`e2e/background.spec.ts`: desktop 1440×900, tablet 820×1180, phone 390×844 — scrolls the whole film asserting a single grid,
full cover top/bottom, constant tile size, no horizontal overflow; reduced-motion test; long pages. **Confirmed the test fails
on the pre-fix stylesheet** and passes on the fix. Before screenshots: taken during the audit (doubled grid visible);
after screenshots: `after-home-{desktop,tablet,phone}-*.png` (local scratch, regenerate with `E2E_SHOTS=dir`).

## Remaining
No visual-regression baseline yet (pixel snapshots); Firefox/WebKit not run (browser download needs approval).
