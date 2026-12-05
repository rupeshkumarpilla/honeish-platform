"""HONEISH 250 g hexagonal honey jar — realistic studio model (owner brief 2026-12-05: real hex jar with gold lug lid,
studio lighting, colour grade, built in stages and checked at each one).

  blender -b -P assets/3d/scripts/hex_jar_250g.py -- --stage <base|materials|scene|final> --out <png>
          [--size 1400] [--samples 256] [--save]

Stages (each includes the previous): base = geometry in grey clay; materials = glass, honey, gold lid, label;
scene = studio sweep + HDRI; final = studio camera, softbox/strip lighting, AgX grade. --save writes
assets/3d/honeish-jar-250g/honeish-jar-250g.blend and .glb. Real scale (metres): a 250 g hex jar is about
58 mm across the flats, 67 mm across the corners, 78 mm body + 16 mm neck/shoulder, 58 mm lug lid.
"""

import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--stage", default="final", choices=["base", "materials", "scene", "final"])
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=1400)
ap.add_argument("--samples", type=int, default=256)
ap.add_argument("--save", action="store_true")
ap.add_argument("--light", type=float, default=1.0, help="scale for all studio light energies")
ap.add_argument("--exposure", type=float, default=0.0)
ap.add_argument("--look", default="natural", choices=["studio", "creative", "natural"],
                help="studio = approved sweep shot; creative = no reflections, glowing pad, honeycomb wall, honey splash")
ap.add_argument("--pad", type=float, default=3.0, help="creative: glow of the light pad under the jar")
ap.add_argument("--glow", type=float, default=2.0, help="creative: watts of the hidden light under the honey")
ap.add_argument("--hdri", default="sunny_vondelpark_2k.hdr", help="natural: daylight HDRI in env/")
ap.add_argument("--cam-z", type=float, default=0.022, help="natural: camera height offset (low = see through the honey to the sky)")
ap.add_argument("--sun-rot", type=float, default=212.0, help="natural: HDRI turn (deg); puts the sun behind the jar")
ap.add_argument("--sky", type=float, default=1.0, help="natural: daylight strength")
ap.add_argument("--honey-g", type=float, default=0.86, help="natural: green kept by the honey (lower = deeper amber)")
ap.add_argument("--honey-d", type=float, default=120.0, help="natural: honey absorption density")
ap.add_argument("--bubbles", type=int, default=0, help="natural: tiny air bubbles near the honey top")
ap.add_argument("--cutout", action="store_true", help="web cut-out: transparent background, table hidden from the camera (still refracted through the honey)")
ap.add_argument("--no-props", action="store_true", help="hide the dipper and honey drip (product-only shots)")
ap.add_argument("--square", action="store_true", help="1:1 frame instead of 4:5")
ap.add_argument("--lens", type=float, default=0.0, help="override the camera lens (mm)")
ap.add_argument("--ingredients", default="", help="flavour whose ingredients surround the jar (jar_ingredients.py)")
ap.add_argument("--turns", type=int, default=0, help="render a turntable of N frames; --out must contain {n}")
ap.add_argument("--name", default="honeish-jar-250g", help="file name for --save (.blend and .glb)")
ap.add_argument("--label-print", default="label/label-print.png", help="label art (relative to the jar folder)")
ap.add_argument("--label-foil", default="label/label-foil.png", help="foil mask (white = gold foil)")
ap.add_argument("--reflector", type=float, default=0.65, help="natural: gold reflector card behind the jar (seen only through the honey)")
ap.add_argument("--fill", type=float, default=1.6, help="natural: front bounce-card strength")
ap.add_argument("--wall", type=float, default=1.0, help="creative: glow of the backlit honeycomb wall")
ap.add_argument("--splash-w", type=float, default=0.26, help="creative: splash width (m)")
ap.add_argument("--splash-z", type=float, default=1.0, help="creative: splash height squash")
ap.add_argument("--splash-rot", type=float, default=0.0, help="creative: splash turn about the vertical (deg)")
ap.add_argument("--splash", default="splash_8", help="creative: splash mesh from work/splash/splash_blend.blend")
a = ap.parse_args(argv)
STAGES = ["base", "materials", "scene", "final"]
lvl = STAGES.index(a.stage)
CREATIVE = a.look == "creative" and lvl >= 2
NATURAL = a.look == "natural" and lvl >= 2
NOREFL = CREATIVE or NATURAL  # owner: never any reflections on the product

ROOT = Path(__file__).resolve().parents[1] / "honeish-jar-250g"
R = 0.0335          # hex circumradius (= side length)
H = 0.078           # body height to shoulder
NECK_R = 0.0262
GLASS_T = 0.0024
LABEL_Z0 = 0.016
SIDE = R
LABEL_H = 3 * SIDE / 2.0  # label art is 2400 x 1200 (2:1) over three faces: 50 mm tall

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def ring_hex(z, rad, n_per_edge=4, rot=0.0):
    """Hex outline (flat face toward -Y) resampled to 6*n points, starting at angle 0."""
    pts = []
    corners = [(rad * math.cos(math.radians(60 * i + rot)), rad * math.sin(math.radians(60 * i + rot))) for i in range(6)]
    for i in range(6):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 6]
        for k in range(n_per_edge):
            t = k / n_per_edge
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z))
    return pts


