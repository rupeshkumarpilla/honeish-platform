"""Flavour ingredients set around the HONEISH 250 g hex jar (owner, 2026-12-05: "if it says cardamom, add natural
cardamoms beside or behind it"). Called by hex_jar_250g.py --ingredients <flavour>.

  original  honeycomb: one piece standing behind-left, one small piece lying beside the jar (modelled here)
  ginger    Poly Haven "food_ginger_01" (CC0 scan): one root beside-right in front, one behind-left
  lemon     Poly Haven "lemon" (CC0 scan): one behind-right, one beside-left
  cinnamon  quills (rolled bark, modelled here): a small bundle lying front-left, two behind-right
  cardamom  green pods (three-lobed, modelled here): a loose pile front-left, a few front-right

Jar: centre at the origin, radius 33.5 mm, base on z = 0; the camera looks from -Y. Front props stay low (under the
label, which starts 16 mm up) or beside the jar so the label stays clear. All objects are named Ingr_*.
"""
import math
import random

import bmesh
import bpy
import mathutils

MM = 0.001


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _mesh_from(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return _link(bpy.data.objects.new(name, me))


def _place(ob, x, y, z=None, rot=(0, 0, 0)):
    ob.rotation_euler = rot
    ob.location = (x, y, 0)
    bpy.context.view_layer.update()
    if z is None:  # rest on the table
        zmin = min((ob.matrix_world @ mathutils.Vector(c)).z for c in ob.bound_box)
        ob.location.z -= zmin
    else:
        ob.location.z = z


def _noise_bump(nt, b, scale, strength, detail=6):
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = detail
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.0004
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return tex


def _tint(nt, b, c1, c2, scale):
    """Base colour varied between two natural tones with a soft noise."""
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])


