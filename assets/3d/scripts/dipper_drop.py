"""Pieces for the home page's "One drop" scroll story: the honey dipper held tip-down (dipper.png) and a single honey
drop (drop.png), both in the same honey material as honey_splash.py, transparent background.

  blender -b -P assets/3d/scripts/dipper_drop.py -- --out <dir> [--samples 96]
"""

import argparse
import math
import sys

import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--samples", type=int, default=96)
a = ap.parse_args(argv)


def honey_material():
    mat = bpy.data.materials.new("HONEISH honey")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.62, 0.17, 0.006, 1)
    bsdf.inputs["Roughness"].default_value = 0.07
    bsdf.inputs["IOR"].default_value = 1.49
    for name, val in (("Subsurface Weight", 1.0), ("Subsurface Scale", 0.035), ("Coat Weight", 0.6),
                      ("Coat Roughness", 0.03), ("Specular IOR Level", 0.6)):
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = val
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.26, 0.03)
    return mat


def setup_render(scene, w, h):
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
    except Exception as exc:
        print("GPU unavailable:", exc)
    r.film_transparent = True
    r.resolution_x, r.resolution_y = w, h
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = -0.7
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.88, 0.8, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    scene.world = world


def lights(scene, target, s):
    for name, loc, energy, size, color in (
        ("key", (-s * 2.2, -s * 2.0, s * 2.4), 420, 2.5, (1.0, 0.93, 0.82)),
        ("rim", (s * 2.4, s * 1.8, s * 1.6), 520, 1.5, (1.0, 0.85, 0.6)),
        ("fill", (s * 1.6, -s * 2.6, s * 0.4), 120, 3.0, (1.0, 0.97, 0.92)),
    ):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size, ld.color = energy * s * s, size * s, color
        ob = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(ob)
        ob.location = mathutils.Vector(loc) + target
        ob.rotation_euler = (target - ob.location).to_track_quat("-Z", "Y").to_euler()


def camera(scene, target, dist, lens=85):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cam = bpy.data.objects.new("cam", cd)
    scene.collection.objects.link(cam)
    cam.location = target + mathutils.Vector((0, -dist, 0))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam


def bounds(objs):
    pts = [o.matrix_world @ mathutils.Vector(c) for o in objs for c in o.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


# ---------------------------------------------------------------- 1) dipper, tip down, slight tilt
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath="assets/3d/export/dipper.glb")
root = next(o for o in bpy.data.objects if o.type == "EMPTY")
wood = next(o for o in bpy.data.objects if o.name == "Dipper")
honey = next(o for o in bpy.data.objects if o.name == "Dipper_Honey")
honey.data.materials.clear()
honey.data.materials.append(honey_material())
bpy.context.view_layer.update()
if bounds([honey])[0].z > bounds([wood])[0].z + 0.01:  # honey end at the top → turn it over
    root.rotation_euler.x += math.pi
root.rotation_euler.y += math.radians(14)
bpy.context.view_layer.update()
lo, hi = bounds([wood, honey])
centre = (lo + hi) / 2
size = max(hi - lo)
setup_render(scene, 700, 1400)
lights(scene, centre, size)
camera(scene, centre, size * 4.2)
scene.render.filepath = f"{a.out}/dipper.png"
bpy.ops.render.render(write_still=True)
tip = bounds([honey])[0]
print("DIPPER", "tip_z", round(tip.z, 4), "lo_z", round(lo.z, 4), "hi_z", round(hi.z, 4))

# ---------------------------------------------------------------- 2) one honey drop (teardrop)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=1)
drop = bpy.context.active_object
for v in drop.data.vertices:
    z = v.co.z
    if z > 0:  # pull the top into a point
        k = (1 - z) ** 1.6
        v.co.x *= k
        v.co.y *= k
        v.co.z = z * 1.9
for p in drop.data.polygons:
    p.use_smooth = True
drop.data.materials.append(honey_material())
bpy.context.view_layer.update()
lo, hi = bounds([drop])
centre = (lo + hi) / 2
size = max(hi - lo)
setup_render(scene, 360, 600)
lights(scene, centre, size)
camera(scene, centre, size * 3.6)
scene.render.filepath = f"{a.out}/drop.png"
bpy.ops.render.render(write_still=True)
print("DONE")
