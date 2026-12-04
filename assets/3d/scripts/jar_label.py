"""The owner's glass jar (FBX) with the HONEISH clear gold-foil label, rendered for the website.

blender -b -P jar_label.py -- --fbx <jar.fbx> --tex <assets/3d/jar-label/tex> --out <dir> --job <job> [--dipper <glb>] [--flavours original,ginger]
jobs: preview (front still per flavour), spin (16-frame turntable per flavour, 720 px), still (900 px three-quarter per
flavour), lineup (five jars, 2200x1100), hero (open jar, honey pouring, lid and CC0 dipper beside it, 1500x1700).
The jar body is scaled to 1 unit tall. The label is a clear film band following the glass; foil = gold metal, ink = cream.
"""
import argparse, math, sys
import bpy
from mathutils import Matrix, Vector

a = argparse.ArgumentParser()
a.add_argument("--fbx"); a.add_argument("--tex"); a.add_argument("--out"); a.add_argument("--job", default="preview")
a.add_argument("--dipper"); a.add_argument("--flavours", default="original,ginger,lemon,cinnamon,cardamom")
a.add_argument("--samples", type=int, default=96)
a.add_argument("--height", type=float, default=1.0, help="jar body height in scene units (build job: 0.09 m, a render scale, not a product dimension)")
a.add_argument("--save", default=None)
a.add_argument("--shape", default="hex", choices=["hex", "round"], help="hex (owner, 2026-12-04): six-sided glass and honey "
               "in the FBX's proportions, keeping the owner's round lid; round: the FBX body as supplied")
A = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
FLAVOURS = A.flavours.split(",")

# measured from the FBX (world units): body z 0.0353..0.0614, outer radius 0.0100 (foot) .. 0.0110 (shoulder)
Z0, Z1 = 0.0353, 0.0614
S = A.height / (Z1 - Z0)
LABEL_GAP = 0.0005 * A.height / 0.09  # label film 0.5 mm off the glass at real scale (no z-fighting)
R_FOOT, R_TOP, Z_TOP = 0.0100, 0.0110, 0.0595


