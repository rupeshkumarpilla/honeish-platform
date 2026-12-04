"""HONEISH honey-stick tube and portion-pack box in the labelled-jar look: clear packaging, amber honey, gold lids/foil,
and the same clear sticker (cream text, sparkling gold flowers and plants; art in assets/3d/jar-label).

blender -b --factory-startup -P formats_label.py -- --tex <assets/3d/jar-label/tex> --model stick-tube|portion-box --save <x.blend>
         [--flavours original,ginger]

Real scale (metres). Counts follow the catalogue (20 sticks, 30 packs); sizes are illustrative, not packaging specifications.
Every flavour is built side by side under a root empty "<Prefix><flavour>" (Tube_ / Box_), the input for skill_turntables.py.
"""
import argparse, math, sys
import bmesh
import bpy

a = argparse.ArgumentParser()
a.add_argument("--tex"); a.add_argument("--model"); a.add_argument("--save")
a.add_argument("--flavours", default="original,ginger,lemon,cinnamon,cardamom")
A = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
GAP = 0.0005  # every film/sticker sits 0.5 mm off the surface below it (asset QA: no coplanar faces)


# ------------------------------------------------------------------ materials (same values as jar_label.py)
def principled(name, **kw):
    m = bpy.data.materials.new(name)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def honey(density=1.0, coat=0.0):
    m = principled("Honey", **{"Base Color": (1.0, 0.66, 0.16, 1), "Roughness": 0.04, "IOR": 1.49, "Transmission Weight": 1.0})
    nt = m.node_tree; out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.62, 0.26, 0.015, 1); vol.inputs["Density"].default_value = density * 2.8 / 0.09  # per metre
    if coat:  # thin clear straw read as a glossy coat on the honey (avoids a second nested clear surface)
        next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Coat Weight"].default_value = coat
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


def label_mat(key):
    """Clear film: transparent where empty, sparkling gold foil (glitter flakes) for the botanicals, cream ink for text."""
    m = bpy.data.materials.new(f"Label_{key}"); nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); film = nt.nodes.new("ShaderNodeBsdfTransparent")
    foil = nt.nodes.new("ShaderNodeBsdfPrincipled")
    foil.inputs["Base Color"].default_value = (0.86, 0.64, 0.26, 1); foil.inputs["Metallic"].default_value = 1
    ink = nt.nodes.new("ShaderNodeBsdfPrincipled"); ink.inputs["Roughness"].default_value = 0.9
    ink.inputs["Specular IOR Level"].default_value = 0.08  # matte print: black stays black instead of mirroring the studio
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "UV"
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 1400
    nt.links.new(uvn.outputs["UV"], vor.inputs["Vector"])
    rng = nt.nodes.new("ShaderNodeMapRange"); rng.inputs["To Min"].default_value = 0.04; rng.inputs["To Max"].default_value = 0.34
    nt.links.new(vor.outputs["Color"], rng.inputs["Value"]); nt.links.new(rng.outputs["Result"], foil.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], foil.inputs["Normal"])
    tf = nt.nodes.new("ShaderNodeTexImage"); tf.image = bpy.data.images.load(f"{A.tex}/foil.png"); tf.extension = "CLIP"
    ti = nt.nodes.new("ShaderNodeTexImage"); ti.image = bpy.data.images.load(f"{A.tex}/ink-{key}.png"); ti.extension = "CLIP"
    for t in (tf, ti):
        nt.links.new(uvn.outputs["UV"], t.inputs["Vector"])
    nt.links.new(ti.outputs["Color"], ink.inputs["Base Color"])
    m1 = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(tf.outputs["Alpha"], m1.inputs[0])
    nt.links.new(film.outputs[0], m1.inputs[1]); nt.links.new(foil.outputs[0], m1.inputs[2])
    m2 = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(ti.outputs["Alpha"], m2.inputs[0])
    nt.links.new(m1.outputs[0], m2.inputs[1]); nt.links.new(ink.outputs[0], m2.inputs[2])
    nt.links.new(m2.outputs[0], out.inputs["Surface"])
    return m


# ------------------------------------------------------------------ mesh helpers (data API)
def obj(name, me, mats, parent, smooth=True):
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); ob.parent = parent
    return ob


