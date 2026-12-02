"""HONEISH hero: procedural honeycomb + honey drip, rendered with Cycles.

Run (Blender 5.3, background):
  Blender -b --factory-startup --python scripts/3d/hero_scene.py -- --mode preview --out <dir>
  Blender -b --factory-startup --python scripts/3d/hero_scene.py -- --mode poster  --out <dir>
  Blender -b --factory-startup --python scripts/3d/hero_scene.py -- --mode frames  --out <dir>

Modes
  preview  Low-sample stills of key frames for composition checks.
  poster   Frame 0 at full resolution (PNG). This is the LCP image; it must match video frame 0.
  frames   The 72-frame seamless drip loop (PNG sequence). Encode with hero_encode.py.

All geometry is procedural and illustrative. It does not depict a specific product.
"""

import argparse
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

FPS = 24
LOOP_FRAMES = 72  # 3 s; frame 72 == frame 0, so frames 0..71 loop seamlessly.
ASPECT = (1, 1)


# ---------------------------------------------------------------- helpers

def srgb_to_linear(hex_color):
    hex_color = hex_color.lstrip('#')
    out = []
    for i in (0, 2, 4):
        c = int(hex_color[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def set_inputs(node, **values):
    for name, value in values.items():
        key = name.replace('_', ' ')
        if key in node.inputs:
            node.inputs[key].default_value = value
        else:
            print(f'[hero] warning: {node.name} has no input "{key}"')


def new_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree.nodes, mat.node_tree.links


# ---------------------------------------------------------------- materials

def wax_material(name, color, roughness, subsurface):
    mat, nodes, links = new_material(name)
    bsdf = nodes['Principled BSDF']
    set_inputs(
        bsdf,
        Base_Color=srgb_to_linear(color),
        Roughness=roughness,
        Subsurface_Weight=subsurface,
        Subsurface_Radius=(1.0, 0.55, 0.25),
        Subsurface_Scale=0.08,
    )
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 38.0
    noise.inputs['Detail'].default_value = 6.0
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.12
    bump.inputs['Distance'].default_value = 0.02
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def honey_material():
    mat, nodes, links = new_material('Honey')
    bsdf = nodes['Principled BSDF']
    set_inputs(
        bsdf,
        Base_Color=srgb_to_linear('#F2A236'),
        Roughness=0.05,
        IOR=1.49,
        Transmission_Weight=1.0,
        # Low amber emission approximates light scattering through backlit honey (cheaper than volume).
        Emission_Color=srgb_to_linear('#E8921E'),
        Emission_Strength=0.22,
    )
    return mat


def setup_world(page_hex):
    """Camera rays see the exact page colour (seamless edge with the site); lighting rays see a dim warm fill."""
    world = bpy.data.worlds.new('HeroWorld')
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputWorld')
    path = nodes.new('ShaderNodeLightPath')
    cam_bg = nodes.new('ShaderNodeBackground')
    cam_bg.inputs['Color'].default_value = srgb_to_linear(page_hex)
    cam_bg.inputs['Strength'].default_value = 1.0
    fill_bg = nodes.new('ShaderNodeBackground')
    fill_bg.inputs['Color'].default_value = srgb_to_linear('#F4E3C3')
    fill_bg.inputs['Strength'].default_value = 0.15
    mix = nodes.new('ShaderNodeMixShader')
    links.new(path.outputs['Is Camera Ray'], mix.inputs['Fac'])
    links.new(fill_bg.outputs['Background'], mix.inputs[1])
    links.new(cam_bg.outputs['Background'], mix.inputs[2])
    links.new(mix.outputs['Shader'], out.inputs['Surface'])


# ---------------------------------------------------------------- geometry

HEX_R = 0.36       # cell circumradius
WALL = 0.022       # inset per cell (wall = 2 x WALL between neighbours)
DEPTH = 0.42       # cell depth
BASE = 0.18        # midrib thickness below the cell floors


def axial_to_xy(q, r):
    # Flat-top-free layout: pointy-top hexes, rows along x.
    x = HEX_R * math.sqrt(3) * (q + r / 2)
    y = HEX_R * 1.5 * r
    return x, y


def comb_cells(rng):
    """Organic comb outline: an ellipse with a noisy edge."""
    cells = []
    for q in range(-12, 13):
        for r in range(-10, 11):
            x, y = axial_to_xy(q, r)
            edge = 1.0 + rng.uniform(-0.12, 0.12)
            if (x / 3.5) ** 2 + (y / 3.0) ** 2 <= edge:
                cells.append((x, y))
    return cells


def hex_corners(cx, cy, radius):
    return [
        (cx + radius * math.cos(math.radians(60 * i + 30)), cy + radius * math.sin(math.radians(60 * i + 30)))
        for i in range(6)
    ]


def build_comb(cells, wax_mat):
    bm = bmesh.new()
    vert_cache = {}

    def vert(x, y):
        key = (round(x, 4), round(y, 4))
        if key not in vert_cache:
            vert_cache[key] = bm.verts.new((x, y, 0.0))
        return vert_cache[key]

    top_faces = [bm.faces.new([vert(x, y) for x, y in hex_corners(cx, cy, HEX_R)]) for cx, cy in cells]
    boundary = [e for e in bm.edges if e.is_boundary]

    # Rims and cell openings.
    inset = bmesh.ops.inset_individual(bm, faces=top_faces, thickness=WALL, use_even_offset=True)
    # Inset keeps the original faces as the inner openings; discrete extrusion replaces them
    # with floors joined to the rims by new wall faces.
    ext = bmesh.ops.extrude_discrete_faces(bm, faces=top_faces)
    floors = ext['faces']
    bmesh.ops.translate(bm, verts=list({v for f in floors for v in f.verts}), vec=(0, 0, -DEPTH))

    # Outer wall and back.
    ext_edges = bmesh.ops.extrude_edge_only(bm, edges=boundary)
    back_verts = [g for g in ext_edges['geom'] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=back_verts, vec=(0, 0, -(DEPTH + BASE)))
    back_edges = [g for g in ext_edges['geom'] if isinstance(g, bmesh.types.BMEdge) and all(v in back_verts for v in g.verts)]
    bmesh.ops.triangle_fill(bm, edges=back_edges, use_beauty=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new('Comb')
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new('Comb', mesh)
    obj.data.materials.append(wax_mat)
    for poly in mesh.polygons:
        poly.use_smooth = False

    bevel = obj.modifiers.new('Bevel', 'BEVEL')
    bevel.width = 0.008
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    return obj


def build_fills(cells, rng, honey_mat, cap_mat, drip_cell):
    """Honey in most cells (meniscus), pale wax caps on some."""
    bm_honey, bm_cap = bmesh.new(), bmesh.new()
    inner_r = HEX_R - WALL / math.cos(math.radians(30)) - 0.004
    for cx, cy in cells:
        roll = rng.random()
        if (cx, cy) == drip_cell:
            kind, level = 'honey', 0.0
        elif roll < 0.18:
            kind, level = 'empty', None
        elif roll < 0.42:
            kind, level = 'cap', -0.02
        else:
            kind, level = 'honey', -rng.uniform(0.02, 0.16)
        if kind == 'empty':
            continue
        bm = bm_honey if kind == 'honey' else bm_cap
        floor_z = -DEPTH
        ring_top = [bm.verts.new((x, y, level)) for x, y in hex_corners(cx, cy, inner_r)]
        ring_bot = [bm.verts.new((x, y, floor_z)) for x, y in hex_corners(cx, cy, inner_r)]
        # Meniscus (honey) dips in the centre; caps dome outwards.
        centre_offset = -0.03 if kind == 'honey' else 0.022
        centre = bm.verts.new((cx, cy, level + centre_offset))
        mid = [bm.verts.new((cx + (v.co.x - cx) * 0.7, cy + (v.co.y - cy) * 0.7, level + centre_offset * 0.8)) for v in ring_top]
        for i in range(6):
            j = (i + 1) % 6
            bm.faces.new([ring_top[i], ring_top[j], mid[j], mid[i]])
            bm.faces.new([mid[i], mid[j], centre])
            bm.faces.new([ring_bot[j], ring_bot[i], ring_top[i], ring_top[j]])
        bm.faces.new(list(reversed(ring_bot)))
    objs = []
    for name, bm, mat in (('HoneyFill', bm_honey, honey_mat), ('WaxCaps', bm_cap, cap_mat)):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = True
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(mat)
        objs.append(obj)
    return objs


# ---------------------------------------------------------------- drip animation

def drip_state(frame):
    """Deterministic drip: bead B forms under the rim, necks, detaches and free-falls.

    Returns (b_z, b_radius, b_stretch, a_radius, neck_radius). Frame 72 equals frame 0.
    """
    f = frame % LOOP_FRAMES
    release = 46
    if f <= release:
        p = f / release
        b_z = -0.04 - 0.50 * p ** 1.7
        b_r = 0.035 + 0.135 * min(1.0, f / 30) ** 0.7
        stretch = 1.0 + 0.35 * p ** 2
    else:
        t = (f - release) / FPS
        b_z = -0.54 - 0.4 * t - 0.5 * 8.0 * t * t
        b_r = 0.17
        stretch = 1.35 + 0.3 * math.sin(min(1.0, t * 4) * math.pi) - 0.25 * min(1.0, t * 3)
    # The rim bead gives up honey to the drop, then refills.
    a_r = 0.19 - 0.025 * math.sin(math.pi * min(1.0, max(0.0, (f - 28) / 40)))
    # Viscous thread between rim bead and drop: thins as the drop sags, snaps just after release.
    if f <= release:
        neck_r = 0.11 - 0.06 * (f / release) ** 1.3
    elif f <= release + 3:
        neck_r = 0.05 * (1 - (f - release) / 3)
    else:
        neck_r = 0.0
    return b_z, b_r, stretch, a_r, neck_r


DRIP_SCALE = 3.0


def build_drip(anchor_world, honey_mat):
    mb = bpy.data.metaballs.new('Drip')
    mb.resolution = 0.05
    mb.render_resolution = 0.02
    mb.threshold = 0.6
    obj = bpy.data.objects.new('Drip', mb)
    obj.location = anchor_world
    obj.data.materials.append(honey_mat)
    rim = mb.elements.new(type='BALL')
    rim.co = (0, 0, 0)
    rim.stiffness = 2.0
    drop = mb.elements.new(type='ELLIPSOID')
    drop.stiffness = 2.0
    neck = mb.elements.new(type='ELLIPSOID')
    neck.stiffness = 2.0
    for frame in range(LOOP_FRAMES + 1):
        b_z, b_r, stretch, a_r, neck_r = drip_state(frame)
        # Neck spans rim to drop; before release it follows the drop, after release it stays at the rim.
        span = abs(b_z) if neck_r > 0 else 0.0
        neck_z = -span / 2 if frame % LOOP_FRAMES <= 46 else -0.27
        neck.co = (0, 0, neck_z * DRIP_SCALE)
        neck.radius = max(neck_r, 0.0001) * DRIP_SCALE
        neck.size_x = neck.size_y = 1.0
        neck.size_z = max(1.0, (span / 2) / max(neck_r, 0.02)) if neck_r > 0 else 1.0
        neck.keyframe_insert('co', frame=frame)
        neck.keyframe_insert('radius', frame=frame)
        neck.keyframe_insert('size_z', frame=frame)
        rim.radius = a_r * DRIP_SCALE
        drop.co = (0, 0, b_z * DRIP_SCALE)
        drop.radius = b_r * DRIP_SCALE
        drop.size_x = drop.size_y = 1.0
        drop.size_z = stretch
        for elem, props in ((rim, ('radius',)), (drop, ('co', 'radius', 'size_z'))):
            for prop in props:
                elem.keyframe_insert(prop, frame=frame)
    if mb.animation_data and mb.animation_data.action:
        for fcurve in getattr(mb.animation_data.action, 'fcurves', []):
            for key in fcurve.keyframe_points:
                key.interpolation = 'LINEAR'
    return obj


# ---------------------------------------------------------------- scene

def build_scene(seed=7):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    rng = random.Random(seed)

    wax = wax_material('Beeswax', '#E6CE95', 0.48, 0.5)
    cap = wax_material('WaxCap', '#DCC38C', 0.7, 0.3)
    honey = honey_material()
    setup_world('#F2EBDD')

    cells = comb_cells(rng)
    bottom = min(cells, key=lambda c: (round(c[1], 3), abs(c[0] + 0.3)))
    comb = build_comb(cells, wax)
    fills = build_fills(cells, rng, honey, cap, bottom)

    pivot = bpy.data.objects.new('CombPivot', None)
    scene.collection.objects.link(pivot)
    for obj in (comb, *fills):
        scene.collection.objects.link(obj)
        obj.parent = pivot
    # Openings face the camera (-Y), tilted back and turned slightly for depth.
    pivot.rotation_euler = (math.radians(58), math.radians(-8), math.radians(-18))
    pivot.location = (1.9, 0, 2.3)
    bpy.context.view_layer.update()

    # Drip anchor: front lip of the lowest cell's lower wall, in world space.
    bx, by = bottom
    anchor_local = Vector((bx, by - HEX_R * 0.92, -0.02))
    anchor_world = pivot.matrix_world @ anchor_local
    drip = build_drip(anchor_world, honey)
    scene.collection.objects.link(drip)

    # Camera
    cam_data = bpy.data.cameras.new('Camera')
    cam_data.lens = 85
    cam_data.sensor_fit = 'VERTICAL'
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 0.7
    cam = bpy.data.objects.new('Camera', cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.0, -27.0, 0.2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam_data.dof.focus_distance = (anchor_world - cam.location).length - 0.4
    scene.camera = cam

    def area_light(name, loc, target, size, energy, color):
        data = bpy.data.lights.new(name, 'AREA')
        data.size = size
        data.energy = energy
        data.color = color
        light = bpy.data.objects.new(name, data)
        light.location = loc
        direction = Vector(target) - Vector(loc)
        light.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(light)

    area_light('Key', (-9, -7, 10), (0, 0, 1.5), 9, 3600, (1.0, 0.93, 0.82))
    area_light('Rim', (3.5, 6, -1.5), (0, 0, 0.5), 5, 2200, (1.0, 0.78, 0.45))
    area_light('Fill', (7, -11, -4), (0, 0, 1), 12, 600, (1.0, 0.95, 0.88))

    scene.frame_start = 0
    scene.frame_end = LOOP_FRAMES - 1
    scene.render.fps = FPS
    return scene


def configure_render(scene, width, samples):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == 'METAL'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 12
    scene.cycles.transmission_bounces = 10
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.resolution_x = width
    scene.render.resolution_y = width * ASPECT[1] // ASPECT[0]
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'  # keeps the page colour exact
    scene.view_settings.look = 'None'
    image = scene.render.image_settings
    image.media_type = 'IMAGE'
    image.file_format = 'PNG'
    image.color_mode = 'RGB'
    image.color_depth = '8'
    image.compression = 15


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['preview', 'poster', 'frames'], required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--width', type=int)
    parser.add_argument('--samples', type=int)
    args = parser.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    scene = build_scene()
    if args.mode == 'preview':
        configure_render(scene, args.width or 480, args.samples or 24)
        for frame in (0, 40, 52, 60):
            scene.frame_set(frame)
            scene.render.filepath = os.path.join(args.out, f'preview_{frame:02d}.png')
            bpy.ops.render.render(write_still=True)
    elif args.mode == 'poster':
        configure_render(scene, args.width or 1200, args.samples or 256)
        scene.frame_set(0)
        scene.render.filepath = os.path.join(args.out, 'poster.png')
        bpy.ops.render.render(write_still=True)
    else:
        configure_render(scene, args.width or 960, args.samples or 96)
        scene.render.filepath = os.path.join(args.out, 'frame_')
        bpy.ops.render.render(animation=True)
    print('[hero] done:', args.mode, args.out)


main()