def use_gpu(sc):
    """Render Cycles on the Apple GPU (Metal). factory settings reset the backend to NONE,
    which makes device='GPU' silently fall back to CPU, so set it explicitly every time."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    gpus = [d for d in prefs.devices if d.type == "METAL"]
    for d in prefs.devices:
        d.use = d.type == "METAL"
    sc.cycles.device = "GPU" if gpus else "CPU"
    print("Cycles device:", ", ".join(d.name for d in gpus) or "CPU (no Metal GPU found)")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    use_gpu(sc)
    sc.cycles.samples = A.samples; sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.exposure = -0.35  # one view for every render; owner found 0.0 too bright
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (1, 0.95, 0.88, 1); bg.inputs[1].default_value = 0.12
    return sc


def principled(name, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def glass():
    return principled("Glass", **{"Base Color": (1, 1, 1, 1), "Roughness": 0.03, "IOR": 1.5, "Transmission Weight": 1.0})


def honey():
    # saturated orange-amber, as in the owner's reference photo
    m = principled("Honey", **{"Base Color": (0.98, 0.78, 0.32, 1), "Roughness": 0.04, "IOR": 1.49, "Transmission Weight": 1.0})
    nt = m.node_tree; out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption"); vol.inputs["Color"].default_value = (0.86, 0.66, 0.2, 1); vol.inputs["Density"].default_value = 5.0 / A.height  # yellow gold-brown (owner)  # absorption is per metre: keep the look at any scene scale
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


def gold_lid():
    return principled("Lid", **{"Base Color": (0.83, 0.62, 0.30, 1), "Metallic": 1.0, "Roughness": 0.28})


def label_mat(key):
    m = bpy.data.materials.new(f"Label_{key}"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    foil = nt.nodes.new("ShaderNodeBsdfPrincipled")
    foil.inputs["Base Color"].default_value = (0.86, 0.64, 0.26, 1); foil.inputs["Metallic"].default_value = 1; foil.inputs["Roughness"].default_value = 0.14
    # sparkling gold (owner): fine glitter flakes - each Voronoi cell gets its own roughness and tilt, so flakes glint
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "UV"
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 1400
    nt.links.new(uvn.outputs["UV"], vor.inputs["Vector"])
    rng = nt.nodes.new("ShaderNodeMapRange"); rng.inputs["To Min"].default_value = 0.04; rng.inputs["To Max"].default_value = 0.34
    nt.links.new(vor.outputs["Color"], rng.inputs["Value"]); nt.links.new(rng.outputs["Result"], foil.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], foil.inputs["Normal"])
    ink = nt.nodes.new("ShaderNodeBsdfPrincipled"); ink.inputs["Roughness"].default_value = 0.9; ink.inputs["Specular IOR Level"].default_value = 0.0  # matte print: black ink stays black, not a grey sheen
    tf = nt.nodes.new("ShaderNodeTexImage"); tf.image = bpy.data.images.load(f"{A.tex}/foil.png"); tf.extension = "CLIP"
    ti = nt.nodes.new("ShaderNodeTexImage"); ti.image = bpy.data.images.load(f"{A.tex}/ink-{key}.png"); ti.extension = "CLIP"
    nt.links.new(ti.outputs["Color"], ink.inputs["Base Color"])
    m1 = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(tf.outputs["Alpha"], m1.inputs[0]); nt.links.new(clear.outputs[0], m1.inputs[1]); nt.links.new(foil.outputs[0], m1.inputs[2])
    m2 = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(ti.outputs["Alpha"], m2.inputs[0]); nt.links.new(m1.outputs[0], m2.inputs[1]); nt.links.new(ink.outputs[0], m2.inputs[2])
    nt.links.new(m2.outputs[0], out.inputs["Surface"])
    return m


def label_band(key, seg=256):
    """Clear film following the outer glass between 22% and 80% of the body height; u = 0.5 faces -Y (the camera)."""
    z0, z1 = Z0 + 0.22 * (Z_TOP - Z0), Z0 + 0.80 * (Z_TOP - Z0)
    rows = 24; verts, faces = [], []
    for j in range(rows + 1):
        z = z0 + (z1 - z0) * j / rows
        r = R_FOOT + (R_TOP - R_FOOT) * (z - Z0) / (Z_TOP - Z0) + LABEL_GAP / S
        for i in range(seg + 1):
            th = 2 * math.pi * i / seg - math.pi
            verts.append((r * math.sin(th) * S, -r * math.cos(th) * S, (z - Z0) * S))
    for j in range(rows):
        for i in range(seg):
            a0 = j * (seg + 1) + i; faces.append((a0, a0 + 1, a0 + seg + 2, a0 + seg + 1))
    me = bpy.data.meshes.new("label"); me.from_pydata(verts, [], faces); me.update()
    uv = me.uv_layers.new(name="UV")
    for f in me.polygons:
        for li, vi in zip(f.loop_indices, f.vertices):
            j, i = divmod(vi, seg + 1); uv.data[li].uv = (i / seg, j / rows)
    me.materials.append(label_mat(key))
    for f in me.polygons:
        f.use_smooth = True
    ob = bpy.data.objects.new(f"Label_{key}", me); bpy.context.scene.collection.objects.link(ob)
    ob.visible_glossy = False  # no mirrored ghost of the label inside the glass
    return ob


def jar(key, at=(0, 0, 0), turn=0.0, open_lid=False):
    """Import the owner's jar, scale the body to 1 unit tall with its foot on z=0, swap in real materials, add the label."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=A.fbx)
    new = [o for o in bpy.data.objects if o not in before]
    mesh = next(o for o in new if o.type == "MESH")
    bpy.context.view_layer.update()
    mw = mesh.matrix_world.copy()
    for o in new:
        if o is not mesh:
            bpy.data.objects.remove(o)
    me = mesh.data
    me.transform(mw); mesh.parent = None; mesh.matrix_world = Matrix.Identity(4)
    me.transform(Matrix.Translation((0, 0, -Z0)))
    me.transform(Matrix.Scale(S, 4))
    for i, m in enumerate((gold_lid(), honey(), glass())):
        me.materials[i] = m  # replace in place (FBX slot order: 0 lid, 1 honey, 2 glass) so each face keeps its slot
    for p in me.polygons:
        p.use_smooth = True
    print("HONEISH_SLOTS", [(i, me.materials[i].name, sum(1 for p in me.polygons if p.material_index == i)) for i in range(len(me.materials))])
    lid = None
    if open_lid:  # separate the lid so the jar can stand open
        bpy.ops.object.select_all(action="DESELECT"); mesh.select_set(True); bpy.context.view_layer.objects.active = mesh
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT")
        mesh.active_material_index = 0; bpy.ops.object.material_slot_select(); bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        lid = next(o for o in bpy.context.selected_objects if o is not mesh)
        if not lid.modifiers:
            lid.modifiers.new("Subdiv", "SUBSURF").render_levels = 3
    bpy.ops.object.select_all(action="DESELECT"); mesh.select_set(True); bpy.context.view_layer.objects.active = mesh
    # keep the owner's profile: crease the rims (sharp edges), then subdivide so only the circumference rounds off
    # FBX splits faces apart: weld them back per material (welding across materials fused the honey onto the glass), then
    # pull the honey 0.4 mm in from the glass wall and floor so the two surfaces are not coplanar (asset-QA z-fighting).
    import bmesh
    nv = len(me.vertices); bm = bmesh.new(); bm.from_mesh(me)
    for mi in range(len(me.materials)):
        bmesh.ops.remove_doubles(bm, verts=list({v for f in bm.faces if f.material_index == mi for v in f.verts}), dist=0.0005 * A.height)
    gap = 0.0004 * A.height / 0.09
    hv = {v for f in bm.faces if f.material_index == 1 for v in f.verts}
    zmin = min(v.co.z for v in hv)
    for v in hv:
        r = math.hypot(v.co.x, v.co.y)
        if r > gap * 2:
            v.co.x *= (r - gap) / r; v.co.y *= (r - gap) / r
        if v.co.z < zmin + gap:
            v.co.z += gap
    lift = 0.0006 * A.height / 0.09  # the lid skirt sat 0.25 mm off the glass neck (QA z-fighting): widen the lid 0.6 mm
    for v in {v for f in bm.faces if f.material_index == 0 for v in f.verts}:
        r = math.hypot(v.co.x, v.co.y)
        if r > lift * 2:
            v.co.x *= (r + lift) / r; v.co.y *= (r + lift) / r
    bm.to_mesh(me); bm.free(); print("HONEISH_WELD", nv, "->", len(me.vertices))
    if me.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    cl = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
    for e in bm.edges:  # crease only horizontal rim edges that are genuinely sharp; vertical edges stay smooth
        horiz = abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4
        sharp = (not e.is_manifold) or (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(35))
        e[cl] = 1.0 if (horiz and sharp) else 0.0
    bm.to_mesh(me); bm.free()
    sub = mesh.modifiers.new("Subdiv", "SUBSURF"); sub.levels = 1; sub.render_levels = 3
    root = bpy.data.objects.new(f"Jar_{key}", None); bpy.context.scene.collection.objects.link(root)
    if A.shape == "hex":
        glass_m, honey_m, lid_m = me.materials[2], me.materials[1], me.materials[0]
        bm = bmesh.new(); bm.from_mesh(me)  # the wide reference jar replaces the FBX geometry entirely (its materials stay)
        bmesh.ops.delete(bm, geom=list(bm.faces), context="FACES"); bm.to_mesh(me); bm.free()
        if lid is not None:
            bpy.data.objects.remove(lid)
        g, h, new_lid = hex_body(glass_m, honey_m, lid_m)
        g.parent = root; h.parent = root
        if open_lid:
            lid = new_lid
        else:
            new_lid.parent = root
        lab = label_band_hex(key)
    else:
        lab = label_band(key)
    mesh.parent = root; lab.parent = root
    root.location = at; root.rotation_euler = (0, 0, turn)
    return root, mesh, lid