def _gltf(root, folder, file, length, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(root / "env/props" / folder / file))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    for o in new:
        if o.parent:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
    ob = meshes[0]
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.name = name
    bpy.context.view_layer.update()
    ob.rotation_mode = "XYZ"
    k = length / max(ob.dimensions)
    ob.scale = (ob.scale[0] * k, ob.scale[1] * k, ob.scale[2] * k)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    d = list(ob.dimensions)
    low = d.index(min(d))  # lay the scan flat: its thinnest axis becomes up
    if low != 2:
        ob.rotation_euler = (math.pi / 2, 0, 0) if low == 1 else (0, math.pi / 2, 0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    if ob.dimensions.y > ob.dimensions.x:  # long axis along X, so yaw 0 shows the side to the camera
        ob.rotation_euler = (0, 0, math.pi / 2)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")  # predictable placement
    return ob


def _copy(ob, name):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    return _link(c)


# ---------------------------------------------------------------- cardamom
def _cardamom_pod(name, mat, rng):
    """Green cardamom: ~15 mm long, three soft lobes, pointed at the tip, fuller at the stalk end."""
    L, R = rng.uniform(15, 18) * MM, rng.uniform(3.9, 4.5) * MM
    nu, nv = 60, 18
    verts, faces = [], []
    for j in range(nv + 1):
        t = j / nv
        rad = R * (math.sin(math.pi * t) ** 0.62) * (1 - 0.18 * t)
        for i in range(nu):
            th = 2 * math.pi * i / nu
            lobe = 1 + 0.15 * math.cos(3 * th) + 0.03 * math.cos(20 * th)  # three lobes + fine ridges along the pod
            verts.append((rad * lobe * math.cos(th), rad * lobe * math.sin(th), (t - 0.5) * L))
    for j in range(nv):
        for i in range(nu):
            a, b = j * nu + i, j * nu + (i + 1) % nu
            faces.append((a, b, b + nu, a + nu))
    ob = _mesh_from(name, verts, faces)
    ob.data.materials.append(mat)
    return ob


def _cardamom(root, principled, setin, rng):
    m, b, nt = principled("Ingr cardamom")
    info = nt.nodes.new("ShaderNodeObjectInfo")  # every pod a slightly different olive green
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.11, 0.17, 0.045, 1)
    ramp.color_ramp.elements[1].color = (0.24, 0.30, 0.09, 1)
    nt.links.new(info.outputs["Random"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    _noise_bump(nt, b, 2200, 0.55, 8)  # dry, wrinkled skin
    setin(b, Roughness=0.82, Specular_IOR_Level=0.2)
    spots = [(-0.052, -0.040, 24), (0.052, -0.046, 9), (-0.074, 0.010, 5)]
    n = 0
    for cx, cy, count in spots:
        for k in range(count):
            pod = _cardamom_pod(f"Ingr_Cardamom_{n}", m, rng)
            ang = rng.uniform(0, 2 * math.pi)
            rr = 0.016 * math.sqrt(rng.random()) * (1.0 if count > 10 else 0.6)
            x, y = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
            layer = 1 if (count > 10 and k > 15) else 0
            _place(pod, x, y, None, (math.pi / 2 + rng.uniform(-0.25, 0.25), rng.uniform(-0.4, 0.4), rng.uniform(0, math.pi)))
            pod.location.z += layer * 0.0062
            n += 1


# ---------------------------------------------------------------- cinnamon
def _quill(name, mat, rng):
    """A cinnamon quill: thin bark rolled in from both edges into a double scroll, ~80 mm long."""
    L = rng.uniform(72, 86) * MM
    r0 = rng.uniform(4.2, 5.2) * MM
    prof = []
    for side in (-1, 1):
        for k in range(26):
            th = math.radians(10 + k * 12.5)
            r = r0 * (1 - 0.00088 * math.degrees(th))
            prof.append((side * r * math.sin(th), -r * math.cos(th)))
    prof.sort(key=lambda p: math.atan2(p[0], -p[1]))
    nl = 10
    verts, faces = [], []
    for j in range(nl + 1):
        z = (j / nl - 0.5) * L
        wob = 0.03 * math.sin(j * 1.7 + rng.random())
        for (x, y) in prof:
            verts.append((x * (1 + wob), y * (1 + wob), z))
    n = len(prof)
    for j in range(nl):
        for i in range(n - 1):
            a = j * n + i
            faces.append((a, a + 1, a + 1 + n, a + n))
    ob = _mesh_from(name, verts, faces)
    ob.modifiers.new("bark", "SOLIDIFY").thickness = 0.55 * MM
    ob.data.materials.append(mat)
    return ob


def _cinnamon(root, principled, setin, rng):
    m, b, nt = principled("Ingr cinnamon")
    _tint(nt, b, (0.20, 0.08, 0.03), (0.32, 0.14, 0.06), 300)
    tex = nt.nodes.new("ShaderNodeTexWave")  # fine bark striations along the quill
    tex.wave_type = "BANDS"
    tex.bands_direction = "Z"
    tex.inputs["Scale"].default_value = 260
    tex.inputs["Distortion"].default_value = 6
    tex.inputs["Detail"].default_value = 4
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    bump.inputs["Distance"].default_value = 0.0003
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    setin(b, Roughness=0.86, Specular_IOR_Level=0.2)
    bundle = [(-0.056, -0.040, 0.0, 0.70), (-0.050, -0.034, 0.0, 0.62), (-0.060, -0.031, 0.0, 0.78), (-0.053, -0.037, 0.0085, 0.66)]
    for i, (x, y, dz, yaw) in enumerate(bundle):
        q = _quill(f"Ingr_Cinnamon_{i}", m, rng)
        _place(q, x, y, None, (math.pi / 2, 0, yaw))
        q.location.z += dz
    for i, (x, y, yaw) in enumerate([(0.056, 0.036, -0.5), (0.062, 0.046, -0.35)]):
        q = _quill(f"Ingr_Cinnamon_b{i}", m, rng)
        _place(q, x, y, None, (math.pi / 2, 0, yaw))


# ---------------------------------------------------------------- honeycomb (original)
def _comb_piece(name, wax, honey, cols, rows, outline, depth):
    """A broken piece of comb: hexagonal wax cells (5.3 mm across) with honey sitting in them."""
    cell, wall = 5.3 * MM, 0.42 * MM
    bm = bmesh.new()
    fill = bmesh.new()
    rc = cell / math.sqrt(3)
    ri = rc - wall / math.cos(math.radians(30))
    for r_ in range(rows):
        for c_ in range(cols):
            x = c_ * cell + (cell / 2 if r_ % 2 else 0)
            y = r_ * rc * 1.5
            if not outline(x, y):
                continue
            ang = [math.radians(30 + 60 * k) for k in range(6)]
            ring_o = [(x + rc * math.cos(a), y + rc * math.sin(a)) for a in ang]
            ring_i = [(x + ri * math.cos(a), y + ri * math.sin(a)) for a in ang]
            vo0 = [bm.verts.new((px, py, 0)) for px, py in ring_o]
            vi0 = [bm.verts.new((px, py, 0)) for px, py in ring_i]
            vo1 = [bm.verts.new((px, py, depth)) for px, py in ring_o]
            vi1 = [bm.verts.new((px, py, depth)) for px, py in ring_i]
            vb = [bm.verts.new((px, py, depth * 0.08)) for px, py in ring_i]
            for k in range(6):
                k2 = (k + 1) % 6
                bm.faces.new((vo0[k], vo0[k2], vo1[k2], vo1[k]))
                bm.faces.new((vi1[k], vi1[k2], vi0[k2], vi0[k]))
                bm.faces.new((vo1[k], vo1[k2], vi1[k2], vi1[k]))
                bm.faces.new((vi0[k], vi0[k2], vo0[k2], vo0[k]))
            bm.faces.new(vb)
            fill.faces.new([fill.verts.new((px, py, depth * 0.8)) for px, py in ring_i])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me2 = bpy.data.meshes.new(name + "_Honey")
    fill.to_mesh(me2)
    fill.free()
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    off = mathutils.Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, depth / 2))
    for me_ in (me, me2):
        for v in me_.vertices:
            v.co -= off
    ob = _link(bpy.data.objects.new(name, me))
    ob.data.materials.append(wax)
    hob = _link(bpy.data.objects.new(name + "_Honey", me2))
    hob.data.materials.append(honey)
    hob.parent = ob
    return ob


