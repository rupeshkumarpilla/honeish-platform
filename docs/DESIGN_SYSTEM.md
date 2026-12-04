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

## Direction H (public website, chosen by the owner 2026-12-04)
Inspired by the principles (not the branding) of dialedcoffee.com, which the owner pointed to. Replaces the dark-forest +
honeycomb look and the short-lived Apiary Paper trial. Admin is unchanged. Styles: the "DIRECTION H" block at the end of
`app/globals.css`.
- **Ground:** one flat stone colour `--stone #E7E2D9` on every page; tiles `--stone-2 #DED8CC`, panels `--stone-3`.
  No textures, no honeycomb.
- **Type:** huge uppercase headlines in Inter Tight 500 (`--f-caps`, `.h-display`, page-head h1s) with tight tracking;
  Bodoni Moda stays for secondary headings, product names and the footer wordmark; Hanken Grotesk for text.
  `:icon:` tokens in the copy are not drawn (`components/site/Txt.tsx`); functional icons stay.
- **Header:** translucent stone, menus left, logo + HONEISH centred, tools right (≥ 960 px).
- **Buttons:** pills — ink `#1B1A17` on stone, outlined secondary; cream pills on honey bands.
- **Honey bands:** the former dark sections (story, B2B head, flavour explorer) are an amber radial
  (`--band-1/2/3`) with cream text.
- **Home:** hero headline with the honey-pour render and drifting bees (renders of the owner's bee model,
  `public/renders/site/bee/`, from `assets/3d/scripts/render_bee.py`; decorative, static under reduced motion);
  full-colour flavour showcase (`components/home/FlavourShowcase.tsx`, colour from each flavour's catalogue accent,
  thumbnails switch flavour); four collection tiles; a dark details list of the remaining chapters; journal.
- **Footer:** stone, link columns, large logo, giant HONEISH wordmark.
- **Contrast (computed):** ink on stone 13.5:1, secondary text 6.1:1; on honey bands and every flavour colour, cream
  text ≥ 4.8:1 and soft cream ≥ 4.5:1 at the brightest point of the gradient; axe checks pass (e2e suite).
- **Glass jar (2026-12-04):** the owner's jar model (FBX: glass, honey, gold lid) with a clear-film label — gold-foil
  HONEISH wordmark, bee mark, flowering sprigs and sparkles; flavour name and "HONEY" in cream ink; flower centres in the
  flavour's catalogue colour; no weight or claims. Artwork `assets/3d/jar-label/label.html` → `tex/`; scene and renders
  `assets/3d/scripts/jar_label.py` (hero with the CC0 honey dipper, lineup, stills, 16-frame turntables). Renders replace
  the old jar images in `public/renders/site/` (edges feathered, lossless alpha). Old 48-frame jar "story" sequences are
  no longer used.
- **Open:** the bee model came from an AI generator (Meshy); its licence for commercial use is unconfirmed. The jar FBX's
  source and licence are unconfirmed. The supplied splash .blend was reviewed and not used (a thin-liquid splash reads
  unlike honey).

## Applied to
Website (header, hero film, catalogue, product page, cart, checkout, account, footer, mobile menu), favicon/monogram
(`app/icon.svg`), honey drip, 3D film glow colour, admin (sidebar, KPIs, charts, chips, alerts). Product renders are
unchanged image assets.

## Logo (2026-12-03)
The owner's own image: honeycomb **H** with honey dripping from both tops and a bee perched on the right leg, cut out of
`assets/brand/source/honeish-logo-reference.webp` with a transparent background (hexagon ring, heart trail, cast shadow
and watermark removed) by `assets/brand/cutout_logo.py` → `public/brand/honeish-logo.webp` (header, footer, admin,
packing slip), `honeish-mark.webp` (H only) and the favicons `app/icon.png` / `app/apple-icon.png` (H only, also the
structured-data logo). Used through `Monogram` in `components/site/Wordmark.tsx`. Header: 46 px, 36 px ≤ 480 px,
32 px ≤ 380 px. Raster, so keep it at these sizes; a vector redraw was tried and rejected by the owner.
