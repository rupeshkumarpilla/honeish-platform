"""HONEISH concept models — procedural, reproducible, editable.

    blender -b --factory-startup --python assets/3d/scripts/build_models.py -- --out assets/3d

Writes assets/3d/source/<model>.blend (editable) and assets/3d/export/<model>.glb + <model>-lite.glb (LOD1).
All models are CONCEPT presentations: proportions are illustrative, not packaging specifications.

Web contract (node / material names the viewer relies on):
  jar:          Jar_Glass, Jar_Honey, Jar_Lid, Jar_Label       materials Glass, Honey, Lid, Label
  stick-tube:   Tube_Body, Tube_Lid, Tube_Label, Sticks         materials Card, Lid, Label, Honey
  portion-box:  Box_Base, Box_FlapL, Box_FlapR, Packs, Box_Label materials Card, Label, Film, Honey
  bee:          Bee_Body, Bee_WingL, Bee_WingR                  materials Bee_Gold, Bee_Dark, Wing
  dipper:       Dipper, Dipper_Honey                            materials Wood, Honey
Every root carries the custom property honeish_concept = 1 (exported as glTF extras).
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(ARGS[ARGS.index("--out") + 1] if "--out" in ARGS else "assets/3d").resolve()
(OUT / "source").mkdir(parents=True, exist_ok=True)
(OUT / "export").mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------------------ helpers

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"


def mat(name, color, *, rough=0.4, metal=0.0, transmission=0.0, ior=1.45, alpha=1.0, emission=None, coat=0.0,
        thickness=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["IOR"].default_value = ior
    p.inputs["Transmission Weight"].default_value = transmission
    p.inputs["Coat Weight"].default_value = coat
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    if emission:
        p.inputs["Emission Color"].default_value = (*emission, 1)
        p.inputs["Emission Strength"].default_value = 0.4
    if thickness:
        m["thickness"] = thickness
    return m


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def lathe(name, profile, segments=64, material=None):
    """Revolve a list of (radius, z) points around Z into a closed mesh."""
    bm = bmesh.new()
    rings = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    for i in range(segments):
        r0, r1 = rings[i], rings[(i + 1) % segments]
        for j in range(len(profile) - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    # caps where the profile touches the axis are already closed by r=0 points
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-12], context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for poly in me.polygons:
        poly.use_smooth = True
    if material:
        me.materials.append(material)
    return ob


def prim(kind, name, material=None, **kw):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(**kw)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    if material:
        ob.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return ob


def bevel(ob, width=0.002, segments=3):
    m = ob.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method = width, segments, "ANGLE"
    return m


def subsurf(ob, levels):
    if levels:
        m = ob.modifiers.new("Subsurf", "SUBSURF")
        m.levels = m.render_levels = levels


def root(name, children):
    r = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(r)
    r["honeish_concept"] = 1
    r["honeish_note"] = "Concept presentation. Not a packaging specification."
    for c in children:
        c.parent = r
    return r


def save_and_export(model, lite=False):
    if not lite:
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "source" / f"{model}.blend"), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / "export" / f"{model}{'-lite' if lite else ''}.glb"), export_format="GLB",
        export_apply=True, export_extras=True, export_yup=True, export_materials="EXPORT",
        export_animations=False, use_selection=False)


GLASS = lambda: mat("Glass", (0.95, 0.97, 0.96), rough=0.04, transmission=1.0, ior=1.5, thickness=0.004)  # noqa: E731
HONEY = lambda: mat("Honey", srgb("#E9A23B"), rough=0.08, transmission=0.85, ior=1.49, thickness=0.06)  # noqa: E731
LID = lambda: mat("Lid", srgb("#6B3A12"), rough=0.32, metal=0.6, coat=0.4)  # noqa: E731
LABEL = lambda: mat("Label", srgb("#F6EBD3"), rough=0.7)  # noqa: E731
CARD = lambda: mat("Card", srgb("#1A1208"), rough=0.55, coat=0.2)  # noqa: E731


# ------------------------------------------------------------------ models (q = quality level: 2 hero, 1 lite)

def build_jar(q):
    seg = 72 if q == 2 else 28
    glass_outer = [(0.0, 0.0), (0.040, 0.0), (0.0445, 0.004), (0.046, 0.012), (0.046, 0.088), (0.044, 0.097),
                   (0.038, 0.104), (0.036, 0.106), (0.036, 0.117)]
    glass_inner = [(0.0335, 0.117), (0.0335, 0.106), (0.036, 0.101), (0.0415, 0.094), (0.0425, 0.087),
                   (0.0425, 0.012), (0.039, 0.0065), (0.0, 0.0065)]
    glass = lathe("Jar_Glass", glass_outer + glass_inner, seg, GLASS())
    honey = lathe("Jar_Honey", [(0.0, 0.0068), (0.0388, 0.0072), (0.0421, 0.012), (0.0421, 0.084), (0.039, 0.0885),
                                (0.0, 0.0888)], seg, HONEY())
    lid = prim("cylinder", "Jar_Lid", LID(), vertices=seg, radius=0.0395, depth=0.018, location=(0, 0, 0.1235))
    bevel(lid, 0.0018, 3 if q == 2 else 1)
    if q == 2:  # knurled grip: 96 small ribs around the lid edge, built directly in the lid mesh
        bm = bmesh.new()
        bm.from_mesh(lid.data)
        for i in range(96):
            a = 2 * math.pi * i / 96
            res = bmesh.ops.create_cube(bm, size=1.0)
            vs = res["verts"]
            bmesh.ops.scale(bm, vec=(0.0016, 0.0014, 0.0145), verts=vs)
            bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(a, 3, "Z"),
                             verts=[*vs])
            bmesh.ops.translate(bm, vec=(0.0398 * math.cos(a), 0.0398 * math.sin(a), 0), verts=vs)
        bm.to_mesh(lid.data)
        bm.free()
    label = lathe("Jar_Label", [(0.0466, 0.030), (0.0466, 0.072)], seg, LABEL())
    sol = label.modifiers.new("Solid", "SOLIDIFY")
    sol.thickness = 0.0006
    root("HONEISH_Jar", [glass, honey, lid, label])


def build_stick_tube(q):
    seg = 64 if q == 2 else 24
    body = prim("cylinder", "Tube_Body", CARD(), vertices=seg, radius=0.04, depth=0.15, location=(0, 0, 0.075))
    bevel(body, 0.0015, 2 if q == 2 else 1)
    lid = prim("cylinder", "Tube_Lid", LID(), vertices=seg, radius=0.0412, depth=0.045, location=(0, 0, 0.185))
    lid.rotation_euler = (math.radians(8), 0, 0)
    lid.location = (0.012, 0, 0.205)  # lifted off and tilted to show the sticks
    bevel(lid, 0.0015, 2 if q == 2 else 1)
    label = lathe("Tube_Label", [(0.0404, 0.03), (0.0404, 0.11)], seg, LABEL())
    label.modifiers.new("Solid", "SOLIDIFY").thickness = 0.0005
    honey = HONEY()
    sticks = []
    count = 20 if q == 2 else 10
    for i in range(count):
        ring, k = (0.024, i) if i < 13 else (0.011, i - 13)
        n = 13 if i < 13 else 7
        a = 2 * math.pi * k / n + (0.2 if i >= 13 else 0)
        h = 0.168 + 0.006 * math.sin(i * 2.1)
        s = prim("cylinder", f"stick{i}", honey, vertices=12 if q == 2 else 6, radius=0.0048, depth=h,
                 location=(ring * math.cos(a), ring * math.sin(a), h / 2 + 0.004))
        sticks.append(s)
    bpy.ops.object.select_all(action="DESELECT")
    for s in sticks:
        s.select_set(True)
    bpy.context.view_layer.objects.active = sticks[0]
    bpy.ops.object.join()
    sticks[0].name = sticks[0].data.name = "Sticks"
    root("HONEISH_StickTube", [body, lid, label, sticks[0]])


def build_portion_box(q):
    card, film, honey = CARD(), mat("Film", (0.97, 0.95, 0.9), rough=0.15, transmission=0.6, ior=1.4), HONEY()
    w, d, h = 0.16, 0.108, 0.058
    base = prim("cube", "Box_Base", card, size=1, location=(0, 0, h / 2))
    base.scale = (w, d, h)
    bpy.ops.object.transform_apply(scale=True)
    # hollow the tray
    inner = prim("cube", "cut", None, size=1, location=(0, 0, h / 2 + 0.004))
    inner.scale = (w - 0.006, d - 0.006, h)
    bpy.ops.object.transform_apply(scale=True)
    b = base.modifiers.new("Hollow", "BOOLEAN")
    b.object, b.operation = inner, "DIFFERENCE"
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.modifier_apply(modifier="Hollow")
    bpy.data.objects.remove(inner)
    bevel(base, 0.0012, 2 if q == 2 else 1)
    flaps = []
    for side, name in ((-1, "Box_FlapL"), (1, "Box_FlapR")):
        f = prim("cube", name, card, size=1, location=(0, 0, 0))
        f.scale = (w / 2, d, 0.0025)
        bpy.ops.object.transform_apply(scale=True)
        # pivot at the outer edge so the split lid opens outward
        f.data.transform(__import__("mathutils").Matrix.Translation((-side * w / 4, 0, 0)))
        f.location = (side * w / 2, 0, h + 0.0012)
        f.rotation_euler.y = side * math.radians(62)
        bevel(f, 0.0008, 1)
        flaps.append(f)
    label = prim("cube", "Box_Label", LABEL(), size=1, location=(0, -d / 2 - 0.0006, h / 2))
    label.scale = (w * 0.7, 0.0008, h * 0.55)
    bpy.ops.object.transform_apply(scale=True)
    packs = []
    cols, rows = (6, 5) if q == 2 else (3, 2)
    for i in range(cols):
        for j in range(rows):
            x = -w / 2 + 0.006 + (i + 0.5) * (w - 0.012) / cols
            y = -d / 2 + 0.006 + (j + 0.5) * (d - 0.012) / rows
            p = prim("cube", f"pack{i}_{j}", film, size=1, location=(x, y, h - 0.006))
            p.scale = ((w - 0.012) / cols * 0.86, (d - 0.012) / rows * 0.86, 0.008)
            bpy.ops.object.transform_apply(scale=True)
            bevel(p, 0.0016, 2 if q == 2 else 1)
            packs.append(p)
            core = prim("cube", f"core{i}_{j}", honey, size=1, location=(x, y, h - 0.0062))
            core.scale = (p.dimensions.x * 0.78, p.dimensions.y * 0.78, 0.005)
            bpy.ops.object.transform_apply(scale=True)
            packs.append(core)
    bpy.ops.object.select_all(action="DESELECT")
    for o in packs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = packs[0]
    for o in packs:
        bpy.context.view_layer.objects.active = o
        for mod in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.context.view_layer.objects.active = packs[0]
    bpy.ops.object.join()
    packs[0].name = packs[0].data.name = "Packs"
    root("HONEISH_PortionBox", [base, *flaps, label, packs[0]])


def build_bee(q):
    gold, dark, wing = (mat("Bee_Gold", srgb("#F2C84B"), rough=0.55), mat("Bee_Dark", srgb("#1A1208"), rough=0.6),
                        mat("Wing", (0.92, 0.95, 1.0), rough=0.1, alpha=0.35))
    body = prim("uv_sphere", "Bee_Body", gold, segments=32 if q == 2 else 12, ring_count=16 if q == 2 else 8,
                radius=0.01)
    body.scale = (1.45, 1, 1)
    bpy.ops.object.transform_apply(scale=True)
    body.data.materials.append(dark)
    for poly in body.data.polygons:  # stripes by x position
        x = poly.center.x
        poly.material_index = 1 if (math.sin(x * 520) > 0.35 and x < 0.008) or x > 0.0125 else 0
    head = prim("uv_sphere", "head", dark, segments=16 if q == 2 else 8, ring_count=8 if q == 2 else 6,
                radius=0.0068, location=(0.0155, 0, 0.001))
    sting = prim("cone", "sting", dark, vertices=8, radius1=0.003, depth=0.006, location=(-0.0158, 0, 0))
    sting.rotation_euler.y = math.radians(-90)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (head, sting, body):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    wings = []
    for side, name in ((1, "Bee_WingL"), (-1, "Bee_WingR")):
        w = prim("uv_sphere", name, wing, segments=16 if q == 2 else 8, ring_count=6, radius=0.01)
        w.data.transform(__import__("mathutils").Matrix.Diagonal((0.55, 1.05, 0.05, 1)) @
                         __import__("mathutils").Matrix.Translation((0, side * 0.009, 0)))
        w.location = (0.002, side * 0.004, 0.009)  # hinge at the thorax
        w.rotation_euler.x = side * math.radians(12)
        wings.append(w)
    r = root("HONEISH_Bee", [body, *wings])
    r.scale = (1, 1, 1)


def build_dipper(q):
    seg = 48 if q == 2 else 16
    prof = [(0.0, 0.0), (0.012, 0.0)]
    for i in range(7 if q == 2 else 4):
        z = 0.004 + i * 0.0055
        prof += [(0.0145, z), (0.0105, z + 0.0028)]
    prof += [(0.007, 0.045), (0.0045, 0.05), (0.004, 0.17), (0.0055, 0.18), (0.0, 0.182)]
    wood = mat("Wood", srgb("#B9894B"), rough=0.65)
    d = lathe("Dipper", prof, seg, wood)
    h = lathe("Dipper_Honey", [(0.0, -0.002), (0.0152, 0.003), (0.0155, 0.035), (0.008, 0.044), (0.0, 0.046)], seg,
              HONEY())
    root("HONEISH_Dipper", [d, h])


MODELS = {"jar": build_jar, "stick-tube": build_stick_tube, "portion-box": build_portion_box, "bee": build_bee,
          "dipper": build_dipper}

for name, fn in MODELS.items():
    for q, lite in ((2, False), (1, True)):
        reset()
        fn(q)
        save_and_export(name, lite=lite)
    print(f"HONEISH model {name}: ok")
print("HONEISH_MODELS_DONE")
