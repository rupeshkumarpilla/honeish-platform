"""Website turntables for the labelled packaging (jar, stick tube, portion box) using the blender-agent-skills plugin (lighting-lookdev turntable.py studio rig,
rendering render_batch.py presets, Khronos PBR Neutral view). Input: a .blend with one root empty per flavour, "<prefix><flavour>" (jar_label.py --job build: Jar_,
formats_label.py: Tube_ / Box_). Output: <out>/<name>-<flavour>-####.png
blender -b x.blend -P skill_turntables.py -- --skills <plugin skills dir> --out <dir> [--prefix Jar_ --name jar] [--flavours original]
        [--frames 1-16] [--samples 160] [--elevation 12]
"""
import argparse, sys
import bpy
a = argparse.ArgumentParser()
a.add_argument("--skills"); a.add_argument("--out"); a.add_argument("--flavours", default="original,ginger,lemon,cinnamon,cardamom")
a.add_argument("--frames", default="1-16"); a.add_argument("--samples", type=int, default=160); a.add_argument("--res", type=int, default=720)
a.add_argument("--world", type=float, default=1.2); a.add_argument("--exposure", type=float, default=0.8)
a.add_argument("--prefix", default="Jar_"); a.add_argument("--name", default="jar"); a.add_argument("--elevation", type=float, default=12)
A = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
sys.path[:0] = [f"{A.skills}/blender-lighting-lookdev/scripts", f"{A.skills}/blender-rendering/scripts"]
import turntable, render_batch

for key in A.flavours.split(","):
    root = bpy.data.objects[f"{A.prefix}{key}"]
    mine = {root, *root.children_recursive}
    for r in [o for o in bpy.data.objects if o.parent is None and o.name.startswith(A.prefix)]:
        for ob in (r, *r.children_recursive):  # show only this flavour (camera/lights are rebuilt by turntable.run)
            ob.hide_render = ob not in mine
    sc = bpy.context.scene; sc.render.resolution_x = sc.render.resolution_y = A.res  # set before framing (skill rule)
    meshes = [o.name for o in root.children_recursive if o.type == "MESH"]
    print("TT", turntable.run(objects=meshes, rig="studio", frames=16, lens=85, elevation=A.elevation))
    # glass, honey and gold foil only read well with something bright to reflect and light behind the honey
    # (lighting-lookdev: "reflective product: shape the reflections"): warm ivory environment + global exposure.
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (1.0, 0.94, 0.84, 1); bg.inputs["Strength"].default_value = A.world
    sc.view_settings.exposure = A.exposure
    cy = sc.cycles  # blender-rendering: product/glass light paths (total 12+, transmission 8-12, glossy 4+)
    cy.max_bounces, cy.transmission_bounces, cy.glossy_bounces, cy.transparent_max_bounces = 16, 12, 6, 16
    for ob in bpy.data.objects:  # the rig's softboxes showed up through the curved honey as an orange patch at the jar edge
        if ob.type == "LIGHT" and ob.name.startswith("LD_"):
            ob.visible_transmission = False
    print("RB", render_batch.run(engine="CYCLES", preset="product", samples=A.samples, res=[A.res, A.res], frames=A.frames,
                                 out=f"{A.out}/{A.name}-{key}-####", view="Khronos PBR Neutral", transparent=True, device="GPU"))
