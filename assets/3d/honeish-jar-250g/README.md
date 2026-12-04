# HONEISH 250 g hex jar — five flavours

Approved by the owner on 2026-12-05: natural daylight scene + label "Honey is the ink" on a forest band.

- `renders/honeish-jar-250g-<flavour>.png` — final renders, 1400 × 1750: original, ginger, lemon, cinnamon, cardamom;
  `renders/honeish-jar-250g-range.png` — the five side by side
- `honeish-jar-250g-<flavour>.blend` — full scene per flavour; `honeish-jar-250g-<flavour>.glb` — jar only, for web/AR
- `label/label.html` — label artwork. `label/flavours/<flavour>.png` = print art per flavour, `label/label-foil.png` = gold-foil
  mask (rules). Flavour names and colours come from the catalogue (`services/api/app/cli.py` FLAVOURS), each colour lifted
  35 % toward ivory so it reads on the forest band.
  - Idea: HONEISH is knocked out of the label so the honey fills the letters (print: ink on clear BOPP, letters left clear).
  - One letter group per face, HO | NEI | SH, so no letter bends over a glass corner (checked: > 40 px clear of each fold).
  - Forest band (#263D30) chosen over ivory because the gold honey letters stand out far more on it.
  - URL options: `?dark`, `?flavour=Ginger&flav=%23CE997A`, `?foil`, `?ol` (forest keyline variant).
  - `label/concepts/` — the four directions shown (A–D); `process/labels/` — comparisons.
- `env/` — Poly Haven CC0 assets (see `env/SOURCE.txt`): `sunny_vondelpark_2k.hdr` (used), `wood_table_001/` (table and dipper)

## Scene (`--look natural`, default)
Sunlight through park trees from behind the jar, oak table, the project's wooden dipper (`assets/3d/export/dipper.glb`)
with a honey drip. No reflections on the product (glass and honey reflection strength 0, satin lid). A hidden reflector
card behind the jar, seen only through the honey, lifts it, as honey photographers do. Honey colour checked by
measurement: hue 30–39°, saturation 0.54–0.88 (real amber), not lemon-yellow or salmon.

Rebuild one flavour:
`blender -b -P assets/3d/scripts/hex_jar_250g.py -- --stage final --out <png> --size 1400 --samples 320 --light 0.025 --exposure -0.25 --label-print label/flavours/ginger.png --name honeish-jar-250g-ginger --save`

Earlier rejected looks stay reproducible: `--look studio` (sweep), `--look creative` (glowing pad, honeycomb wall,
splash; `renders/honeish-jar-250g-original-creative.png`, `process/creative/`). `process/natural/` holds the natural-look
iteration loop. `honeish-jar-250g.blend/.glb` and `renders/honeish-jar-250g-original-natural.png` are superseded by the
per-flavour files.

Real-world scale: 58 mm across flats, 67 mm across corners, ~108 mm tall with lid; label 50 mm tall.
