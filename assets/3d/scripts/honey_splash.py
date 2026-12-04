"""Render the owner's supplied splash (Downloads/splash_blend.rar → assets/3d/work/splash/, git-ignored) as HONEY:
thick amber transmission + volume absorption, studio light, transparent background.

  blender -b assets/3d/work/splash/splash_blend.blend -P assets/3d/scripts/honey_splash.py -- \
      --mesh splash_17 --out <dir> [--frames 24] [--size 1200] [--samples 96] [--still]

--still renders one front view (look test); otherwise a turntable of --frames angles (frame 0 = front) for the
website's scroll-driven splash. Output: <dir>/splash-NN.png (RGBA).
"""

import argparse
import math
import sys

import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--mesh", default="splash_17")
ap.add_argument("--out", required=True)
ap.add_argument("--frames", type=int, default=24)
ap.add_argument("--size", type=int, default=1200)
ap.add_argument("--samples", type=int, default=96)
ap.add_argument("--still", action="store_true")
a = ap.parse_args(argv)

scene = bpy.context.scene
target = bpy.data.objects[a.mesh]

# keep only the chosen splash, preserving its world orientation (its parent empty carries the import rotation)
bpy.context.view_layer.update()
world_mx = target.matrix_world.copy()
target.parent = None
target.matrix_world = world_mx
for o in list(bpy.data.objects):
    if o is not target:
        bpy.data.objects.remove(o, do_unlink=True)
bpy.context.view_layer.update()

# centre it at the origin, base at z=0
bb = [target.matrix_world @ mathutils.Vector(c) for c in target.bound_box]
lo = mathutils.Vector([min(v[i] for v in bb) for i in range(3)])
hi = mathutils.Vector([max(v[i] for v in bb) for i in range(3)])
size = max(hi - lo)
pivot = bpy.data.objects.new("pivot", None)
scene.collection.objects.link(pivot)
target.location -= mathutils.Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
target.parent = pivot
for p in target.data.polygons:
    p.use_smooth = True

# honey material: dense amber with light scattering inside (thick honey glows, it is not see-through glass)
mat = bpy.data.materials.new("HONEISH honey")
mat.use_nodes = True
nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (0.62, 0.17, 0.006, 1)
bsdf.inputs["Roughness"].default_value = 0.07
bsdf.inputs["IOR"].default_value = 1.49
for name, val in (("Subsurface Weight", 1.0), ("Subsurface Scale", 0.035), ("Coat Weight", 0.6), ("Coat Roughness", 0.03),
                  ("Specular IOR Level", 0.6)):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val
if "Subsurface Radius" in bsdf.inputs:
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.26, 0.03)
target.data.materials.clear()
target.data.materials.append(mat)

# camera: slightly above, framing the splash
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 70
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
h = hi.z - lo.z
cam.location = (0, -size * 3.3, h * 0.5 + size * 0.32)
look = mathutils.Vector((0, 0, h * 0.48))
cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()


def area(name, loc, energy, size_, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.size, ld.color = energy, size_, color
    lo_ = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo_)
    lo_.location = loc
    lo_.rotation_euler = (look - mathutils.Vector(loc)).to_track_quat("-Z", "Y").to_euler()


s = size
area("key", (-s * 2.2, -s * 2.0, s * 2.4), 420 * s * s, s * 2.5, (1.0, 0.93, 0.82))
area("rim", (s * 2.4, s * 1.8, s * 1.6), 520 * s * s, s * 1.5, (1.0, 0.85, 0.6))
area("fill", (s * 1.6, -s * 2.6, s * 0.4), 120 * s * s, s * 3.0, (1.0, 0.97, 0.92))
area("under", (0, 0, -s * 1.2), 160 * s * s, s * 2.0, (1.0, 0.7, 0.3))  # light through the honey from below

world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.88, 0.8, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
scene.world = world

r = scene.render
r.engine = "CYCLES"
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as exc:  # CPU fallback
    print("GPU unavailable:", exc)
scene.cycles.max_bounces = 16
scene.cycles.transmission_bounces = 16
scene.cycles.volume_bounces = 4
r.film_transparent = True
r.resolution_x = r.resolution_y = a.size
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = -0.7

frames = 1 if a.still else a.frames
for i in range(frames):
    pivot.rotation_euler = (0, 0, -2 * math.pi * i / a.frames)
    r.filepath = f"{a.out}/splash-{i:02d}.png"
    bpy.ops.render.render(write_still=True)
    print("FRAME", i)
print("DONE", frames)
