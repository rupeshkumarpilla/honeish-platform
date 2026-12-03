# HONEISH design direction — SnapCard-led (2026-12-03)

## Product facts used (owner-confirmed)
SnapCard: flat single-serve honey card (~0.55:1, rounded top corners, flat sealed foot), **12 g**, **breaks in half at its
middle line and the honey comes out**, counter-top dispenser box of **15**. Tagline **"Nature's Promise"**. No purity/raw,
health, certification or nutrition claims. Five flavours remain **proposed**; packaging labelled **concept**.

## Three directions developed
| | A. "Snap, on the page" (selected) | B. "Golden hour botanical" | C. "Field notes" |
|---|---|---|---|
| Concept | The card is the hero object: big, on the page's own ivory ground; the forest film then shows it breaking open | Cinematic dark forest world; live 3D card with simulated honey flowing; scroll-driven camera through the box | Typography-led editorial magazine; SnapCard explained in diagrams and essays |
| Colour | Ivory 45 % · forest film/bands 25 % · white cards · gold on the card, actions, one honey band | Forest-black 70 %, gold light | Ivory paper, ink, gold rules |
| Type | Bodoni Moda display (thin, large) + Hanken Grotesk facts | Bodoni over imagery | Bodoni-led, large pull quotes |
| Navigation | Existing 4 grouped menus; "SnapCard" first in *Honey* | Minimal overlay menu | Index-style |
| Hero | Taste-dealt *product* hero: head row (h1 left, lead + 2 actions right), render spanning the wrap | Full-screen WebGL scene | Headline only |
| Product | 3D renders (Blender): box of 15, one card broken with honey, five flavours fanned | Real-time 3D + liquid sim | Diagrams/illustration |
| Motion | Hero enters once; scroll film scrubs the break sequence; dealt moments: word-highlight, picture-develops | Continuous camera, particles | Minimal |
| Mobile | Same order, stacked; renders resized; film degrades to 16 views on slow data | Heavy GPU, likely static fallback | Good |
| A11y / perf | No WebGL; images + one rAF loop paused off-screen; reduced motion rests | Highest risk (INP, battery, CLS) | Best |

## Evaluation (Taste Skill criteria)
| Criterion | A | B | C |
|---|---|---|---|
| Brand differentiation | High (the break is the story) | High | Medium |
| Product visibility | **Highest** (product big, a new view each section) | High but behind effects | Low |
| Premium positioning | High | High | High |
| UX clarity / journeys | High (consumer + B2B CTAs in hero, counter band) | Medium | Medium |
| Taste rules for a product brand | Fits (product hero, dealt moments, no shader) | Breaks ("effects/scenes only for tech") | Fits but no product |
| Performance & a11y | Strong | Weak on phones | Strong |
| Feasibility | Uses existing film + Blender pipeline | New WebGL stack | Easy |

**Selected: A.** Strongest mix of product storytelling, premium calm, speed and accessibility; B's drama is reused only
inside the forest film; C's typographic restraint informs the statement moment.

## Implementation map
- Hero: `app/[locale]/page.tsx` (`.snap-hero`), render `public/renders/site/snapcard-hero*.webp`.
- Film: `components/story/ProductFilm.tsx` — chapter 1 scrubs `renders/site/snap/` (break sequence), chapter 2 turns
  `story/snapcard-original-*`, then flavours → formats (four, SnapCard first) → batch → trade.
- Moments (dealt by Taste Skill `moments.mjs`): `components/story/Moments.tsx` — `WordHighlight`, `Develop`.
- B2B: `.counter-band` (soft-honey ground) with `snapcard-counter*.webp`.
- Catalogue: family `snapcard` (seed), 5 products, turntables `renders/site/spin/snapcard-<flavour>-NN.webp`.
- 3D source: `assets/3d/scripts/snapcard.py` (procedural Blender), artwork `assets/3d/snapcard/labels.html` → `tex/`.
