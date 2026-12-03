# HONEISH design system — golden botanical identity

Tokens live in `apps/web/app/globals.css` (`:root`) and are mirrored for the admin in `apps/web/app/admin/admin.css`.
Components use tokens; the older token names (`--comb`, `--amber`, `--wax`, `--propolis`, `--ink`) are now aliases of the
new identity so every existing component switched over without per-component edits.

## Palette (approved direction) and how each is used
| Token | Hex | Use | Contrast (WCAG) |
|---|---|---|---|
| `--gold` Signature Golden Yellow | `#E5AD32` | Primary buttons (deep-green text), active nav underline, card hover ring, KPI top rule, chart series 1, honey rules | deep green on gold **7.4:1**; gold on forest 5.8:1; **never text on ivory (1.8:1)** |
| `--gold-soft` Soft Honey | `#F3CB65` | Button hover, footer headings, highlights on dark, focus ring on dark | on forest 7.5:1 |
| `--gold-deep` Deep Amber | `#B98222` | Decorative only on light (honeycomb strokes, gradients) | 2.9:1 on ivory → not for text |
| `--gold-text` *(adjustment)* | `#8A5F14` | Accent text/icons and focus ring on ivory | 4.9:1 on ivory |
| `--forest` Forest Green | `#263D30` | Hero/story sections (`.on-dark`), admin charts series 2 | ivory on forest 10.1:1 |
| `--forest-deep` Deep Botanical | `#172B23` | Header, footer, admin sidebar, button text on gold | ivory 12.9:1 |
| `--ivory` Warm Ivory | `#F5EEDF` | Page ground | — |
| `--cream` Soft Cream | `#FFFFFF` | Cards, buy box, checkout summary, admin panels | — |
| `--earth` Earth Brown | `#49382D` | Body text | 9.6:1 on ivory |
| `--earth-soft` *(adjustment)* | `#6B5847` | Secondary text | 5.8:1 on ivory |

**Adjustments made for accessibility** (documented as required): `--gold-text #8A5F14` replaces Deep Amber wherever amber is
used as *text* or *focus indicator* on light grounds; `--earth-soft #6B5847` added for secondary text. All other values are
exactly as approved.

## Semantic tokens
Surfaces `--surface`, `--surface-2`; borders `--border`, `--border-strong`; focus `--focus` (light) / `--focus-on-dark`;
status `--ok`, `--warn`, `--danger`, `--info`; shadows `--shadow-1/2`; gradients `--gradient-honey`, `--gradient-forest`;
charts `--chart-1…8` (gold, forest, amber-text, sage, copper, sand, slate blue, brick).

## Distribution (as implemented)
Ivory page grounds (most of every page) · forest hero/story film and dark sections · deep-green header/footer · white cards
and forms · gold limited to primary actions, active states, hover rings, rules and data accents.

## Where gold appears
Primary buttons (Explore, Add to cart, Place order, Enquire), active navigation underline, selected chips' icons, product-card
hover ring, buy-box top rule, footer headings and link hover, admin KPI rules, selected date preset, chart series, honeycomb
strokes. Not used for body text, borders everywhere, or every heading.

## Honeycomb
One tile (`--hex-light` / `--hex-dark`), pointy-top cells, 41.57 × 72 px drawn at native size (1 px crisp strokes).
Light: Deep Amber at 17 % opacity; dark: Gold at 8.5 %. See `VISUAL_MOTION_AUDIT.md`.

## Applied to
Website (header, hero film, catalogue, product page, cart, checkout, account, footer, mobile menu), favicon/monogram
(`app/icon.svg`), honey drip, 3D film glow colour, admin (sidebar, KPIs, charts, chips, alerts). Product renders are
unchanged image assets.

## SnapCard packaging (concept, 2026-12-03)
Original artwork (`assets/3d/snapcard/labels.html` → textures → `assets/3d/scripts/snapcard.py`). Front: signature gold
with a tone-on-tone honeycomb, bee mark (site icon), HONEISH wordmark (Bodoni) in deep green, *Nature's Promise*, a dashed
**break line at the middle** with edge notches and "BREAK HERE", large "12 g", flavour name, deep-green foot band with a
flavour-coloured drop. Back: deep green, gold honeycomb, "Fold at the line until it breaks, then squeeze." Box: gold front
"HONEISH SnapCard · 15 × 12 g", deep-green sides. Rendering uses a warmer print gold (#D8981F) so it reads as #E5AD32
under studio light. Flavour drops: original #E5AD32, ginger #C9692E, lemon #F1D66A, cinnamon #9A5A3C, cardamom #8FA36A.

## Home composition (SnapCard-led)
Ivory product hero → forest film (break sequence, SnapCard turning, five SnapCard flavours, formats, batch, trade) →
ivory statement (word-highlight) → soft-honey counter band (B2B, picture-develops) → journal → close → deep-green footer.
Floating decorative hexagons were removed; the honeycomb ground stays.
