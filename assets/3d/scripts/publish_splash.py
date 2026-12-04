"""Publish honey_splash.py renders for the website: one shared crop for all frames (no jitter while turning),
max 1100 px, lossy WebP with alpha → apps/web/public/renders/site/splash/splash-NN.webp.

  uv run --no-project --with pillow python assets/3d/scripts/publish_splash.py <render dir>
"""

import sys
from pathlib import Path

from PIL import Image

src = Path(sys.argv[1])
out = Path(__file__).resolve().parents[3] / "apps/web/public/renders/site/splash"
out.mkdir(parents=True, exist_ok=True)
frames = sorted(src.glob("splash-*.png"))
assert frames, f"no frames in {src}"
ims = [Image.open(f).convert("RGBA") for f in frames]
boxes = [im.getbbox() for im in ims]
x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
pad = int(0.03 * max(x1 - x0, y1 - y0))
crop = (max(0, x0 - pad), max(0, y0 - pad), min(ims[0].width, x1 + pad), min(ims[0].height, y1 + pad))
total = 0
for f, im in zip(frames, ims):
    c = im.crop(crop)
    if max(c.size) > 1100:
        k = 1100 / max(c.size)
        c = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS)
    dst = out / f.with_suffix(".webp").name
    c.save(dst, "WEBP", quality=82, method=6)
    total += dst.stat().st_size
print(f"published {len(frames)} frames {c.size} to {out} ({total // 1024} KB total)")
