"""Publish SnapCard renders to the website: crop stills to the product (transparent margins removed, small even pad),
write responsive sizes, copy frame sequences. Run with the API venv (Pillow):
  uv run --directory services/api python ../../assets/3d/snapcard/publish.py <render-dir>
"""
import shutil
import sys
from pathlib import Path

from PIL import Image

SRC = Path(sys.argv[1]).resolve()
DST = Path(__file__).resolve().parents[3] / "apps" / "web" / "public" / "renders" / "site"


def crop(name: str, widths: dict[str, int], pad: float = 0.09) -> None:
    im = Image.open(SRC / name).convert("RGBA")
    box = im.getchannel("A").point(lambda a: 255 if a > 200 else 0).getbbox()  # solid product, not faint shadow
    w, h = box[2] - box[0], box[3] - box[1]
    p = int(max(w, h) * pad)
    im = im.crop((max(0, box[0] - p), max(0, box[1] - p), min(im.width, box[2] + p), min(im.height, box[3] + p)))
    # feather the edges: the floor shadow reaches the frame and would show as a hard-edged slab on the page
    from PIL import ImageDraw, ImageFilter
    f = int(min(im.size) * 0.07)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rectangle((f, f, im.width - f, im.height - f), fill=255)  # every edge fades: no hard shadow line
    mask = mask.filter(ImageFilter.GaussianBlur(f / 2))
    a = Image.composite(im.getchannel("A"), Image.new("L", im.size, 0), mask)
    im.putalpha(a)
    for out, width in widths.items():
        r = im if im.width <= width else im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        r.save(DST / out, "WEBP", quality=84, method=6)
        print(out, r.size, f"{(DST / out).stat().st_size // 1024} KB")


crop("snapcard-hero.webp", {"snapcard-hero.webp": 2200, "snapcard-hero-1200.webp": 1200})
crop("snapcard-hero-m.webp", {"snapcard-hero-m.webp": 900})
crop("snapcard-counter.webp", {"snapcard-counter.webp": 1600, "snapcard-counter-900.webp": 900})
for sub in ("story", "snap", "spin"):
    (DST / sub).mkdir(exist_ok=True)
    n = 0
    for f in sorted((SRC / sub).glob("snapcard-*.webp")):
        shutil.copy2(f, DST / sub / f.name)
        n += 1
    print(sub, n, "frames")