def hex_r(th, R, k=0.955):
    """Radius of a hexagon (corners at multiples of 60°, so a flat face looks at -Y) with softened corners."""
    a = (th % (math.pi / 3)) - math.pi / 6
    return min(R * math.cos(math.pi / 6) / math.cos(a), R * k)


def ring_mesh(name, rows, seg, mat, cap_bottom=True, cap_top=False):
    """Surface through rows of (z, r(th)), one ring per row, seg points round; optional flat caps."""
    verts, faces = [], []
    for z, rf in rows:
        for i in range(seg):
            th = 2 * math.pi * i / seg; r = rf(th); verts.append((r * math.cos(th), r * math.sin(th), z))
    for j in range(len(rows) - 1):
        for i in range(seg):
            a0, a1 = j * seg + i, j * seg + (i + 1) % seg; faces.append((a0, a1, a1 + seg, a0 + seg))
    if cap_bottom:
        c = len(verts); verts.append((0, 0, rows[0][0])); faces += [(c, (i + 1) % seg, i) for i in range(seg)]
    if cap_top:
        c = len(verts); verts.append((0, 0, rows[-1][0])); b0 = (len(rows) - 1) * seg
        faces += [(c, b0 + i, b0 + (i + 1) % seg) for i in range(seg)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


# Proportions taken from the owner's reference photo of a wide hexagonal honey jar (fractions of the overall height to
# the lid top): corner radius 0.38 (body about 3/4 as wide as tall), body to 0.775, rounded shoulder to a 0.312 neck,
# lid 0.886-1.0 with radius 0.322. Dimensions are a render model, not a confirmed product specification.
H_R, H_NECK, H_WALL, LID_R, LID_Z0 = 0.38, 0.312, 0.016, 0.322, 0.886


def hex_body(glass_m, honey_m, lid_m, seg=96):
    """Wide hexagonal glass body (flat front face), rounded shoulder into a round neck, honey filled to the shoulder, and
    a round screw lid."""
    H = A.height; R, N = H_R * H, H_NECK * H
    hx = lambda s: (lambda th: hex_r(th, R) * s)
    blend = lambda t: (lambda th: hex_r(th, R) * (1 - t) + N * t)
    glass_rows = [(0, hx(0.94)), (0.012 * H, hx(0.985)), (0.03 * H, hx(1)), (0.775 * H, hx(1)), (0.80 * H, blend(0.25)),
                  (0.825 * H, blend(0.6)), (0.845 * H, blend(0.9)), (0.855 * H, lambda th: N), (0.9 * H, lambda th: N)]
    g = ring_mesh("Glass_hex", glass_rows, seg, glass_m)
    sol = g.modifiers.new("Wall", "SOLIDIFY"); sol.thickness = H_WALL * H; sol.offset = -1; sol.use_even_offset = True
    inset = (H_WALL + 0.0015) * H  # honey fills to the inner glass wall (0.15 % gap so the surfaces never coincide)
    hr = lambda th: hex_r(th, R) - inset
    hb = lambda t: (lambda th: hr(th) * (1 - t) + (N - inset) * t)
    honey_rows = [(0.03 * H, lambda th: hr(th) * 0.97), (0.04 * H, hr), (0.775 * H, hr), (0.80 * H, hb(0.25)), (0.815 * H, hb(0.45))]
    h = ring_mesh("Honey_hex", honey_rows, seg, honey_m, cap_bottom=True, cap_top=True)
    L, z0 = LID_R * H, LID_Z0 * H
    lid_rows = [(z0, lambda th: L), (z0 + 0.004 * H, lambda th: L * 1.008), ((1 - 0.012) * H, lambda th: L * 1.008),
                ((1 - 0.004) * H, lambda th: L * 0.985), (H, lambda th: L * 0.955)]
    lid = ring_mesh("Lid_hex", lid_rows, seg, lid_m, cap_bottom=True, cap_top=True)
    return g, h, lid


def label_band_hex(key, seg=288):
    """Clear film on the hexagonal glass between 10% and 74% of the height, like the reference jar's label. u follows arc
    length round the jar and is 0.5 at the centre of the front face (-Y); the texture is 4096 x 1164 to match the band's
    perimeter : height."""
    H = A.height; z0, z1 = 0.10 * H, 0.74 * H; rows = 16; gap = LABEL_GAP
    ths = [math.pi / 2 + 2 * math.pi * i / seg for i in range(seg + 1)]
    pts = [(math.cos(t) * (hex_r(t, H_R * H) + gap), math.sin(t) * (hex_r(t, H_R * H) + gap)) for t in ths]
    arc = [0.0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        arc.append(arc[-1] + math.hypot(x1 - x0, y1 - y0))
    mid = arc[seg // 2]; tot = arc[-1]
    verts, faces = [], []
    for j in range(rows + 1):
        z = z0 + (z1 - z0) * j / rows
        verts += [(x, y, z) for x, y in pts]
    for j in range(rows):
        for i in range(seg):
            a0 = j * (seg + 1) + i; faces.append((a0, a0 + 1, a0 + seg + 2, a0 + seg + 1))
    me = bpy.data.meshes.new("label"); me.from_pydata(verts, [], faces); me.update()
    uv = me.uv_layers.new(name="UV")
    for f in me.polygons:
        for li, vi in zip(f.loop_indices, f.vertices):
            j, i = divmod(vi, seg + 1); uv.data[li].uv = (0.5 + (arc[i] - mid) / tot, j / rows)
    me.materials.append(label_mat(key))
    for f in me.polygons:
        f.use_smooth = True
    ob = bpy.data.objects.new(f"Label_{key}", me); bpy.context.scene.collection.objects.link(ob)
    ob.visible_glossy = False
    return ob


def lights(sc):
    """Owner, 2026-12-04, matching their reference photo: clean studio light — two tall soft strips left and right of the
    camera (the crisp vertical highlights on the glass corners), one soft fill from the front, and a warm back light
    behind the jar so the honey glows saturated amber."""
    target = Vector((0, 0, 0.5 * A.height))
    for name, loc, energy, sx, sy, col in [
        ("strip_left", (-2.2, -2.6, 1.0), 260, 0.7, 3.2, (1, 0.97, 0.93)),
        ("strip_right", (2.4, -2.3, 1.0), 220, 0.7, 3.2, (1, 0.97, 0.93)),
        ("fill_front", (0.3, -4.6, 1.4), 60, 4.0, 4.0, (1, 0.98, 0.95)),
        ("back", (0.0, 3.4, 1.2), 480, 2.6, 2.6, (1, 0.93, 0.8)),
    ]:
        L = bpy.data.lights.new(name, "AREA"); L.shape = "RECTANGLE"; L.size = sx; L.size_y = sy; L.energy = energy; L.color = col
        o = bpy.data.objects.new(name, L); sc.collection.objects.link(o); o.location = Vector(loc) * A.height
        o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()
        L.use_shadow = name == "fill_front"  # only the broad front fill casts a (soft contact) shadow on the floor
    bpy.ops.mesh.primitive_plane_add(size=40); fl = bpy.context.object; fl.is_shadow_catcher = True


def camera(sc, target, dist, height, lens=60, res=(900, 900)):
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(c); sc.camera = c
    c.data.lens = lens; c.data.clip_start = 0.01
    c.location = Vector(target) + Vector((0, -dist, height))
    c.rotation_euler = (Vector(target) - c.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    return c


def render(sc, path):
    sc.render.filepath = path; bpy.ops.render.render(write_still=True); print("HONEISH_RENDER", path)


if A.job == "build":  # one jar per flavour at real scale, no camera/lights: input for the blender-agent-skills QA, turntable and render scripts
    sc = reset()
    for k, key in enumerate(FLAVOURS):
        root, mesh, _ = jar(key, at=(k * A.height * 1.6, 0, 0))
        mesh.name = f"SM_Jar_{key}"; root.name = f"Jar_{key}"
        next(o for o in root.children if o.name.startswith("Label")).name = f"SM_Label_{key}"
    bpy.ops.wm.save_as_mainfile(filepath=A.save)
    print("HONEISH_SAVED", A.save)

elif A.job in ("preview", "spin", "still"):
    for key in FLAVOURS:
        sc = reset(); lights(sc)
        root, _, _ = jar(key)
        camera(sc, (0, 0, 0.52), 2.75, 0.8, res=(720, 720) if A.job == "spin" else (900, 900))
        if A.job == "spin":
            for i in range(16):
                root.rotation_euler = (0, 0, -2 * math.pi * i / 16)
                render(sc, f"{A.out}/jar-{key}-{i:02d}.png")
        else:
            root.rotation_euler = (0, 0, 0 if A.job == "preview" else math.radians(-14))
            render(sc, f"{A.out}/jar-{key}-{'front' if A.job == 'preview' else '06'}.png")

elif A.job == "lineup":
    sc = reset(); lights(sc)
    for k, key in enumerate(FLAVOURS):
        x, y = (k - 2) * 1.25, abs(k - 2) * 0.18
        jar(key, at=(x, y, 0), turn=math.atan2(-x, 10.0 + y))  # each label faces the camera
    camera(sc, (0, 0.2, 0.5), 10.0, 1.5, lens=50, res=(2200, 1100))
    render(sc, f"{A.out}/lineup-flavours.png")

elif A.job == "hero":
    sc = reset(); lights(sc)
    root, mesh, lid = jar(FLAVOURS[0], open_lid=True)
    lid.parent = None
    bpy.context.view_layer.update()
    lz = min((lid.matrix_world @ Vector(c)).z for c in lid.bound_box)
    lid.location = (1.0, 0.38, -lz)  # lid lies beside the jar
    bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=2.6, vertices=48, location=(0, 0, 0.83 + 1.3))
    stream = bpy.context.object; stream.data.materials.append(bpy.data.materials["Honey"])
    if A.dipper:
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=A.dipper)
        new = [o for o in bpy.data.objects if o not in before]; meshes = [o for o in new if o.type == "MESH"]
        dr = bpy.data.objects.new("Dipper", None); sc.collection.objects.link(dr)
        for o in new:
            if o.parent is None:
                o.parent = dr
        bpy.context.view_layer.update()
        cs = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
        ln = max(max(c[i] for c in cs) - min(c[i] for c in cs) for i in range(3))
        dr.scale = (1.5 / ln,) * 3; dr.rotation_euler = (math.radians(90), 0, math.radians(-12)); dr.location = (-0.36, -0.52, 0.09)
    camera(sc, (0.02, -0.1, 0.74), 3.9, 0.95, lens=52, res=(1500, 1700))
    render(sc, f"{A.out}/hero-pour.png")
