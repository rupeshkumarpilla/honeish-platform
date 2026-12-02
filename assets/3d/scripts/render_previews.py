"""Renders concept stills for each model (used as no-WebGL fallbacks and DAM thumbnails).
    blender -b --factory-startup --python assets/3d/scripts/render_previews.py -- --out <dir> [--size 900] [--samples 64]"""
import math, sys
from pathlib import Path
import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
OUT = Path(A[A.index("--out") + 1]); OUT.mkdir(parents=True, exist_ok=True)
SIZE = int(A[A.index("--size") + 1]) if "--size" in A else 900
SAMPLES = int(A[A.index("--samples") + 1]) if "--samples" in A else 64
SRC = Path(__file__).resolve().parents[1] / "source"
TONES = {"original": "#C99536", "ginger": "#B96B43", "lemon": "#D3B84F", "cinnamon": "#965C47", "cardamom": "#7E8A5A"}

def hexlin(h):
    c = [int(h.lstrip("#")[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

def setup(name):
    bpy.ops.wm.open_mainfile(filepath=str(SRC / f"{name}.blend"))
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    try:
        bpy.context.preferences.addons["cycles"].preferences.compute_device_type = "METAL"
        bpy.context.preferences.addons["cycles"].preferences.get_devices()
        for d in bpy.context.preferences.addons["cycles"].preferences.devices: d.use = True
        sc.cycles.device = "GPU"
    except Exception: pass
    sc.render.resolution_x = sc.render.resolution_y = SIZE
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "AgX"
    meshes = [o for o in sc.objects if o.type == "MESH"]
    mn = Vector((min(v[i] for o in meshes for v in [o.matrix_world @ Vector(c) for c in o.bound_box]) for i in range(3)))
    mx = Vector((max(v[i] for o in meshes for v in [o.matrix_world @ Vector(c) for c in o.bound_box]) for i in range(3)))
    center, size = (mn + mx) / 2, max((mx - mn).length, 1e-3)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 70
    d = size * 2.4
    cam.location = center + Vector((d * 0.75, -d * 0.95, d * 0.38))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    for loc, energy, col in (((1.5, -1, 2), 400, (1, 0.93, 0.8)), ((-2, 1.5, 1), 150, (1, 0.75, 0.45)), ((0, 2, 0.6), 250, (1, 0.8, 0.5))):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); sc.collection.objects.link(l)
        l.data.energy, l.data.color, l.data.size = energy * size ** 2 * 4, col, size * 2
        l.location = center + Vector(loc) * size * 2.2
        l.rotation_euler = (center - l.location).to_track_quat("-Z", "Y").to_euler()
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.02, 0.01, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    return sc

for name in ("jar", "stick-tube", "portion-box", "bee", "dipper"):
    tones = TONES if name in ("jar", "stick-tube", "portion-box") else {"original": None}
    for tone, hexv in tones.items():
        sc = setup(name)
        if hexv and "Label" in bpy.data.materials:
            p = bpy.data.materials["Label"].node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*hexlin(hexv), 1)
        sc.render.filepath = str(OUT / f"{name}-{tone}.png")
        bpy.ops.render.render(write_still=True)
        print("HONEISH_RENDER", sc.render.filepath)