def sharpen(bm, angle=30):
    """Hard edges where faces meet at more than `angle` degrees; smooth shading elsewhere (no averaged rim normals)."""
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle):
            e.smooth = False


def lathe(name, profile, seg=96):
    """Revolve (radius, z) points around Z into one closed surface."""
    bm = bmesh.new(); rings = []
    for i in range(seg):
        t = 2 * math.pi * i / seg
        rings.append([bm.verts.new((r * math.cos(t), r * math.sin(t), z)) for r, z in profile])
    for i in range(seg):
        r0, r1 = rings[i], rings[(i + 1) % seg]
        for j in range(len(profile) - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-8, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); sharpen(bm)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return me


def boxes(name, specs, bevel=0.0):
    """One mesh holding many boxes: specs = [(cx, cy, cz, sx, sy, sz), ...] (centre, full size)."""
    bm = bmesh.new()
    for cx, cy, cz, sx, sy, sz in specs:
        vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=vs); bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=vs)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return me


def open_box(name, w, d, h, t):
    """Open-topped box with wall thickness t, built as one closed shell (outer walls, rim, inner walls, floors)."""
    o = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    i = [(x - math.copysign(t, x), y - math.copysign(t, y)) for x, y in o]
    v = [(x, y, 0) for x, y in o] + [(x, y, h) for x, y in o] + [(x, y, h) for x, y in i] + [(x, y, t) for x, y in i]
    f = [(3, 2, 1, 0)]  # outer floor (down)
    for k in range(4):
        n = (k + 1) % 4
        f += [(k, n, 4 + n, 4 + k), (4 + k, 4 + n, 8 + n, 8 + k), (8 + k, 8 + n, 12 + n, 12 + k)]
    f += [(12, 13, 14, 15)]  # inner floor (up)
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    return me


