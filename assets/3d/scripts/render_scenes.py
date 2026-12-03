"""Photoreal still renders for the website (no WebGL on the site): hero, flavour line-up, formats trio and per-product
turntable frames. Uses the concept models in assets/3d/source.

    blender -b --factory-startup --python assets/3d/scripts/render_scenes.py -- --out <dir> [--only hero,lineup,formats,spin]
        [--samples 128] [--spin-samples 40] [--spin-size 720] [--frames 16]
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
arg = lambda k, d: A[A.index(k) + 1] if k in A else d  # noqa: E731
OUT = Path(arg("--out", "renders")).resolve()
ONLY = set(arg("--only", "hero,lineup,formats,spin").split(","))  # also: story
SAMPLES = int(arg("--samples", "128"))
SPIN_SAMPLES = int(arg("--spin-samples", "40"))
SPIN_SIZE = int(arg("--spin-size", "720"))
FRAMES = int(arg("--frames", "16"))
SCALE = float(arg("--scale", "1"))
SRC = Path(__file__).resolve().parents[1] / "source"
FLAVOURS = {"original": ("#C99536", "#E9A23B"), "ginger": ("#B96B43", "#D98A2E"), "lemon": ("#D3B84F", "#F0B845"),
            "cinnamon": ("#965C47", "#C97A2A"), "cardamom": ("#7E8A5A", "#DDA03A")}
for sub in ("", "spin"):
    (OUT / sub).mkdir(parents=True, exist_ok=True)


def lin(h):
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def bsdf(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def new_scene(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = "GPU"
    except Exception:  # noqa: BLE001 - CPU fallback
        pass
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.quality = 86
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.05, 0.03, 0.015, 1)
    bg.inputs[1].default_value = 0.5
    return sc


def light(sc, name, loc, energy, color, size, target=(0, 0, 0.6)):
    lt = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    sc.collection.objects.link(lt)
    lt.data.energy, lt.data.color, lt.data.size = energy, color, size
    lt.location = loc
    lt.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def studio(sc, scale=1.0, target=(0, 0, 0.6)):
    s = scale
    light(sc, "key", (2.2 * s, -2.6 * s, 3.0 * s), 900 * s * s, (1, 0.93, 0.82), 2.2 * s, target)
    light(sc, "rim", (-2.6 * s, 2.2 * s, 1.6 * s), 1200 * s * s, (1, 0.72, 0.38), 1.4 * s, target)  # backlight through honey
    light(sc, "fill", (-2.8 * s, -1.6 * s, 1.2 * s), 220 * s * s, (1, 0.86, 0.7), 3.0 * s, target)


def camera(sc, loc, target, lens=70):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.lens = lens
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    return cam


def append(model, flavour="original", scale=10.0, loc=(0, 0, 0), rot_z=0.0):
    """Append a concept model (authored in metres) scaled ×10 to decimetre-ish scene units; tint label + honey."""
    before = set(bpy.data.objects)
    with bpy.data.libraries.load(str(SRC / f"{model}.blend"), link=False) as (src, dst):
        dst.objects = list(src.objects)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        bpy.context.scene.collection.objects.link(o)
    root = next(o for o in new if o.parent is None and o.type == "EMPTY")
    root.scale = (scale, scale, scale)
    root.location = loc
    root.rotation_euler.z = rot_z
    label, honey = FLAVOURS[flavour]
    for o in new:
        if o.type != "MESH":
            continue
        for i, slot in enumerate(o.material_slots):
            m = slot.material
            if m is None:
                continue
            base = m.name.split(".")[0]
            if base in ("Label", "Honey"):
                m2 = m.copy()
                bsdf(m2).inputs["Base Color"].default_value = (*lin(label if base == "Label" else honey), 1)
                o.material_slots[i].material = m2
    return root, {o.name.split(".")[0]: o for o in new}


def honey_stream(start, end, radius=0.035):
    """A falling ribbon of honey as a beveled curve that thins towards the surface, with a soft coil where it lands."""
    honey = bpy.data.materials.new("HoneyStream")
    honey.use_nodes = True
    p = bsdf(honey)
    p.inputs["Base Color"].default_value = (*lin("#E9A23B"), 1)
    p.inputs["Roughness"].default_value = 0.06
    p.inputs["Transmission Weight"].default_value = 0.8
    p.inputs["IOR"].default_value = 1.49
    p.inputs["Coat Weight"].default_value = 0.5
    curve = bpy.data.curves.new("stream", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 6
    spline = curve.splines.new("BEZIER")
    pts = [Vector(start), Vector(start).lerp(Vector(end), 0.5) + Vector((-0.01, 0.0, 0)), Vector(end)]
    spline.bezier_points.add(len(pts) - 1)
    for bp, co, r in zip(spline.bezier_points, pts, (1.0, 0.55, 0.42), strict=True):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = r
    ob = bpy.data.objects.new("HoneyStream", curve)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(honey)
    # small coil of honey on the surface
    bpy.ops.mesh.primitive_torus_add(major_radius=radius * 1.4, minor_radius=radius * 0.7, location=end)
    coil = bpy.context.active_object
    coil.scale.z = 0.45
    coil.data.materials.append(honey)
    bpy.ops.object.shade_smooth()
    return ob


def render(sc, name):
    sc.render.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)
    print("HONEISH_RENDER", name, flush=True)


# ------------------------------------------------------------------ hero: open jar, honey pouring in, dipper, bees
if "hero" in ONLY:
    sc = new_scene(int(1500 * SCALE), int(1700 * SCALE), SAMPLES)
    studio(sc, 1.0, (0, 0, 0.7))
    jar, parts = append("jar", "original")
    lid = parts["Jar_Lid"]
    lid.location = (0.085, 0.035, 0.009)  # resting on the table beside the jar (local metres)
    lid.rotation_euler = (0, 0, 0.4)
    honey_stream((0.02, -0.01, 3.4), (0.0, 0.0, 0.89), radius=0.05)
    dip, _ = append("dipper", "original", loc=(-0.55, -0.55, 0.06), rot_z=0.9)
    dip.rotation_euler.x = math.radians(84)
    camera(sc, (2.6, -4.6, 2.0), (0.0, 0.0, 1.0), lens=58)
    render(sc, "hero-pour.webp")

# ------------------------------------------------------------------ flavour line-up (five 500 g jars)
if "lineup" in ONLY:
    sc = new_scene(int(2200 * SCALE), int(1100 * SCALE), SAMPLES)
    studio(sc, 1.6, (0, 0, 0.6))
    for i, f in enumerate(FLAVOURS):
        x = (i - 2) * 1.05
        append("jar", f, loc=(x, abs(i - 2) * 0.35, 0), rot_z=(i - 2) * -0.18)
    camera(sc, (0.0, -10.5, 2.6), (0, 0.35, 0.62), lens=60)
    render(sc, "lineup-flavours.webp")

# ------------------------------------------------------------------ formats trio
if "formats" in ONLY:
    sc = new_scene(int(2000 * SCALE), int(1200 * SCALE), SAMPLES)
    studio(sc, 1.4, (0, 0, 0.8))
    append("jar", "original", loc=(-1.25, 0.1, 0), rot_z=0.3)
    append("stick-tube", "ginger", loc=(0.05, 0.25, 0), rot_z=0.5)
    append("portion-box", "lemon", loc=(1.45, 0.0, 0), rot_z=-0.45)
    camera(sc, (0.3, -9.0, 3.0), (0.15, 0.1, 0.95), lens=58)
    render(sc, "formats-trio.webp")

# ------------------------------------------------------------------ turntables: FRAMES views per model × flavour
if "spin" in ONLY:
    for model, cam_loc, target in (("jar", (0, -3.9, 1.5), (0, 0, 0.62)),
                                   ("stick-tube", (0, -5.2, 2.0), (0, 0, 1.05)),
                                   ("portion-box", (0, -4.4, 2.4), (0, 0, 0.32))):
        for f in FLAVOURS:
            sc = new_scene(SPIN_SIZE, SPIN_SIZE, SPIN_SAMPLES)
            studio(sc, 1.0, target)
            root, _ = append(model, f)
            camera(sc, cam_loc, target, lens=62)
            for k in range(FRAMES):
                root.rotation_euler.z = 2 * math.pi * k / FRAMES
                render(sc, f"spin/{model}-{f}-{k:02d}.webp")
# ------------------------------------------------------------------ story: smooth 48-angle sequences for the scroll film
if "story" in ONLY:
    story_frames = int(arg("--story-frames", "48"))
    story_size = int(arg("--story-size", "900"))
    (OUT / "story").mkdir(parents=True, exist_ok=True)
    jobs = [("jar", f) for f in FLAVOURS] + [("stick-tube", "ginger"), ("portion-box", "lemon")]
    cams = {"jar": ((0, -3.9, 1.5), (0, 0, 0.62)), "stick-tube": ((0, -5.2, 2.0), (0, 0, 1.05)),
            "portion-box": ((0, -4.4, 2.4), (0, 0, 0.32))}
    for model, f in jobs:
        sc = new_scene(story_size, story_size, SPIN_SAMPLES)
        cam_loc, target = cams[model]
        studio(sc, 1.0, target)
        root, _ = append(model, f)
        camera(sc, cam_loc, target, lens=62)
        for k in range(story_frames):
            root.rotation_euler.z = 2 * math.pi * k / story_frames
            render(sc, f"story/{model}-{f}-{k:02d}.webp")
print("HONEISH_SCENES_DONE")
