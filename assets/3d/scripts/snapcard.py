"""HONEISH SnapCard — original concept packaging, built procedurally and rendered for the website.

Confirmed by the owner (2026-12-03): a flat single-serve honey card, ~0.55:1 with rounded top corners and a flat sealed
foot, 12 g, that breaks in half at its middle line so the honey comes out; counter-top dispenser box of 15.
Tagline "Nature's Promise". Original artwork (not the competitor reference). Scale is illustrative.
Artwork: ../snapcard/tex (generated from ../snapcard/labels.html by make_labels.mjs).

blender -b -P snapcard.py -- --out <dir> [--only hero,story,snap,spin] [--samples 96] [--frames 48] [--size 900]
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(n, d):
    return A[A.index(n) + 1] if n in A else d


OUT = Path(arg("--out", "renders")).resolve()
ONLY = set(arg("--only", "hero,story,snap,spin,counter,model").split(","))
SAMPLES, FRAMES, SIZE = int(arg("--samples", "96")), int(arg("--frames", "48")), int(arg("--size", "900"))
TEX = Path(__file__).resolve().parents[1] / "snapcard" / "tex"
FLAVOURS = ["original", "ginger", "lemon", "cinnamon", "cardamom"]
HONEY = {"original": "#E9A23B", "ginger": "#D98A2E", "lemon": "#F0B845", "cinnamon": "#C97A2A", "cardamom": "#DDA03A"}
for sub in ("", "story", "snap", "spin"):
    (OUT / sub).mkdir(parents=True, exist_ok=True)

# sachet: 0.6 wide x 1.2 tall (texture 600x1200), pillow thickness up to 0.05; seals 0.06 at top and bottom
SW, SH, ST, SEAL = 0.66, 1.2, 0.034, 0.04
SNAP_Y = SH / 2  # the card breaks at its middle line (printed "BREAK HERE")


def lin(h):
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def principled(mat):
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
    sc.view_settings.view_transform = "Standard"  # keep the printed brand colours true (AgX desaturated forest and gold)
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.55  # keep the signature gold golden, not lemon
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.quality = 86
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (*lin("#F5EEDF"), 1)  # ivory bounce: the page ground
    bg.inputs[1].default_value = 0.18
    return sc


def light(sc, name, loc, energy, color, size, target):
    lt = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    sc.collection.objects.link(lt)
    lt.data.energy, lt.data.color, lt.data.size = energy, color, size
    lt.location = loc
    lt.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def studio(sc, s=1.0, target=(0, 0, 0.6)):
    light(sc, "key", (2.4 * s, -2.8 * s, 3.2 * s), 700 * s * s, (1, 0.95, 0.86), 2.6 * s, target)
    light(sc, "rim", (-2.4 * s, 2.4 * s, 2.2 * s), 650 * s * s, (1, 0.78, 0.45), 1.6 * s, target)
    light(sc, "fill", (-3.0 * s, -1.8 * s, 1.0 * s), 180 * s * s, (0.95, 0.92, 0.85), 3.4 * s, target)


def camera(sc, loc, target, lens=60):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.lens = lens
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    return cam


def ground(sc, size=30):
    bpy.ops.mesh.primitive_plane_add(size=size)
    g = bpy.context.active_object
    g.is_shadow_catcher = True  # transparent render, shadows kept: the product sits on the page's own ground


def image_mat(name, path, rough=0.38, coat=0.25):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = principled(m)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    tex.interpolation = "Cubic"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])  # artwork transparency cuts the rounded corners
    b.inputs["Roughness"].default_value = rough
    for key in ("Coat Weight", "Clearcoat"):
        if key in b.inputs:
            b.inputs[key].default_value = coat
            break
    return m


def flat_mat(name, hexcol, rough=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (*lin(hexcol), 1)
    b.inputs["Roughness"].default_value = rough
    return m


def honey_mat(hexcol):
    m = bpy.data.materials.new("Honey")
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (*lin(hexcol), 1)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["IOR"].default_value = 1.49
    for key in ("Transmission Weight", "Transmission"):
        if key in b.inputs:
            b.inputs[key].default_value = 0.85
            break
    return m


def sachet(flavour, name="Sachet", y0=0.0, y1=None):
    """Pillow pouch: front and back surfaces bulge towards the centre, sealed flat at the edges (crimped bands)."""
    nx, ny = 24, 48
    y1 = SH if y1 is None else y1
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    grid = {}
    for side, sgn in (("f", -1), ("b", 1)):
        for j in range(ny + 1):
            for i in range(nx + 1):
                u, v = i / nx, j / ny
                x, y = (u - 0.5) * SW, y0 + v * (y1 - y0)
                inner_y = min(max((y - SEAL) / (SH - 2 * SEAL), 0), 1)
                fx = math.sin(math.pi * u) ** 0.5
                fy = math.sin(math.pi * inner_y) ** 0.35 if SEAL < y < SH - SEAL else 0
                z = sgn * ST / 2 * fx * fy
                grid[(side, i, j)] = bm.verts.new((x, z, y))
    for side in ("f", "b"):
        for j in range(ny):
            for i in range(nx):
                q = [grid[(side, i, j)], grid[(side, i + 1, j)], grid[(side, i + 1, j + 1)], grid[(side, i, j + 1)]]
                f = bm.faces.new(q if side == "b" else q[::-1])
                f.material_index = 0 if side == "f" else 1
                for loop in f.loops:
                    # recover (i, j) from the vertex position
                    x, _, y = loop.vert.co
                    uu = x / SW + 0.5
                    loop[uv].uv = (uu if side == "f" else 1 - uu, y / SH)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(image_mat(f"Front-{flavour}", TEX / f"sachet-{flavour}.png"))
    me.materials.append(image_mat(f"Back-{flavour}", TEX / f"sachet-back-{flavour}.png"))
    for p in me.polygons:
        p.use_smooth = True
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0005)  # weld the sealed edges of front and back
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def box():
    """Open-top dispenser carton for 15 cards: 0.8 wide x 0.45 deep x 0.9 tall; gold artwork front/back, green sides."""
    W, D, H = 0.8, 0.45, 0.9
    parent = bpy.data.objects.new("Box", None)
    bpy.context.scene.collection.objects.link(parent)
    front = image_mat("BoxFront", TEX / "box-front.png", rough=0.7, coat=0.05)
    side = image_mat("BoxSide", TEX / "box-side.png", rough=0.7, coat=0.05)
    inside = flat_mat("BoxInside", "#EDE3CC", 0.8)
    panels = [("front", (0, -D / 2, H / 2), (0, 0, 0), (W, H), front), ("back", (0, D / 2, H / 2), (0, 0, math.pi), (W, H), front),
              ("left", (-W / 2, 0, H / 2), (0, 0, -math.pi / 2), (D, H), side), ("right", (W / 2, 0, H / 2), (0, 0, math.pi / 2), (D, H), side)]
    for n, loc, rot, (pw, ph), mat in panels:
        bpy.ops.mesh.primitive_plane_add(size=1)
        p = bpy.context.active_object
        p.name = f"Box_{n}"
        p.scale = (pw, ph, 1)
        p.rotation_euler = (math.pi / 2 + rot[0], rot[1], rot[2])
        p.location = loc
        bpy.ops.object.transform_apply(scale=True)
        p.data.materials.append(mat)
        p.data.materials.append(inside)
        sol = p.modifiers.new("t", "SOLIDIFY")
        sol.thickness, sol.material_offset = 0.012, 1
        p.parent = parent
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.006))
    b = bpy.context.active_object
    b.scale = (W, D, 1)
    b.data.materials.append(inside)
    b.parent = parent
    return parent, (W, D, H)


def snapped(flavour, name, fold_deg):
    """A sachet snapped open: body below the line, cap hinged at the line and folded back."""
    body = sachet(flavour, name, 0.0, SNAP_Y)
    cap = sachet(flavour, f"{name}_cap", SNAP_Y, SH)
    hinge = bpy.data.objects.new(f"{name}_hinge", None)
    bpy.context.scene.collection.objects.link(hinge)
    hinge.parent = body
    hinge.location = (0, 0, SNAP_Y)
    cap.parent = hinge
    cap.location = (0, 0, -SNAP_Y)
    hinge.rotation_euler.x = math.radians(fold_deg)
    return body, hinge


def snap_bend(ob, degrees):
    bend = ob.modifiers.new("snap", "SIMPLE_DEFORM")
    bend.deform_method, bend.deform_axis = "BEND", "X"
    origin = bpy.data.objects.new(f"{ob.name}_snap", None)
    bpy.context.scene.collection.objects.link(origin)
    origin.parent = ob
    origin.location = (0, 0, SNAP_Y)
    bend.origin = origin
    bend.limits = (SNAP_Y / SH, 1.0)  # only the cap above the snap line folds
    bend.angle = math.radians(degrees)
    return bend


def honey_bead(hexcol, loc, r):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=32, ring_count=16)
    ob = bpy.context.active_object
    ob.scale.z = 1.25
    ob.data.materials.append(honey_mat(hexcol))
    bpy.ops.object.shade_smooth()
    return ob


def render(sc, name):
    sc.render.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)
    print("HONEISH_RENDER", name, flush=True)


def honey_flow(body, hexcol, grow=1.0, run=1.0):
    """Honey welling out of the broken crease and running down the front of the lower half."""
    mat = honey_mat(hexcol)
    top = body.matrix_world @ Vector((0, -ST * 0.35, SNAP_Y + 0.005))
    down = (body.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
    front = (body.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
    obs = []
    if grow > 0.01:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055 * grow, location=top + front * 0.02 * grow, segments=40, ring_count=20)
        blob = bpy.context.active_object
        blob.scale = (2.4, 0.55, 0.5)  # a bead welling along the crease
        blob.data.materials.append(mat)
        bpy.ops.object.shade_smooth()
        obs.append(blob)
    if run > 0.01:
        length = 0.34 * run
        cu = bpy.data.curves.new("drip", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 0.011, 8, True
        sp = cu.splines.new("NURBS")
        pts = [top + front * 0.012, top + down * length * 0.5 + front * 0.008, top + down * length + front * 0.008]
        sp.points.add(len(pts) - 1)
        for pt, co, rad in zip(sp.points, pts, (1.4, 0.7, 0.9)):
            pt.co, pt.radius = (*co, 1), rad
        sp.use_endpoint_u, sp.order_u = True, 3
        drip = bpy.data.objects.new("drip", cu)
        bpy.context.scene.collection.objects.link(drip)
        cu.materials.append(mat)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.018, location=pts[-1] + down * 0.008, segments=32, ring_count=16)
        end = bpy.context.active_object
        end.scale.z = 1.25
        end.data.materials.append(mat)
        bpy.ops.object.shade_smooth()
        obs += [drip, end]
    return obs


# ------------------------------------------------------------------ hero: the dispenser, a sachet leaning, five flavours fanned
if "hero" in ONLY:
    sc = new_scene(2800, 1100, SAMPLES)
    studio(sc, 1.4, (0.4, 0, 0.55))
    ground(sc)
    bx, (W, D, H) = box()
    bx.location = (-1.25, 0.3, 0)
    bx.rotation_euler.z = math.radians(-20)
    for k in range(15):  # the box of fifteen, top halves proud of the carton
        c = sachet(FLAVOURS[k % 5], f"InBox{k}")
        c.parent = bx
        c.location = (0, D / 2 - 0.03 - k * (D - 0.05) / 14, 0.2 + 0.035 * math.sin(k * 2.3))
        c.rotation_euler.x = math.radians(-6 + 3 * math.sin(k * 1.7))
    lean, _ = snapped("original", "Broken", -165)  # broken at its middle: top half folded back, honey out of the crease
    lean.location = (-0.2, -0.6, 0.0)
    lean.rotation_euler = (math.radians(-10), 0, math.radians(-22))
    bpy.context.view_layer.update()
    honey_flow(lean, HONEY["original"], 1.0, 1.0)
    for i, f in enumerate(FLAVOURS):  # a hand of five flavours, radiating from one point on the ground
        c = sachet(f, f"Fan{i}")
        piv = bpy.data.objects.new(f"fanpivot{i}", None)
        sc.collection.objects.link(piv)
        piv.location = (1.15 + i * 0.16, -0.85, 0.012 + i * 0.012)
        piv.rotation_euler.z = math.radians(36 - i * 18)
        c.parent = piv
        c.rotation_euler.x = math.radians(-90)
    camera(sc, (0.45, -6.4, 2.9), (0.45, 0.1, 0.45), lens=42)
    render(sc, "snapcard-hero.webp")
    # phone/tablet variant: the box and the broken card close up (the fan is left out, so nothing is cut at the edge)
    for o in bpy.data.objects:
        if o.name.startswith("Fan"):
            o.hide_render = True
    sc.render.resolution_x, sc.render.resolution_y = 1200, 1200
    camera(sc, (-0.35, -4.6, 2.2), (-0.75, 0.05, 0.55), lens=50)
    render(sc, "snapcard-hero-m.webp")

# ------------------------------------------------------------------ story: one sachet turning (scroll film)
if "story" in ONLY:
    sc = new_scene(SIZE, SIZE, max(24, SAMPLES // 3))
    studio(sc, 1.0, (0, 0, 0.6))
    s = sachet("original")
    s.location = (0, 0, 0.05)
    pivot = bpy.data.objects.new("pivot", None)
    sc.collection.objects.link(pivot)
    s.parent = pivot
    s.location = (0, 0, 0.05)
    camera(sc, (0, -3.4, 1.1), (0, 0, 0.62), lens=55)
    for k in range(FRAMES):
        pivot.rotation_euler.z = 2 * math.pi * k / FRAMES
        render(sc, f"story/snapcard-original-{k:02d}.webp")

# ------------------------------------------------------------------ snap: the sachet bends at its line and honey appears
if "snap" in ONLY:
    n = int(arg("--snap-frames", "36"))
    for k in range(n):  # a fresh scene per frame: honey geometry differs frame to frame
        t = k / (n - 1)
        sc = new_scene(SIZE, SIZE, max(24, SAMPLES // 3))
        studio(sc, 1.0, (0, 0, 0.6))
        body, hinge = snapped("ginger", "Snap", 0)
        body.location = (0, 0, 0.0)
        body.rotation_euler.z = math.radians(-22)
        fold = min(1, t / 0.5)
        hinge.rotation_euler.x = math.radians(-165 * (fold ** 1.8))
        bpy.context.view_layer.update()
        honey_flow(body, HONEY["ginger"], max(0, (t - 0.42) / 0.25) if t < 0.67 else 1.0, max(0, (t - 0.62) / 0.38))
        camera(sc, (0.0, -3.4, 1.25), (0, 0, 0.62), lens=55)
        render(sc, f"snap/snapcard-snap-{k:02d}.webp")

# ------------------------------------------------------------------ counter: the dispenser alone, three-quarter, two portions beside it
if "counter" in ONLY:
    sc = new_scene(1600, 1200, SAMPLES)
    studio(sc, 1.1, (0, 0, 0.6))
    ground(sc)
    bx, (W, D, H) = box()
    bx.rotation_euler.z = math.radians(32)
    for k in range(15):
        c = sachet(FLAVOURS[k % 5], f"C{k}")
        c.parent = bx
        c.location = (0, D / 2 - 0.03 - k * (D - 0.05) / 14, 0.2 + 0.035 * math.sin(k * 2.3))
        c.rotation_euler.x = math.radians(-6 + 3 * math.sin(k * 1.7))
    for i, (f, x, rz) in enumerate((("lemon", 0.95, -12), ("cardamom", 1.25, 14))):
        s = sachet(f, f"Side{i}")
        s.rotation_euler = (math.radians(-90), 0, math.radians(rz))
        s.location = (x, -0.9 + i * 0.1, 0.012 + i * 0.012)
    camera(sc, (2.6, -4.4, 2.3), (0.35, 0.0, 0.55), lens=52)
    render(sc, "snapcard-counter.webp")

# ------------------------------------------------------------------ spin: 16 views of each flavour's sachet (product pages)
if "spin" in ONLY:
    for f in FLAVOURS:
        sc = new_scene(720, 720, 24)
        studio(sc, 1.0, (0, 0, 0.6))
        pivot = bpy.data.objects.new("pivot", None)
        sc.collection.objects.link(pivot)
        s = sachet(f)
        s.parent = pivot
        s.location = (0, 0, 0.05)
        camera(sc, (0, -3.4, 1.1), (0, 0, 0.62), lens=55)
        for k in range(16):
            pivot.rotation_euler.z = 2 * math.pi * k / 16
            render(sc, f"spin/snapcard-{f}-{k:02d}.webp")
# ------------------------------------------------------------------ model: editable .blend + web-ready .glb of the card and its box
if "model" in ONLY:
    sc = new_scene(1200, 1200, 32)
    studio(sc, 1.0, (0, 0, 0.6))
    card = sachet("original", "SnapCard")
    card.location = (1.0, 0, 0)
    broken, _ = snapped("ginger", "SnapCard_broken", -165)
    broken.location = (1.8, 0, 0)
    bpy.context.view_layer.update()
    honey_flow(broken, HONEY["ginger"], 1.0, 1.0)
    bx, (W, D, H) = box()
    for k in range(15):
        c = sachet(FLAVOURS[k % 5], f"Box_card{k}")
        c.parent = bx
        c.location = (0, D / 2 - 0.03 - k * (D - 0.05) / 14, 0.2)
    camera(sc, (0.9, -5.5, 2.4), (0.9, 0, 0.6), lens=50)
    src = Path(__file__).resolve().parents[1] / "source"
    bpy.ops.wm.save_as_mainfile(filepath=str(src / "snapcard.blend"))
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.data.objects:
        if o.type in {"MESH", "CURVE", "EMPTY"} and not o.name.startswith("cam"):
            o.select_set(True)
    out = Path(__file__).resolve().parents[1] / "export"
    out.mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out / "snapcard.glb"), use_selection=True, export_apply=True,
                              export_draco_mesh_compression_enable=True, export_image_format="WEBP")
    print("HONEISH_MODEL saved snapcard.blend + snapcard.glb", flush=True)
print("HONEISH_SNAPCARD_DONE")