def ring_circle(z, rad, n=24):
    return [(rad * math.cos(2 * math.pi * i / n), rad * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def loft(name, rings, cap_bottom=True, cap_top=False):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a_, b_ in zip(vr, vr[1:]):
        for i in range(n):
            bm.faces.new((a_[i], a_[(i + 1) % n], b_[(i + 1) % n], b_[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(vr[0])))
    if cap_top:
        bm.faces.new(vr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob


def smooth(ob, angle=40):
    for p in ob.data.polygons:
        p.use_smooth = True
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    except Exception:
        pass
    ob.select_set(False)


# ---------------------------------------------------------------- 1) BASE MODEL
glass_rings = [
    ring_hex(0.0, R * 0.93),
    ring_hex(0.0025, R),
    ring_hex(H, R),
    ring_circle(H + 0.0055, NECK_R + 0.0012),
    ring_circle(H + 0.0072, NECK_R),
    ring_circle(H + 0.0215, NECK_R),
]
glass = loft("Jar_Glass", glass_rings)
bev = glass.modifiers.new("corners", "BEVEL")
bev.limit_method = "ANGLE"
bev.angle_limit = math.radians(35)
bev.width = 0.0016
bev.segments = 4
sol = glass.modifiers.new("wall", "SOLIDIFY")
sol.thickness = GLASS_T
sol.offset = -1
sol.use_even_offset = True
smooth(glass)
for i, z in enumerate((H + 0.0158, H + 0.0186)):
    bpy.ops.mesh.primitive_torus_add(major_radius=NECK_R + 0.0002, minor_radius=0.00055, major_segments=64, minor_segments=8,
                                     location=(0, 0, z))
    t = bpy.context.active_object
    t.name = f"Jar_Thread_{i}"
    smooth(t, 80)

bpy.ops.mesh.primitive_torus_add(major_radius=NECK_R + 0.0004, minor_radius=0.0011, major_segments=64, minor_segments=12,
                                 location=(0, 0, H + 0.0098))
bead = bpy.context.active_object
bead.name = "Jar_Bead"
smooth(bead, 80)

HONEY_TOP = H * 0.975  # filled close to the shoulder, as real jars are
inner = R - GLASS_T - 0.0003
honey_rings = [ring_hex(0.0042, inner * 0.94), ring_hex(0.0062, inner), ring_hex(HONEY_TOP, inner)]
honey = loft("Honey", honey_rings, cap_bottom=True, cap_top=True)
hb = honey.modifiers.new("corners", "BEVEL")
hb.limit_method = "ANGLE"
hb.angle_limit = math.radians(35)
hb.width = 0.0012
hb.segments = 3
smooth(honey)

LID_R, LID_Z0, LID_H = 0.0291, H + 0.0118, 0.0108
lid_rings = [ring_circle(LID_Z0, LID_R, 96), ring_circle(LID_Z0 + LID_H - 0.0016, LID_R, 96),
             ring_circle(LID_Z0 + LID_H, LID_R - 0.0016, 96), ring_circle(LID_Z0 + LID_H + 0.0004, LID_R - 0.0045, 96)]
lid = loft("Lid", lid_rings, cap_bottom=False, cap_top=True)
ls = lid.modifiers.new("metal", "SOLIDIFY")
ls.thickness = 0.0004
ls.offset = -1
smooth(lid, 50)
bpy.ops.mesh.primitive_torus_add(major_radius=LID_R - 0.0002, minor_radius=0.0007, major_segments=96, minor_segments=10,
                                 location=(0, 0, LID_Z0 + 0.0004))
curl = bpy.context.active_object
curl.name = "Lid_Curl"
smooth(curl, 80)
bpy.ops.mesh.primitive_torus_add(major_radius=LID_R - 0.0062, minor_radius=0.00035, major_segments=96, minor_segments=8,
                                 location=(0, 0, LID_Z0 + LID_H + 0.00045))
emb = bpy.context.active_object
emb.name = "Lid_Emboss"
smooth(emb, 80)

lab_me = bpy.data.meshes.new("Label")
bm = bmesh.new()
ang = [180, 240, 300, 360]
off = R + 0.00035
pts2 = [(off * math.cos(math.radians(t)), off * math.sin(math.radians(t))) for t in ang]
seg = 8
path = []
for i in range(3):
    (x0, y0), (x1, y1) = pts2[i], pts2[i + 1]
    for k in range(seg + (1 if i == 2 else 0)):
        tt = k / seg
        path.append((x0 + (x1 - x0) * tt, y0 + (y1 - y0) * tt))
nz = 6
grid = []
for zi in range(nz + 1):
    z = LABEL_Z0 + LABEL_H * zi / nz
    grid.append([bm.verts.new((x, y, z)) for x, y in path])
uv = bm.loops.layers.uv.new("UVMap")
for zi in range(nz):
    for i in range(len(path) - 1):
        f = bm.faces.new((grid[zi][i], grid[zi][i + 1], grid[zi + 1][i + 1], grid[zi + 1][i]))
        for loop, (uu, vv) in zip(f.loops, ((i, zi), (i + 1, zi), (i + 1, zi + 1), (i, zi + 1))):
            loop[uv].uv = (uu / (len(path) - 1), vv / nz)
for f in bm.faces:
    c = f.calc_center_median()
    if f.normal.dot(mathutils.Vector((c.x, c.y, 0))) < 0:
        f.normal_flip()
bm.to_mesh(lab_me)
bm.free()
label = bpy.data.objects.new("Label", lab_me)
scene.collection.objects.link(label)
sw = label.modifiers.new("hug", "SHRINKWRAP")
sw.target = glass
sw.wrap_mode = "OUTSIDE_SURFACE"
sw.offset = 0.00025
label.modifiers.new("paper", "SOLIDIFY").thickness = 0.00012
smooth(label, 30)


# ---------------------------------------------------------------- 2) MATERIALS
def principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), m.node_tree


def setin(b, **kv):
    for k, v in kv.items():
        k2 = k.replace("_", " ")
        if k2 in b.inputs:
            b.inputs[k2].default_value = v


if lvl == 0:
    clay, b, _ = principled("Clay")
    setin(b, Base_Color=(0.6, 0.6, 0.6, 1), Roughness=0.6)
    for o in scene.objects:
        if o.type == "MESH":
            o.data.materials.append(clay)
else:
    glass_m, b, _ = principled("Glass")
    setin(b, Base_Color=(0.96, 0.985, 0.975, 1), Roughness=0.015, IOR=1.52, Transmission_Weight=1.0)
    if NOREFL:  # owner: no reflections on the product; light still refracts through the glass
        setin(b, Specular_IOR_Level=0.0)
    for o in (glass, bead, *[o for o in scene.objects if o.name.startswith("Jar_Thread")]):
        o.data.materials.append(glass_m)

    honey_m, b, nt = principled("Honey")
    setin(b, Base_Color=(1.0, 0.96, 0.88, 1), Roughness=0.04, IOR=1.49, Transmission_Weight=1.0)
    if NOREFL:
        setin(b, Specular_IOR_Level=0.0)
    absorb = nt.nodes.new("ShaderNodeVolumeAbsorption")
    absorb.inputs["Color"].default_value = (0.985, a.honey_g, 0.06, 1) if NATURAL else (0.975, 0.775, 0.125, 1)  # through ~5 cm: red passes, green half, blue mostly absorbed
    absorb.inputs["Density"].default_value = a.honey_d if NATURAL else 52.0
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    if CREATIVE:  # faint natural haze so light from beneath glows up through the honey
        sc = nt.nodes.new("ShaderNodeVolumeScatter")
        sc.inputs["Color"].default_value = (1.0, 0.78, 0.36, 1)
        sc.inputs["Density"].default_value = 9.0
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(absorb.outputs["Volume"], add.inputs[0])
        nt.links.new(sc.outputs["Volume"], add.inputs[1])
        nt.links.new(add.outputs["Shader"], out.inputs["Volume"])
    else:
        nt.links.new(absorb.outputs["Volume"], out.inputs["Volume"])
    honey.data.materials.append(honey_m)

    gold_m, b, nt = principled("Lid gold")
    setin(b, Base_Color=(0.95, 0.70, 0.30, 1), Metallic=1.0, Roughness=0.2, Anisotropic=0.45, Coat_Weight=0.3,
          Coat_Roughness=0.08)
    if NOREFL:  # satin brushed gold: soft gradients, no crisp hotspots
        setin(b, Roughness=0.44, Coat_Weight=0.0)
    for o in (lid, curl, emb):
        o.data.materials.append(gold_m)

    lab_m, b, nt = principled("Label")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(ROOT / a.label_print))
    foil = nt.nodes.new("ShaderNodeTexImage")
    foil.image = bpy.data.images.load(str(ROOT / a.label_foil))
    foil.image.colorspace_settings.name = "Non-Color"
    gold = nt.nodes.new("ShaderNodeMix")
    gold.data_type = "RGBA"
    nt.links.new(foil.outputs["Color"], gold.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], gold.inputs[6])
    gold.inputs[7].default_value = (1.0, 0.74, 0.32, 1)
    # the label's back (seen through the honey when the jar turns) is the plain ink layer, not a mirrored print
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    back = nt.nodes.new("ShaderNodeMix")
    back.data_type = "RGBA"
    nt.links.new(geo.outputs["Backfacing"], back.inputs["Factor"])
    nt.links.new(gold.outputs[2], back.inputs[6])
    back.inputs[7].default_value = (0.045, 0.085, 0.06, 1)
    nt.links.new(back.outputs[2], b.inputs["Base Color"])
    nt.links.new(foil.outputs["Color"], b.inputs["Metallic"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.6
    rough.inputs["To Max"].default_value = 0.22
    nt.links.new(foil.outputs["Color"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], b.inputs["Roughness"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(foil.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if NOREFL:
        setin(b, Specular_IOR_Level=0.15)
    label.data.materials.append(lab_m)

# ---------------------------------------------------------------- 3) ENVIRONMENT
world = bpy.data.worlds.new("Studio")
world.use_nodes = True
wn = world.node_tree
bg = next(n for n in wn.nodes if n.type == "BACKGROUND")
if lvl >= 2:
    env = wn.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(ROOT / "env/studio_small_09_2k.hdr"))
    mapping = wn.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(110))
    coord = wn.nodes.new("ShaderNodeTexCoord")
    wn.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    wn.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    wn.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55 * a.light
if NATURAL:
    # real daylight: a sunny meadow (Poly Haven CC0) lights the scene; the sun sits behind the jar so it shines
    # through the honey, and the trees fall into soft green bokeh behind the table
    env.image = bpy.data.images.load(str(ROOT / "env" / a.hdri))
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(a.sun_rot))
    bg.inputs["Strength"].default_value = a.sky
    warm = wn.nodes.new("ShaderNodeMix")  # golden-hour warmth over the cool morning sky
    warm.data_type = "RGBA"
    warm.blend_type = "MULTIPLY"
    warm.inputs["Factor"].default_value = 1.0
    warm.inputs[7].default_value = (1.0, 0.86, 0.70, 1)
    wn.links.new(env.outputs["Color"], warm.inputs[6])
    wn.links.new(warm.outputs[2], bg.inputs["Color"])

    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -0.2, 0))
    table = bpy.context.active_object
    table.name = "Table"
    table.scale = (0.9, 0.84, 1)
    tb_m, b, nt = principled("Oak table")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.4, 1.4, 1.4)
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(90))
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    maps = {}
    for key, cs in (("Diffuse", "sRGB"), ("Rough", "Non-Color"), ("nor_gl", "Non-Color")):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(ROOT / f"env/wood_table_001/{key}.jpg"))
        t.image.colorspace_settings.name = cs
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        maps[key] = t
    lift = nt.nodes.new("ShaderNodeBrightContrast")  # lighter oak: warmer, more natural than the dark varnish
    lift.inputs["Bright"].default_value = 0.10
    gam = nt.nodes.new("ShaderNodeGamma")
    gam.inputs["Gamma"].default_value = 0.72
    nt.links.new(maps["Diffuse"].outputs["Color"], gam.inputs["Color"])
    nt.links.new(gam.outputs["Color"], lift.inputs["Color"])
    nt.links.new(lift.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(maps["Rough"].outputs["Color"], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(maps["nor_gl"].outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    setin(b, Specular_IOR_Level=0.18)
    table.data.materials.append(tb_m)

    # gold reflector card behind the jar, as honey photographers use: bounces sunlight back through the honey.
    # Only visible through the honey: hidden from the camera, from reflections and from lighting anything else.
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.075, 0.042), rotation=(math.radians(90), 0, 0))
    refl = bpy.context.active_object
    refl.name = "Gold_Reflector"
    refl.scale = (0.11, 0.09, 1)
    rm = bpy.data.materials.new("Gold reflector")
    rm.use_nodes = True
    rt = rm.node_tree
    rem = rt.nodes.new("ShaderNodeEmission")
    rem.inputs["Color"].default_value = (1.0, 0.84, 0.60, 1)
    rem.inputs["Strength"].default_value = a.reflector
    rt.links.new(rem.outputs["Emission"], next(n for n in rt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    refl.data.materials.append(rm)
    refl.visible_camera = refl.visible_glossy = refl.visible_diffuse = refl.visible_shadow = False
    refl.visible_volume_scatter = False

    # a few tiny air bubbles risen near the honey top, as in any real jar
    import random
    rnd = random.Random(11)
    bub_m, b, _ = principled("Air bubble")
    setin(b, Base_Color=(1, 1, 1, 1), Roughness=0.0, IOR=1 / 1.49, Transmission_Weight=1.0, Specular_IOR_Level=0.3)
    for i in range(a.bubbles):
        ang_ = rnd.uniform(0, 2 * math.pi)
        rad_ = rnd.uniform(0.004, 0.026)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rnd.uniform(0.00035, 0.0011), segments=16, ring_count=8,
                                             location=(rad_ * math.cos(ang_), rad_ * math.sin(ang_),
                                                       HONEY_TOP - rnd.uniform(0.0015, 0.012)))
        bb_ = bpy.context.active_object
        bb_.name = f"Honey_Bubble_{i}"
        smooth(bb_, 80)
        bb_.data.materials.append(bub_m)

    # wooden honey dipper resting on the table, a little honey dripped under its head
    bpy.ops.import_scene.gltf(filepath=str(ROOT.parent / "export/dipper.glb"))
    dip = bpy.data.objects["Dipper"]
    for o in list(bpy.data.objects):
        if o.name == "Dipper_Honey":
            bpy.data.objects.remove(o)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    dip.select_set(True)
    bpy.context.view_layer.objects.active = dip
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)  # mesh now stands along world Z
    # lay it down: handle toward the back left, head resting on the table in front
    # real wood grain on the dipper (light beech tone from the oak scan), grain running along the handle
    wm, b, nt = principled("Dipper wood")
    tco = nt.nodes.new("ShaderNodeTexCoord")
    mpw = nt.nodes.new("ShaderNodeMapping")
    mpw.inputs["Scale"].default_value = (6.0, 6.0, 1.2)
    nt.links.new(tco.outputs["Object"], mpw.inputs["Vector"])
    wt = nt.nodes.new("ShaderNodeTexImage")
    wt.image = bpy.data.images.load(str(ROOT / "env/wood_table_001/Diffuse.jpg"))
    wt.projection = "BOX"
    wt.projection_blend = 0.3
    nt.links.new(mpw.outputs["Vector"], wt.inputs["Vector"])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.75
    hsv.inputs["Value"].default_value = 2.1
    nt.links.new(wt.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], b.inputs["Base Color"])
    setin(b, Roughness=0.62, Specular_IOR_Level=0.2)
    dip.data.materials.clear()
    dip.data.materials.append(wm)
    dip.rotation_mode = "XYZ"  # glTF imports use quaternions
    dip.rotation_euler = (0, math.radians(-90 + 4), math.radians(215))
    bpy.context.view_layer.update()
    bb = [dip.matrix_world @ mathutils.Vector(c) for c in dip.bound_box]
    dip.location += mathutils.Vector((0, 0, -min(v.z for v in bb)))
    dip.location += mathutils.Vector((0.05, -0.065, 0))
    bpy.context.view_layer.update()
    # head end = lowest-index extreme along the dipper axis; find the thick end by vertex radius
    axis = (dip.matrix_world.to_3x3() @ mathutils.Vector((0, 0, 1))).normalized()
    vs = [dip.matrix_world @ v.co for v in dip.data.vertices]
    proj = [v.dot(axis) for v in vs]
    lo, hi = min(proj), max(proj)
    end_lo = [v for v, pj in zip(vs, proj) if pj < lo + 0.02]
    end_hi = [v for v, pj in zip(vs, proj) if pj > hi - 0.02]
    head = max((end_lo, end_hi), key=lambda e: max(abs((v - sum(e, mathutils.Vector()) / len(e)).dot(mathutils.Vector((0, 0, 1)))) for v in e))
    hc = sum(head, mathutils.Vector()) / len(head)
    hm, b, nt = principled("Honey drip")
    setin(b, Base_Color=(0.50, 0.17, 0.01, 1), Subsurface_Weight=1.0, Subsurface_Radius=(1.0, 0.3, 0.05),
          Subsurface_Scale=0.004, Roughness=0.12, IOR=1.49, Specular_IOR_Level=0.35)
    bm = bmesh.new()
    ring = []
    for i in range(96):
        th = 2 * math.pi * i / 96
        rr = 0.016 * (1 + 0.16 * math.sin(2 * th + 0.7) + 0.08 * math.sin(5 * th + 1.9))
        ring.append(bm.verts.new((hc.x + rr * math.cos(th) * 1.3, hc.y + rr * math.sin(th), 0.0012)))
    bm.faces.new(ring)
    me_d = bpy.data.meshes.new("Honey_Drip")
    bm.to_mesh(me_d)
    bm.free()
    drip = bpy.data.objects.new("Honey_Drip", me_d)
    scene.collection.objects.link(drip)
    sd = drip.modifiers.new("depth", "SOLIDIFY")
    sd.thickness = 0.0012
    sd.offset = -1
    bd = drip.modifiers.new("meniscus", "BEVEL")
    bd.width = 0.0005
    bd.segments = 3
    smooth(drip, 60)
    drip.data.materials.append(hm)