def _honeycomb(root, principled, setin, rng):
    wax, b, nt = principled("Ingr wax")
    _tint(nt, b, (0.80, 0.55, 0.16), (0.92, 0.70, 0.28), 400)
    setin(b, Roughness=0.42, Specular_IOR_Level=0.25, Subsurface_Weight=0.6, Subsurface_Radius=(0.003, 0.002, 0.0008))
    hon, b2, nt2 = principled("Ingr comb honey")
    setin(b2, Base_Color=(0.78, 0.40, 0.04, 1), Roughness=0.18, Transmission_Weight=0.55, IOR=1.49,
          Specular_IOR_Level=0.3, Subsurface_Weight=0.4, Subsurface_Radius=(0.004, 0.0015, 0.0003))

    def jag(cx, cy, rx, ry, seed):
        r = random.Random(seed)
        bumps = [r.uniform(0.82, 1.12) for _ in range(9)]

        def inside(x, y):
            a = math.atan2((y - cy) / ry, (x - cx) / rx)
            k = (a + math.pi) / (2 * math.pi) * 9
            i = int(k) % 9
            f = k - int(k)
            lim = bumps[i] * (1 - f) + bumps[(i + 1) % 9] * f
            return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= lim ** 2
        return inside

    big = _comb_piece("Ingr_Comb_0", wax, hon, 12, 13, jag(0.030, 0.026, 0.030, 0.027, 7), 0.016)
    _place(big, -0.056, 0.042, None, (math.radians(74), 0, math.radians(20)))  # stands, cells toward the camera
    small = _comb_piece("Ingr_Comb_1", wax, hon, 7, 7, jag(0.017, 0.014, 0.016, 0.013, 3), 0.012)
    _place(small, 0.058, -0.034, None, (math.radians(58), 0, math.radians(-22)))  # leans beside the jar, cells to camera


# ---------------------------------------------------------------- scans
def _lemon(root, principled, setin, rng):
    a = _gltf(root, "lemon", "lemon_2k.gltf", 0.072, "Ingr_Lemon_0")
    _place(a, 0.056, 0.040, None, (0, 0, math.radians(-18)))
    b = _copy(a, "Ingr_Lemon_1")
    _place(b, -0.062, -0.022, None, (0, math.radians(8), math.radians(22)))


def _ginger(root, principled, setin, rng):
    a = _gltf(root, "food_ginger_01", "food_ginger_01_2k.gltf", 0.095, "Ingr_Ginger_0")
    _place(a, 0.058, -0.036, None, (0, 0, math.radians(-25)))
    b = _copy(a, "Ingr_Ginger_1")
    b.scale = (0.82, 0.82, 0.82)
    _place(b, -0.058, 0.040, None, (0, 0, math.radians(140)))


BUILDERS = {"original": _honeycomb, "ginger": _ginger, "lemon": _lemon, "cinnamon": _cinnamon, "cardamom": _cardamom}


def build(flavour, root, principled, setin):
    flavour = flavour.lower()
    if flavour not in BUILDERS:
        raise SystemExit(f"--ingredients: unknown flavour {flavour!r}, expected one of {sorted(BUILDERS)}")
    BUILDERS[flavour](root, principled, setin, random.Random(5))
    props = [o for o in bpy.context.scene.objects if o.name.startswith("Ingr_")]
    coll = bpy.data.collections.new("Ingr_Set")
    for o in props:
        coll.objects.link(o)
    ld = bpy.data.lights.new("Ingr_Fill", "AREA")
    ld.energy, ld.size, ld.color = 4.0, 0.35, (1.0, 0.95, 0.88)
    lo = _link(bpy.data.objects.new("Ingr_Fill", ld))
    lo.location = (0.05, -0.38, 0.26)
    lo.rotation_euler = (mathutils.Vector((0, 0, 0.02)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    lo.visible_camera = lo.visible_glossy = False
    lo.light_linking.receiver_collection = coll  # lights the ingredients only
    return props
