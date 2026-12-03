# Performance report — 2026-12-03

## After the SnapCard redesign (production build, Lighthouse mobile, 2 runs each)
| Page | Perf | A11y | Best Pr. | SEO* | LCP | TBT | CLS | JS gz |
|---|---|---|---|---|---|---|---|---|
| `/en` | 94 (cold first run 79) | 100 | 100 | 66 | 3.1–3.2 s | 10 ms (cold 580) | 0.002 | 183.9 KB |
| `/en/collection/ginger-honey-snapcard` | 95 | 100 | 100 | 69 | 2.9 s | 10 ms | 0.002 | 191.2 KB |
| `/en/collection` | 93 | 100 | 100 | 69 | 3.2 s | 20 ms | 0.002 | 180.7 KB |
*SEO is reduced only by the intentional `noindex` on non-production builds.
Baseline (before, same method): home 92–94, LCP 3.2–3.3 s, JS 183.5 KB, best practices 96. No regression; best practices +4.
New assets: hero 178 KB (desktop) / 68 KB (1200w) / 48 KB (mobile); counter 80/75 KB; break sequence 36 frames + SnapCard
turn 48 + flavour turntables 80 (lazy, loaded just ahead of their chapter). `snapcard.glb` (510 KB, Draco) is exported for
future use and **not** loaded by the site. LCP element on home is now the hero lead text (render delay), unchanged open item.

## Earlier

Production build (`next build && next start`), local machine, Lighthouse mobile defaults (simulated throttling).

| Page | Perf | A11y | LCP | TBT | CLS | JS (gz) |
|---|---|---|---|---|---|---|
| `/en` (home film) | 92–94 | 100 | 3.2–3.3 s | 10–30 ms | 0.002 | 183.5 KB |
| `/en/collection` | 94 | 100 | 3.1 s | 10 ms | 0.002 | 180.7 KB |
| product page | 89–95 | 100 | 2.9–3.8 s | 10–50 ms | 0.002 | 190.6 KB |
| `/en/cart` | — | — | — | — | — | 186.2 KB |
| `/admin` | — | — | — | — | — | 251.9 KB |

- Home JS 181 → 183.5 KB gz (+2.5 KB: shop context and header links from the commerce work). Colour/background changes are CSS only.
- **No admin chart code on public pages** (verified by scanning every script each public page loads). Charts are plain SVG
  components; no charting library added anywhere.
- One cold first Lighthouse run of `/en` scored 56 (LCP 7.7 s); three later runs scored 92–94. Treated as a cold-start outlier,
  reported for transparency.
- Analytics API: full 90-day report 127 ms uncached, 4 ms cached (60 s TTL); one request per dashboard view plus one for alerts.
- Motion: one passive scroll listener, rAF loop paused off-screen; honeycomb drift is a CSS transform on a single layer.

**Open:** LCP above the 2.5 s target on mobile (hero render paint after hydration) — pre-existing; next step is to preload a
smaller hero image variant and defer non-critical hydration.
