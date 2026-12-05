# HONEISH 250 g hex jar — five flavours

Approved by the owner on 2026-12-05: natural daylight scene, forest-band label. Label v4 "Three panels" (2026-12-05)
replaced v3 "Honey is the ink" because the owner did not want the brand name split across faces.

- `renders/honeish-jar-250g-<flavour>.png` — final renders, 1400 × 1750: original, ginger, lemon, cinnamon, cardamom;
  `renders/honeish-jar-250g-range.png` — the five side by side
- `honeish-jar-250g-<flavour>.blend` — full scene per flavour; `honeish-jar-250g-<flavour>.glb` — jar only, for web/AR
- `label/label.html` — label artwork (2400 × 1200 px over the three front faces, 800 px = 33.5 mm each, 24 px = 1 mm).
  `label/flavours/<flavour>.png` = print art per flavour (`?flavour=ginger`), `label/label-foil.png` = gold-foil mask
  (`?foil`, the rules only). Nothing crosses a glass fold.
  - Front face: HONEISH as the site's wordmark (honeycomb-H logo + ONEISH, Bodoni Moda 700), NATURE'S PROMISE, flavour
    in italic, descriptor, veg mark, NET WT. 250 g. Ivory and gold on forest (#263D30) so the name stands out.
  - Left face: ingredients, nutrition information per 100 g, storage and infant advisory.
  - Right face: FSSAI licence, manufacturer, batch / mfd. / best before, MRP, customer care, barcode.
  - **Assumed for the mock-up, owner to confirm before print:** ingredient percentages for the flavoured honeys,
    best before 24 months. Licence, address, phone, email, MRP and barcode digits are X-ed placeholders. Nutrition is
    typical published values for honey (not lab-tested). Flavour colours come from the catalogue
    (`services/api/app/cli.py` FLAVOURS), lifted 35 % toward ivory.
  - `label/concepts/` — earlier directions (A–D, `v3-split-name.html`); `process/labels/` — comparisons.
- `env/` — Poly Haven CC0 assets (see `env/SOURCE.txt`): `sunny_vondelpark_2k.hdr` (used), `wood_table_001/` (table and dipper)

## Scene (`--look natural`, default)
Sunlight through park trees from behind the jar, oak table, the project's wooden dipper (`assets/3d/export/dipper.glb`)
with a honey drip. No reflections on the product (glass and honey reflection strength 0, satin lid). A hidden reflector
card behind the jar, seen only through the honey, lifts it, as honey photographers do. Honey colour checked by
measurement: hue 30–39°, saturation 0.54–0.88 (real amber), not lemon-yellow or salmon.

Labels: open `label/label.html?flavour=<f>` in headless Chrome at 2400 × 1200 with a transparent background
(`--default-background-color=00000000 --virtual-time-budget=8000 --allow-file-access-from-files --screenshot`).

Rebuild one flavour:
`blender -b -P assets/3d/scripts/hex_jar_250g.py -- --stage final --out <png> --size 1400 --samples 320 --light 0.025 --exposure -0.25 --label-print label/flavours/ginger.png --name honeish-jar-250g-ginger --save`

Website images: render `hero.png` (1600), `still-<f>.png` (900) and `spin-<f>-{n}.png` (720, `--turns 16`) with
`--cutout --no-props --square --lens 160`, then `uv run --no-project --with pillow python assets/3d/scripts/jar_web_assets.py <dir>`
(writes the hero, stills, turntables and lineup into `apps/web/public/renders/site/` and the range sheet here).

Flavour ingredients (home-page flavour showcase): `--ingredients <flavour> --lens 105` adds the flavour's ingredients
beside and behind the jar (`assets/3d/scripts/jar_ingredients.py`): honeycomb (Original), ginger root, lemons,
cinnamon quills, green cardamom. Lemon and ginger are Poly Haven CC0 scans (`env/props/`, see `env/SOURCE.txt`); comb,
quills and pods are modelled in the script. A front fill light is linked to the ingredients only, so the jar keeps its
approved light. Render `scene-<f>.png` at 1600 px with `--cutout --no-props --square`, then run `jar_web_assets.py`.

Earlier rejected looks stay reproducible: `--look studio` (sweep), `--look creative` (glowing pad, honeycomb wall,
splash; `renders/honeish-jar-250g-original-creative.png`, `process/creative/`). `process/natural/` holds the natural-look
iteration loop. `honeish-jar-250g.blend/.glb` and `renders/honeish-jar-250g-original-natural.png` are superseded by the
per-flavour files.

Real-world scale: 58 mm across flats, 67 mm across corners, ~108 mm tall with lid; label 50 mm tall.
