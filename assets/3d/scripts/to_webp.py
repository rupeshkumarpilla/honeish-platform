"""PNG -> WEBP (quality 82) for web delivery. blender -b --python to_webp.py -- <src_dir> <dest_dir>"""
import sys
from pathlib import Path
import bpy
a = sys.argv[sys.argv.index("--") + 1:]
src, dst = Path(a[0]), Path(a[1]); dst.mkdir(parents=True, exist_ok=True)
for f in sorted(src.glob("*.png")):
    im = bpy.data.images.load(str(f))
    im.file_format = "WEBP"
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "WEBP"; sc.render.image_settings.quality = 82; sc.render.image_settings.color_mode = "RGBA"
    im.save_render(str(dst / (f.stem + ".webp")), scene=sc)
    print("HONEISH_WEBP", f.stem)
