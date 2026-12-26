"""
Render one still per timeline phase with Cycles, from the web page's own camera for that phase.
(The card and hero come from the museum's shared golden-hour script, tools/render-thumbnails.py.)

    python scripts/render.py                 # all of them, into renders/
    python scripts/render.py -- --phase 3    # one phase
    python scripts/render.py -- --scale 40 --samples 12 --out /tmp/preview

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


def parse_args():
    p = argparse.ArgumentParser(prog="render.py")
    p.add_argument("--phase", type=int)
    p.add_argument("--scale", type=int, default=100)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--out", default=os.path.join(MODEL_DIR, "renders"))
    p.add_argument("--frame", type=int, help="another frame than the phase's still")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def three_to_blender(v):
    x, y, z = v
    return Vector((x, -z, y))


def light(space, grass=True):
    scene = bpy.context.scene
    scene.world = world = bpy.data.worlds.new("Render_World")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", 'SUN'))
    scene.collection.objects.link(sun)
    if not space:
        sun.rotation_euler = (math.radians(58), 0, math.radians(38))
        sky = nodes.new("ShaderNodeTexSky")
        sky.sky_type = 'MULTIPLE_SCATTERING'
        sky.sun_disc = False
        sky.sun_elevation = math.radians(32)
        sky.sun_rotation = math.radians(142)
        links.new(sky.outputs["Color"], nodes["Background"].inputs["Color"])
        nodes["Background"].inputs["Strength"].default_value = 0.1
        sun.data.energy, sun.data.angle = 3.2, math.radians(0.6)
        if not grass:                                         # over the sea
            return
        bpy.ops.mesh.primitive_plane_add(size=6000)
        grass = bpy.data.materials.new("Render_Ground")
        grass.use_nodes = True
        grass.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.17, 0.09, 1)
        grass.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
        grass.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
        bpy.context.object.data.materials.append(grass)
        return
    # In space: a hard white sun, a black sky to look at, and a soft gray one for the metal to reflect
    sun.rotation_euler = (math.radians(62), 0, math.radians(52))
    sun.data.energy, sun.data.angle = 5.0, math.radians(0.5)
    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    black = nodes.new("ShaderNodeBackground")
    black.inputs["Color"].default_value = (0.0012, 0.0014, 0.002, 1)
    grad = nodes.new("ShaderNodeTexGradient")
    coord = nodes.new("ShaderNodeTexCoord")
    turn = nodes.new("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value = (0, math.radians(90), 0)
    links.new(coord.outputs["Generated"], turn.inputs["Vector"])
    links.new(turn.outputs["Vector"], grad.inputs["Vector"])
    links.new(grad.outputs["Color"], nodes["Background"].inputs["Color"])
    nodes["Background"].inputs["Strength"].default_value = 0.35
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(nodes["Background"].outputs[0], mix.inputs[1])
    links.new(black.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["World Output"].inputs["Surface"])


def main():
    args = parse_args()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "saturn_v.blend"))
    scene = bpy.context.scene
    data = json.load(open(os.path.join(MODEL_DIR, "timeline.json")))
    when = {n: [(a, b or 10 ** 6) for a, b in zip(t[::2], t[1::2])] for n, *t in data["visibility"]}
    cam = bpy.data.objects.new("Render_Camera", bpy.data.cameras.new("Render_Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.clip_end = 4500
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.angle = math.radians(42)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.resolution_x, scene.render.resolution_y = 1280, 800
    scene.render.resolution_percentage = args.scale
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 88
    begin = 1
    for i, p in enumerate(data["phases"], 1):
        end = data["phases"][i]["start"] if i < len(data["phases"]) else data["end"]
        first, begin = begin, begin + p["frames"]
        if args.phase and i != args.phase:
            continue
        light(p.get("backdrop") == "space", p.get("backdrop") != "sky")
        f = args.frame or p["still"]
        scene.frame_set(round(first + (f - p["start"]) * p["frames"] / (end - p["start"])))      # as remap() in animate.py

        def visible(o):
            while o is not None:
                spans = when.get(o.name, [(0, 10 ** 6)])
                if not any(a <= f < b for a, b in spans):
                    return False
                o = o.parent
            return True
        for o in bpy.data.objects:
            if o.type == 'MESH':
                o.hide_render = not visible(o)
        cam.location = three_to_blender(p["view"]["position"])
        cam.rotation_euler = (three_to_blender(p["view"]["target"]) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(args.out, os.path.basename(p["image"]))
        bpy.ops.render.render(write_still=True)


main()