elif CREATIVE:
    def emit_mat(name, color_node_fn, strength):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = m.node_tree
        for n in list(t.nodes):
            if n.type != "OUTPUT_MATERIAL":
                t.nodes.remove(n)
        em = t.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = strength
        color_node_fn(t, em.inputs["Color"])
        t.links.new(em.outputs["Emission"], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
        return m

    # dark warm floor, matte, no reflections
    bpy.ops.mesh.primitive_plane_add(size=1.6, location=(0, 0.3, -0.0004))
    floor = bpy.context.active_object
    floor.name = "Floor"
    fl_m, b, _ = principled("Floor")
    setin(b, Base_Color=(0.075, 0.042, 0.018, 1), Roughness=0.92, Specular_IOR_Level=0.0)
    floor.data.materials.append(fl_m)

    # glowing light pad under the jar: honey is lit from beneath, as studios photograph honey
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=0.08, fill_type="NGON", location=(0, 0, 0))
    pad = bpy.context.active_object
    pad.name = "Light_Pad"

    def pad_col(t, sock):
        tc = t.nodes.new("ShaderNodeTexCoord")
        grad = t.nodes.new("ShaderNodeTexGradient")
        grad.gradient_type = "SPHERICAL"
        mp = t.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (12.5, 12.5, 12.5)
        t.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        t.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
        ramp = t.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1)
        mid = ramp.color_ramp.elements.new(0.3)
        mid.color = (0.45, 0.17, 0.02, 1)
        ramp.color_ramp.elements[2].position = 0.62
        ramp.color_ramp.elements[-1].color = (1.0, 0.62, 0.22, 1)
        t.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
        t.links.new(ramp.outputs["Color"], sock)
    pm = emit_mat("Light pad", pad_col, a.pad)
    pt = pm.node_tree
    em_ = next(n for n in pt.nodes if n.type == "EMISSION")
    dif = pt.nodes.new("ShaderNodeBsdfDiffuse")
    dif.inputs["Color"].default_value = (0.075, 0.042, 0.018, 1)
    addp = pt.nodes.new("ShaderNodeAddShader")
    pt.links.new(em_.outputs["Emission"], addp.inputs[0])
    pt.links.new(dif.outputs["BSDF"], addp.inputs[1])
    pt.links.new(addp.outputs["Shader"], next(n for n in pt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    pad.data.materials.append(pm)
    pad.visible_glossy = False

    # backlit honeycomb wall, softened by depth of field
    WALL_W = 0.64
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.30, WALL_W / 1.6 / 2 - 0.02), rotation=(math.radians(90), 0, 0))
    wall = bpy.context.active_object
    wall.name = "Honeycomb_Wall"
    wall.scale = (WALL_W, WALL_W / 1.6, 1)

    def wall_col(t, sock):
        tx = t.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(str(ROOT / "env/honeycomb-backdrop.png"))
        t.links.new(tx.outputs["Color"], sock)
    wall.data.materials.append(emit_mat("Honeycomb wall", wall_col, a.wall))
    wall.visible_glossy = False

    # honey splash around the base (shape from the site's splash simulation)
    with bpy.data.libraries.load(str(ROOT.parent / "work/splash/splash_blend.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if n in ("splash", a.splash)]
    for o in dst.objects:
        scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    spl = next(o for o in dst.objects if o.name.startswith(a.splash))
    mw = spl.matrix_world.copy()
    spl.parent = None
    spl.matrix_world = mw
    for o in dst.objects:
        if o is not spl:
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    bb = [spl.matrix_world @ mathutils.Vector(c) for c in spl.bound_box]
    w = max(max(v.x for v in bb) - min(v.x for v in bb), max(v.y for v in bb) - min(v.y for v in bb))
    k = a.splash_w / w
    spl.matrix_world = (mathutils.Matrix.Rotation(math.radians(a.splash_rot), 4, "Z")
                        @ mathutils.Matrix.Diagonal((k, k, k * a.splash_z, 1)) @ spl.matrix_world)
    bpy.context.view_layer.update()
    bb = [spl.matrix_world @ mathutils.Vector(c) for c in spl.bound_box]
    spl.location -= mathutils.Vector(((max(v.x for v in bb) + min(v.x for v in bb)) / 2,
                                       (max(v.y for v in bb) + min(v.y for v in bb)) / 2, min(v.z for v in bb) + 0.0004))
    spl.name = "Honey_Splash"
    # the crown rises behind the jar: cut its front half away so the label stays clear
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(spl.data)
    inv = spl.matrix_world.inverted()
    co = inv @ mathutils.Vector((0, 0.004, 0))
    no = (spl.matrix_world.to_3x3().transposed() @ mathutils.Vector((0, 1, 0))).normalized()
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_inner=True)
    bm.to_mesh(spl.data)
    bm.free()
    for p_ in spl.data.polygons:
        p_.use_smooth = True
    sp_m, b, nt = principled("Honey splash")
    # dense amber honey with light scattering inside (as on the site's splash); a soft wet sheen, no hard highlights
    setin(b, Base_Color=(0.60, 0.16, 0.005, 1), Subsurface_Weight=1.0, Subsurface_Radius=(1.0, 0.26, 0.03),
          Subsurface_Scale=0.01, Roughness=0.18, IOR=1.49, Specular_IOR_Level=0.3)
    spl.data.materials.clear()
    spl.data.materials.append(sp_m)

    # shallow honey pool the jar stands in: the splash rises out of it
    bm = bmesh.new()
    ring = []
    for i in range(160):
        th = 2 * math.pi * i / 160
        rr = 0.066 * (1 + 0.10 * math.sin(3 * th + 1.1) + 0.06 * math.sin(5 * th + 0.4) + 0.035 * math.sin(11 * th + 2.0))
        ring.append(bm.verts.new((rr * math.cos(th), rr * math.sin(th), 0.0016)))
    bm.faces.new(ring)
    bm.to_mesh(me_p := bpy.data.meshes.new("Honey_Pool"))
    bm.free()
    pool = bpy.data.objects.new("Honey_Pool", me_p)
    scene.collection.objects.link(pool)
    so = pool.modifiers.new("depth", "SOLIDIFY")
    so.thickness = 0.0016
    so.offset = -1
    bv = pool.modifiers.new("meniscus", "BEVEL")
    bv.width = 0.0007
    bv.segments = 3
    smooth(pool, 60)
    pool.data.materials.append(sp_m)
if lvl >= 2 and not NOREFL:
    me = bpy.data.meshes.new("Sweep")
    bm = bmesh.new()
    prof = []
    for i in range(25):
        t = i / 24
        if t < 0.5:
            prof.append((-0.6 + 0.9 * (t / 0.5), 0.0))
        else:
            th = (t - 0.5) / 0.5 * math.pi / 2
            prof.append((0.3 + 0.18 * math.sin(th), 0.18 * (1 - math.cos(th))))
    prof.append((0.48, 0.6))
    rows = [[bm.verts.new((x, y_, z)) for (y_, z) in prof] for x in (-0.7, 0.7)]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    bm.to_mesh(me)
    bm.free()
    sweep = bpy.data.objects.new("Sweep", me)
    scene.collection.objects.link(sweep)
    smooth(sweep, 80)
    sw_m, b, nt = principled("Sweep")
    setin(b, Base_Color=(0.80, 0.63, 0.40, 1), Roughness=0.78, Specular_IOR_Level=0.2)
    grad_c = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.40, 0.25, 0.12, 1)
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (0.72, 0.56, 0.36, 1)
    nt.links.new(grad_c.outputs["Object"], sep.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 0.4
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    sweep.data.materials.append(sw_m)
elif lvl < 2:
    bg.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
    bg.inputs["Strength"].default_value = 1.0
scene.world = world

# ---------------------------------------------------------------- 4) CAMERA + STUDIO LIGHTING + GRADE
target = mathutils.Vector((0, 0, 0.047))
cam_d = bpy.data.cameras.new("Camera")
cam_d.lens = 100
cam = bpy.data.objects.new("Camera", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = target + mathutils.Vector((0.07, -0.52, 0.085))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()


def area(name, loc, energy, size, size_y=None, color=(1, 1, 1), aim=target, spread=180):
    ld = bpy.data.lights.new(name, "AREA")
    ld.spread = math.radians(spread)  # like a softbox grid: keeps light off the floor and backdrop
    ld.energy = energy * a.light
    ld.color = color
    if size_y:
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size, size_y
    else:
        ld.size = size
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (aim - mathutils.Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


if lvl >= 3 and NATURAL:
    target = mathutils.Vector((0.004, 0, 0.05))
    cam.location = target + mathutils.Vector((0.07, -0.52, a.cam_z)) * 1.3
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.dof.use_dof = True
    cam_d.dof.focus_distance = (mathutils.Vector((0, 0, 0.046)) - cam.location).length - 0.03
    cam_d.dof.aperture_fstop = 3.2
    # white bounce card in front (as photographers use against backlight): lifts the label, never seen in the glass
    card = area("Bounce card", (0.03, -0.45, 0.10), 6 * a.fill / max(a.light, 1e-6) * 0.025, 0.5, 0.3, (1.0, 0.97, 0.92),
                aim=mathutils.Vector((0, 0, 0.045)), spread=90)
    card.visible_glossy = False
elif lvl >= 3 and CREATIVE:
    target = mathutils.Vector((0, 0, 0.052))
    cam.location = target + mathutils.Vector((0.07, -0.52, 0.08)) * 1.22
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.dof.use_dof = True
    cam_d.dof.focus_distance = (target - cam.location).length - 0.025
    cam_d.dof.aperture_fstop = 5.6
    area("Key softbox", (0.02, -0.42, 0.27), 18, 0.36, 0.48, (1.0, 0.95, 0.88), spread=70)
    area("Top", (0.0, -0.05, 0.42), 2.2, 0.5, None, (1.0, 0.97, 0.94), spread=60)
    area("Fill", (-0.34, -0.30, 0.14), 2.2, 0.5, None, (1.0, 0.98, 0.95), spread=45)
    # hidden warm light at the bottom of the honey, shining up: the honey glows from beneath
    glow = area("Honey underlight", (0, 0, 0.0075), a.glow / max(a.light, 1e-6), 0.04, None, (1.0, 0.80, 0.45),
                aim=mathutils.Vector((0, 0, 1)))
    glow.visible_camera = glow.visible_glossy = glow.visible_transmission = False
elif lvl >= 3:
    cam_d.dof.use_dof = True
    cam_d.dof.focus_distance = (target - cam.location).length - 0.025
    cam_d.dof.aperture_fstop = 8
    area("Key softbox", (0.02, -0.42, 0.27), 16, 0.36, 0.48, (1.0, 0.95, 0.88), spread=70)
    area("Strip L", (-0.20, 0.10, 0.13), 9, 0.04, 0.42, (1.0, 0.97, 0.93), aim=mathutils.Vector((0, 0, 0.07)), spread=30)
    area("Strip R", (0.22, 0.06, 0.13), 9, 0.04, 0.42, (1.0, 0.93, 0.82), aim=mathutils.Vector((0, 0, 0.07)), spread=30)
    area("Top", (0.0, -0.05, 0.42), 6, 0.5, None, (1.0, 0.97, 0.94), spread=60)
    area("Honey glow", (0.0, 0.13, 0.04), 7, 0.06, 0.04, (1.0, 0.82, 0.55), aim=mathutils.Vector((0, 0, 0.04)), spread=18)
    area("Fill", (-0.34, -0.30, 0.14), 2.2, 0.5, None, (1.0, 0.98, 0.95), spread=45)
    # warm glow painted on the backdrop right behind the jar: seen through the glass, it makes the honey glow golden
    area("Backdrop glow", (0.0, 0.05, 0.05), 14, 0.10, 0.10, (1.0, 0.78, 0.45), aim=mathutils.Vector((0, 0.40, 0.09)), spread=70)
elif lvl == 2:
    area("Key", (-0.3, -0.3, 0.3), 25, 0.4)
else:
    area("Key", (-0.3, -0.4, 0.4), 30, 0.5)
    area("Fill", (0.4, -0.3, 0.2), 10, 0.6)

r = scene.render
r.engine = "CYCLES"
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 24
scene.cycles.transmission_bounces = 24
scene.cycles.transparent_max_bounces = 16
scene.cycles.volume_bounces = 4
scene.cycles.caustics_refractive = False
scene.cycles.caustics_reflective = False
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as exc:
    print("GPU unavailable:", exc)
r.resolution_x = a.size
r.resolution_y = a.size if a.square else int(a.size * 1.25)
r.image_settings.file_format = "PNG"
vs = scene.view_settings
vts = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items]
vs.view_transform = next((v for v in vts if "PBR Neutral" in v), "Standard")  # keeps product colours true
looks = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["look"].enum_items]
pick = next((l for l in looks if l.endswith("Medium High Contrast") and "AgX" not in l), None)
if pick and lvl >= 3:
    vs.look = pick
vs.exposure = a.exposure
if NATURAL and a.cutout:  # web cut-out: honey still refracts the daylight scene, only the camera sees transparency
    scene.render.film_transparent = True
    tb = bpy.data.objects.get("Table")
    if tb:
        tb.visible_camera = False  # still seen through the honey; the web page adds a soft contact shadow
    cam_d.dof.use_dof = False
if NATURAL and a.no_props:
    for n_ in ("Dipper", "Honey_Drip"):
        if bpy.data.objects.get(n_):
            bpy.data.objects[n_].hide_render = True
if a.lens:
    cam_d.lens = a.lens
    cam_d.dof.focus_distance = (mathutils.Vector((0, 0, 0.046)) - cam.location).length - 0.03
if a.ingredients:  # flavour ingredients beside / behind the jar (owner, 2026-12-05)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import jar_ingredients
    print("INGREDIENTS", len(jar_ingredients.build(a.ingredients, ROOT, principled, setin)))
product = [o for o in scene.objects if o.name.startswith(("Jar_", "Honey", "Lid", "Label")) and o.name not in ("Honey_Drip",)]
if a.turns:
    pivot = bpy.data.objects.new("Turntable", None)
    scene.collection.objects.link(pivot)
    for o in product:
        mw = o.matrix_world.copy()
        o.parent = pivot
        o.matrix_world = mw
    for n_ in range(a.turns):
        pivot.rotation_euler = (0, 0, 2 * math.pi * n_ / a.turns)  # frame 00 = front
        r.filepath = a.out.format(n=f"{n_:02d}")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", r.filepath)
else:
    r.filepath = a.out
    bpy.ops.render.render(write_still=True)
    print("RENDERED", a.stage, a.out)

if a.save:
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / f"{a.name}.blend"))
    for o in scene.objects:
        o.select_set(o.name.startswith(("Jar_", "Honey", "Lid", "Label")) and o.name != "Honey_Splash")
    bpy.ops.export_scene.gltf(filepath=str(ROOT / f"{a.name}.glb"), use_selection=True, export_apply=True,
                              export_image_format="WEBP")
    print("SAVED", ROOT)
