"""HONEISH 250 g hex jar: Blender cut-out renders -> the website's images (and the range sheet).

Run after hex_jar_250g.py has rendered, into one folder, with
  --cutout --no-props --square --lens 160 --label-print label/flavours/<f>.png
  hero.png (1600 px), still-<f>.png (900 px), spin-<f>-NN.png (720 px, --turns 16)
and the five final scenes into honeish-jar-250g/renders/. Then:
  uv run --no-project --with pillow python assets/3d/scripts/jar_web_assets.py <render_dir>

Writes (no baked shadow: the site draws its own):
  apps/web/public/renders/site/hero-jar.webp        1500 x 1700, jar 1080 px tall, centred, bottom at y = 1640
  apps/web/public/renders/site/jar/jar-<f>.webp     900 x 900
  apps/web/public/renders/site/spin/jar-<f>-NN.webp 720 x 720, 16 frames, 00 = front
  apps/web/public/renders/site/lineup-flavours.webp 2044 x 539, the five stills at 70 %, 399 px apart
  apps/web/public/renders/site/flavour/scene-<f>.webp 1400 x 760, jar + ingredients (from scene-<f>.png rendered
      with --ingredients <f> --lens 105, 1600 px), all five cropped to one shared box so the jar never moves
  assets/3d/honeish-jar-250g/renders/honeish-jar-250g-range.png  the five final scenes side by side
"""
import sys
from pathlib import Path

from PIL import Image

FLAVOURS = ["original", "ginger", "lemon", "cinnamon", "cardamom"]
TURNS = 16
REPO = Path(__file__).resolve().parents[3]
SITE = REPO / "apps/web/public/renders/site"
RENDERS = REPO / "assets/3d/honeish-jar-250g/renders"


def bbox(im):
    return im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()


def webp(im, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "WEBP", quality=88, method=6)
    print(path.relative_to(REPO), im.size)


def scenes(src):
    paths = [src / f"scene-{f}.png" for f in FLAVOURS]
    ims = [Image.open(p).convert("RGBA") for p in paths]
    boxes = [bbox(im) for im in ims]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    pad = 24
    x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
    want = 1400 / 760  # widen the shared box to the web frame, centred on the content
    w, h = x1 - x0, y1 - y0
    if w / h < want:
        dw = h * want - w
        x0, x1 = x0 - dw / 2, x1 + dw / 2
    else:
        dh = w / want - h
        y0, y1 = y0 - dh / 2, y1 + dh / 2
    for f, im in zip(FLAVOURS, ims):
        webp(im.crop((round(x0), round(y0), round(x1), round(y1))).resize((1400, 760), Image.LANCZOS), SITE / f"flavour/scene-{f}.webp")


def main(src):
    src = Path(src)
    if (src / "scene-original.png").exists() and not (src / "hero.png").exists():
        scenes(src)  # ingredient scenes only
        return
    # hero: jar scaled to 1080 px tall on a 1500 x 1700 canvas, centred, standing at y = 1640
    hero = Image.open(src / "hero.png").convert("RGBA")
    jar = hero.crop(bbox(hero))
    k = 1080 / jar.height
    jar = jar.resize((round(jar.width * k), 1080), Image.LANCZOS)
    canvas = Image.new("RGBA", (1500, 1700), (0, 0, 0, 0))
    canvas.alpha_composite(jar, (round(750 - jar.width / 2), 1640 - 1080))
    webp(canvas, SITE / "hero-jar.webp")

    lineup = Image.new("RGBA", (2044, 539), (0, 0, 0, 0))
    for i, f in enumerate(FLAVOURS):
        still = Image.open(src / f"still-{f}.png").convert("RGBA")
        webp(still, SITE / f"jar/jar-{f}.webp")
        part = still.crop(bbox(still))
        part = part.resize((round(part.width * 0.7), round(part.height * 0.7)), Image.LANCZOS)
        lineup.alpha_composite(part, (73 + 399 * i, 23))
        for n in range(TURNS):
            webp(Image.open(src / f"spin-{f}-{n:02d}.png").convert("RGBA"), SITE / f"spin/jar-{f}-{n:02d}.webp")
    webp(lineup, SITE / "lineup-flavours.webp")
    if (src / "scene-original.png").exists():
        scenes(src)

    finals = [RENDERS / f"honeish-jar-250g-{f}.png" for f in FLAVOURS]
    if all(p.exists() for p in finals):
        ims = [Image.open(p).convert("RGB") for p in finals]
        h = 550
        ims = [im.resize((round(im.width * h / im.height), h), Image.LANCZOS) for im in ims]
        sheet = Image.new("RGB", (sum(im.width for im in ims), h))
        x = 0
        for im in ims:
            sheet.paste(im, (x, 0))
            x += im.width
        sheet.save(RENDERS / "honeish-jar-250g-range.png")
        print("range", sheet.size)


if __name__ == "__main__":
    main(sys.argv[1])