def band(name, r, z0, z1, seg=256, rows=8):
    """Cylindrical sticker: u runs round the circumference with u = 0.5 facing -Y (the camera), v bottom->top."""
    verts, faces = [], []
    for j in range(rows + 1):
        z = z0 + (z1 - z0) * j / rows
        for i in range(seg + 1):
            th = 2 * math.pi * i / seg - math.pi
            verts.append((r * math.sin(th), -r * math.cos(th), z))
    for j in range(rows):
        for i in range(seg):
            q = j * (seg + 1) + i; faces.append((q, q + 1, q + seg + 2, q + seg + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); uv = me.uv_layers.new(name="UV")
    for f in me.polygons:
        for li, vi in zip(f.loop_indices, f.vertices):
            j, i = divmod(vi, seg + 1); uv.data[li].uv = (i / seg, j / rows)
    return me


def panel(name, w, h, y, zc, u0=(2048 - 700) / 4096, u1=(2048 + 700) / 4096):
    """Flat sticker facing -Y showing the front panel of the wrap art (u0..u1)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, y, zc - h / 2), (w / 2, y, zc - h / 2), (w / 2, y, zc + h / 2), (-w / 2, y, zc + h / 2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UV")
    for li, (u, v) in zip(me.polygons[0].loop_indices, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]):
        uv.data[li].uv = (u, v)
    return me


# ------------------------------------------------------------------ models
def stick_tube(key, root, M):
    R, H, W = 0.040, 0.150, 0.0015  # tube radius, height, wall
    obj(f"SM_Tube_{key}", lathe("tube", [(0, 0), (R - 0.002, 0), (R, 0.002), (R, H), (R - W, H), (R - W, 0.003), (0, 0.003)]),
        [M["clear"]], root)
    lid = obj(f"SM_TubeLid_{key}", lathe("lid", [(0, 0.045), (R + 0.0005, 0.045), (R + 0.0012, 0.0443), (R + 0.0012, 0),
                                                  (R + 0.0002, 0), (R + 0.0002, 0.0435), (0, 0.0435)]), [M["gold"]], root)
    lid.location = (R + R + 0.0012 + 0.0003, 0.012, 0)  # off the tube, standing on the table against it (shows the sticks)
    cores = []
    for i in range(20):  # 20 sticks: an outer ring of 13 and an inner ring of 7
        ring, k, n = (0.026, i, 13) if i < 13 else (0.0125, i - 13, 7)
        t = 2 * math.pi * k / n + (0.2 if i >= 13 else 0)
        x, y, h = ring * math.cos(t), ring * math.sin(t), 0.168 + 0.006 * math.sin(i * 2.1)
        cores.append((x, y, 0.0035 + h / 2, h))

    def sticks(name, items, r, mat):
        bm = bmesh.new()
        for x, y, z, h in items:
            res = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r, radius2=r, depth=h)
            bmesh.ops.translate(bm, vec=(x, y, z), verts=res["verts"])
        sharpen(bm)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        return obj(name, me, [mat], root)
    sticks(f"SM_Sticks_{key}", cores, 0.0046, M["stick"])
    r = R + GAP; z0 = 0.036
    lab = obj(f"SM_Label_{key}", band("label", r, z0, z0 + 2 * math.pi * r / 4.096), [label_mat(key)], root)
    lab.visible_glossy = False


def portion_box(key, root, M):
    w, d, h, t = 0.160, 0.108, 0.072, 0.0025  # outer size and wall
    obj(f"SM_Box_{key}", open_box("box", w, d, h, t), [M["clear"]], root, smooth=False)
    # 30 packs: 5 columns x 2 rows x 3 layers; clear cup, honey inside (2 mm inset), gold foil top
    iw, idp = w - 2 * t, d - 2 * t; px, py, pz = iw / 5, idp / 2, (h - t - 0.004) / 3
    cups, cores, foils = [], [], []
    for i in range(5):
        for j in range(2):
            for k in range(3):
                cx, cy = -iw / 2 + (i + 0.5) * px, -idp / 2 + (j + 0.5) * py
                sx, sy, sz = px * 0.9, py * 0.92, pz * 0.86
                cz = t + 0.0006 + k * pz + sz / 2
                cups.append((cx, cy, cz, sx, sy, sz)); cores.append((cx, cy, cz - 0.0005, sx - 0.004, sy - 0.004, sz - 0.004))
                foils.append((cx, cy, cz + sz / 2 + GAP + 0.0003, sx * 0.96, sy * 0.96, 0.0006))
    obj(f"SM_Cups_{key}", boxes("cups", cups, bevel=0.0018), [M["clear"]], root)
    obj(f"SM_PackHoney_{key}", boxes("cores", cores, bevel=0.0012), [M["pack"]], root)
    obj(f"SM_PackFoil_{key}", boxes("foils", foils), [M["gold"]], root, smooth=False)
    for side, name in ((-1, "L"), (1, "R")):  # gold split lid, opened outward on hinges at the long edges
        f = obj(f"SM_Flap{name}_{key}", boxes("flap", [(-side * w / 4, 0, 0, w / 2, d, 0.0015)], bevel=0.0005), [M["gold"]], root)
        f.location = (side * w / 2, 0, h + 0.001); f.rotation_euler.y = side * math.radians(62)
    lab = obj(f"SM_Label_{key}", panel("label", 0.098, 0.07, -d / 2 - GAP, h / 2), [label_mat(key)], root)
    lab.visible_glossy = False


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.unit_settings.system = "METRIC"
wd = bpy.data.worlds.new("w"); sc.world = wd
next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (1, 0.95, 0.88, 1)
M = {"clear": principled("Clear", **{"Base Color": (1, 1, 1, 1), "Roughness": 0.04, "IOR": 1.49, "Transmission Weight": 1.0}),
     "stick": honey(coat=1.0), "pack": honey(density=0.35), "gold": principled("Gold", **{"Base Color": (0.83, 0.62, 0.30, 1), "Metallic": 1.0, "Roughness": 0.28})}
build, prefix = {"stick-tube": (stick_tube, "Tube_"), "portion-box": (portion_box, "Box_")}[A.model]
for n, key in enumerate(A.flavours.split(",")):
    root = bpy.data.objects.new(f"{prefix}{key}", None); sc.collection.objects.link(root)
    root["honeish_concept"] = 1
    build(key, root, M)
    root.location = (n * 0.3, 0, 0)
bpy.ops.wm.save_as_mainfile(filepath=A.save)
print("HONEISH_SAVED", A.save, len(bpy.data.objects), "objects")
