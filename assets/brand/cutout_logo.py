"""Cut the honeycomb H and bee out of the owner's reference image (transparent background).

Removes the cream background, the hexagon ring, the dotted heart trail and the corner watermark by keeping only the
largest connected shape (H + bee, joined by the bee's legs) and filling holes (translucent wings).
Run: uv run --no-project --with pillow --with numpy --with scipy python assets/brand/cutout_logo.py
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "assets/brand/source/honeish-logo-reference.webp"
OUT = ROOT / "apps/web/public/brand"
BG = np.array([253, 237, 210])

im = Image.open(SRC).convert("RGB")
a = np.asarray(im).astype(float)
dist = np.sqrt(((a - BG) ** 2).sum(-1))

mx, mn = a.max(-1), a.min(-1)
sat = (mx - mn) / np.maximum(mx, 1)
val = mx / 255
yy, xx = np.mgrid[: a.shape[0], : a.shape[1]]
bee_zone = (xx > 1120) & (xx < 1560) & (yy < 560)
honey = (sat > 0.45) & (dist > 40)                 # wax, honey, bee yellow
dark = val < 0.62                                   # bee stripes, eyes, legs, antennae, deep cells
wings = bee_zone & (yy < 340) & (sat < 0.11) & (val > 0.85)      # translucent white wings (background cream is sat ~0.17)
veins = bee_zone & (yy < 340) & (sat > 0.24) & (val < 0.88)     # wing outlines and veins
solid = honey | dark | wings | veins
lab, n = ndi.label(solid)
sizes = ndi.sum(solid, lab, range(1, n + 1))
keep = lab == (1 + int(np.argmax(sizes)))           # H + bee (joined by the bee's legs)
for i in np.argsort(-sizes)[1:40]:                  # detached bee parts (wing tips, antenna balls) inside the bee zone
    comp = lab == (i + 1)
    if sizes[i] > 60 and (comp & bee_zone).sum() == sizes[i]:
        keep |= comp
keep = ndi.binary_fill_holes(ndi.binary_closing(keep, iterations=2))
# leftover background trapped between the bee's legs and the honey (large pale patches only, not honey highlights)
bl, bn = ndi.label(keep & (dist < 22) & bee_zone & (yy >= 330) & (yy < 500))
for i in range(1, bn + 1):
    comp = bl == i
    if comp.sum() > 250 and sat[comp].mean() < 0.2:       # cream background, not pale honey
        keep &= ~ndi.binary_dilation(comp, iterations=2)
# soft cast shadow under the feet: only strongly saturated wax survives at the bottom
# cast shadow under the feet: per column, drop everything below the feet's dark bottom outline
low = (val < 0.72) & (yy > 1450) & (yy < 1620)
has = low.any(0)
last = np.where(has, a.shape[0] - 1 - np.argmax(low[::-1], 0), a.shape[0])
keep &= ~((yy > 1450) & (yy > last[None, :] + 3))
keep &= ~((yy > 1450) & ~has[None, :] & (sat < 0.5))   # foot edges without an outline: drop pale shadow only
lab2, n2 = ndi.label(keep)
keep = lab2 == (1 + int(np.argmax(ndi.sum(keep, lab2, range(1, n2 + 1)))))

# wings: translucent panes. Model the background's soft vignette with a quadratic fit, then give wing pixels an alpha
# proportional to how far they differ from it; keep only wing pieces touching the bee (drops the motion lines).
bgpx = ~ndi.binary_dilation(keep, iterations=25) & (dist < 30)
ys, xs = yy[bgpx][::40] / 2000, xx[bgpx][::40] / 2000
A = np.stack([np.ones_like(xs), xs, ys, xs * xs, ys * ys, xs * ys], 1)
Y, X = yy / 2000, xx / 2000
bgfit = np.dstack([sum(c * t for c, t in zip(np.linalg.lstsq(A, a[..., ch][bgpx][::40], rcond=None)[0],
                                                 [1, X, Y, X * X, Y * Y, X * Y])) for ch in range(3)])
dloc = np.sqrt(((a - bgfit) ** 2).sum(-1))
wz = bee_zone & (yy < 340)
wl, wn = ndi.label(ndi.binary_closing(wz & (dloc > 7), iterations=2))
touch = ndi.binary_dilation(keep & ~wz, iterations=4)
wing_mask = np.zeros_like(keep)
for i in range(1, wn + 1):
    comp = wl == i
    if (comp & touch).any() or (comp & keep).sum() > 400:
        wing_mask |= comp
wing_mask = ndi.binary_fill_holes(ndi.binary_closing(wing_mask, iterations=2)) & wz
wing_alpha = np.clip((dloc - 4) / 22, 0, 1)

# clean edges: drop the 1-2 px cream fringe and recolour edge pixels from the solid colour just inside
body = keep
inner = ndi.binary_erosion(body, iterations=3)
_, (iy, ix) = ndi.distance_transform_edt(~inner, return_indices=True)
a = np.where((body & ~inner)[..., None], a[iy, ix], a)
alpha = np.clip(ndi.gaussian_filter(ndi.binary_erosion(body, iterations=1).astype(float), 0.9) * 1.7 - 0.35, 0, 1)
alpha = np.maximum(alpha, np.where(wing_mask & ~body, wing_alpha, 0))
rgba = np.dstack([a, alpha * 255]).astype(np.uint8)
img = Image.fromarray(rgba, "RGBA")
img = img.crop(img.getbbox())
print("cut-out size", img.size)

OUT.mkdir(parents=True, exist_ok=True)
for h, name in [(240, "honeish-logo.webp")]:
    w = round(img.width * h / img.height)
    img.resize((w, h), Image.LANCZOS).save(OUT / name, "WEBP", quality=90, method=6)
img.resize((round(img.width * 1000 / img.height), 1000), Image.LANCZOS).save(ROOT / "assets/brand/honeish-logo-1000.png")

# compact mark (no bee) for the favicon: the H below the bee
H_TOP = int(0.235 * img.height)
mark = img.crop((0, H_TOP, img.width, img.height))
mark = mark.crop(mark.getbbox())
side = max(mark.size)
sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
sq.paste(mark, ((side - mark.width) // 2, (side - mark.height) // 2))
sq.resize((256, 256), Image.LANCZOS).save(ROOT / "apps/web/app/icon.png")
sq.resize((180, 180), Image.LANCZOS).save(ROOT / "apps/web/app/apple-icon.png")
mark.resize((round(mark.width * 120 / mark.height), 120), Image.LANCZOS).save(OUT / "honeish-mark.webp", "WEBP", quality=90)
print("logo ratio", img.width / img.height, "mark ratio", mark.width / mark.height)
