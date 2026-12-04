"""Render the owner's bee model (Meshy glb) from a few angles on transparent background, for the mock-up only.
blender -b -P render_bee.py -- <glb> <outdir>"""
import sys, math, bpy
from mathutils import Vector

glb, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
corners = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
mn = Vector([min(v[i] for v in corners) for i in range(3)])
mx = Vector([max(v[i] for v in corners) for i in range(3)])
holder = bpy.data.objects.new("holder", None); bpy.context.scene.collection.objects.link(holder)
for o in list(bpy.context.scene.objects):
    if o.parent is None and o is not holder:
        o.parent = holder
        o.location = o.location - (mn + mx) / 2
s = 2 / max(mx - mn); holder.scale = (s, s, s)

sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 64
# Without an explicit Metal backend, device="GPU" silently renders on the CPU.
_prefs = bpy.context.preferences.addons["cycles"].preferences
_prefs.compute_device_type = "METAL"
_prefs.get_devices()
for _d in _prefs.devices:
    _d.use = _d.type == "METAL"
sc.cycles.device = "GPU" if any(d.use for d in _prefs.devices) else "CPU"
print("Cycles device:", sc.cycles.device, [d.name for d in _prefs.devices if d.use])
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = 900
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (1, 0.95, 0.88, 1); bg.inputs[1].default_value = 0.8
key = bpy.data.lights.new("key", "AREA"); key.energy = 600; key.size = 4
k = bpy.data.objects.new("key", key); sc.collection.objects.link(k); k.location = (3, -3, 4); k.rotation_euler = (math.radians(45), 0, math.radians(45))
cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 70
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -8.5, 0.6); cam.rotation_euler = (math.radians(86), 0, 0)
for i, (yaw, pitch, roll) in enumerate([(20, 10, -12), (-35, 18, 10), (70, 5, -20), (160, 25, 15)]):
    holder.rotation_euler = (math.radians(pitch), math.radians(roll), math.radians(yaw))
    sc.render.filepath = f"{out}/bee-{i}.png"
    bpy.ops.render.render(write_still=True)
print("done")
