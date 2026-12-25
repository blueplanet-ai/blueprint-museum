"""
Render the exhibit images with Cycles: one still per timeline phase. (The card and hero come from
the museum's shared golden-hour script: python -c "exec(open('tools/render-thumbnails.py').read())"
-- space-shuttle, run from the repository root, with the shots in thumbnails.json.)

    python scripts/render.py                      # everything, into renders/
    python scripts/render.py -- --phase 3         # one phase
    python scripts/render.py -- --only card,hero  # the old blue-sky card and hero, for comparison
    python scripts/render.py -- --scale 50 --samples 16 --out /tmp/preview

Phase cameras use the `view` of each phase in timeline.json (the web page's camera, in its
Y-up axes) with the same 42 degree field of view, so a render matches what the page shows.
The .blend file is never saved.
"""

import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.dirname(HERE)

# Card and hero cameras, in Blender axes: (position, target, frame)
SHOTS = {
    "card": ((32.5, -26.5, 8.0), (3.0, 0.0, 3.4), 720, 1200, 900),
    "hero": ((36.0, -30.0, 5.5), (-3.0, 0.0, 6.0), 720, 2000, 900),
}
SPACE_PHASES = {5, 6, 7}


def parse_args():
    p = argparse.ArgumentParser(prog="render.py")
    p.add_argument("--phase", type=int)
    p.add_argument("--only", default="")
    p.add_argument("--scale", type=int, default=100)
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--out", default=os.path.join(MODEL_DIR, "renders"))
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def three_to_blender(v):
    x, y, z = v
    return Vector((x, -z, y))


def setup_world(space):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Render_World")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    bg = nodes["Background"]
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", 'SUN'))
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), math.radians(-12), math.radians(-35))
    if space:
        bg.inputs["Color"].default_value = (0.004, 0.005, 0.009, 1)
        bg.inputs["Strength"].default_value = 1.0
        sun.data.energy = 5.5
        sun.data.angle = math.radians(0.5)
        fill = bpy.data.objects.new("Earthshine", bpy.data.lights.new("Earthshine", 'SUN'))
        scene.collection.objects.link(fill)
        fill.rotation_euler = (math.radians(180), 0, 0)
        fill.data.energy = 0.6
        fill.data.color = (0.6, 0.75, 1.0)
        # Hubble's solar blankets are so thin that sunlight glows through them from behind
        cells = bpy.data.materials["Hubble_Cells"].node_tree
        bsdf = next(n for n in cells.nodes if n.type == 'BSDF_PRINCIPLED')
        links = cells.links
        links.new(bsdf.inputs["Base Color"].links[0].from_socket, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.4
    else:
        sky = nodes.new("ShaderNodeTexSky")
        try:
            sky.sun_elevation = math.radians(28)
            sky.sun_rotation = math.radians(215)
        except AttributeError:
            pass
        links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.12
        sun.data.energy = 2.6
        sun.data.angle = math.radians(1.5)
        sun.data.color = (1.0, 0.95, 0.88)


def add_ground():
    """A plain ground to the horizon, for renders only (the web page has its own backdrop)."""
    if bpy.data.objects.get("Render_Ground"):
        return
    mesh = bpy.data.meshes.new("Render_Ground")
    s = 6000.0
    mesh.from_pydata([(-s, -s, -0.2), (s, -s, -0.2), (s, s, -0.2), (-s, s, -0.2)], [], [(0, 1, 2, 3)])
    mat = bpy.data.materials.new("Render_Ground")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = (0.16, 0.15, 0.11, 1)
    bsdf.inputs["Roughness"].default_value = 1.0
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("Render_Ground", mesh)
    bpy.context.scene.collection.objects.link(obj)


def setup_camera(position, target):
    scene = bpy.context.scene
    cam = bpy.data.objects.get("Render_Camera")
    if cam is None:
        cam = bpy.data.objects.new("Render_Camera", bpy.data.cameras.new("Render_Camera"))
        scene.collection.objects.link(cam)
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.angle_y = math.radians(42)
    cam.data.clip_start = 0.5
    cam.data.clip_end = 4000
    position, target = Vector(position), Vector(target)
    cam.location = position
    cam.rotation_euler = (target - position).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam


def render(path, frame, position, target, width, height, space, args):
    scene = bpy.context.scene
    scene.frame_set(frame)
    setup_world(space)
    ground = bpy.data.objects.get("Render_Ground")
    if not space and ground is None:
        add_ground()
    elif ground is not None:
        ground.hide_render = space
    setup_camera(position, target)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = args.scale
    scene.view_settings.view_transform = 'AgX'
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 88
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("Rendered", path)


def main():
    args = parse_args()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "space_shuttle.blend"))
    with open(os.path.join(MODEL_DIR, "timeline.json"), encoding="utf-8") as fh:
        timeline = json.load(fh)
    only = set(filter(None, args.only.split(",")))
    os.makedirs(args.out, exist_ok=True)
    for i, phase in enumerate(timeline["phases"], start=1):
        if (args.phase and args.phase != i) or (only and f"phase{i}" not in only):
            continue
        v = phase["view"]
        render(os.path.join(args.out, os.path.basename(phase["image"])), phase["still"],
               three_to_blender(v["position"]), three_to_blender(v["target"]), 1280, 720, i in SPACE_PHASES, args)
    if args.phase is None and only:  # card and hero only when asked for by name
        for name, (pos, tgt, frame, w, h) in SHOTS.items():
            if only and name not in only:
                continue
            # the card and hero show the orbiter as in Explore: no timeline props
            for o in bpy.data.objects:
                if o.name.startswith("Prop_"):
                    o.animation_data_clear()
                    o.hide_render = True
            render(os.path.join(args.out, f"{name}.jpg"), frame, pos, tgt, w, h, False, args)


if __name__ == "__main__":
    main()
