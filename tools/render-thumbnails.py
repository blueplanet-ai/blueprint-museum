"""
Render a model's home-page card and page hero in the museum's shared golden-hour look, so every
thumbnail matches: the same low warm sun, the same sky, the same Khronos PBR Neutral colours.

Run from the repository root with Blender's Python module (pip install bpy):

    python -c "exec(open('tools/render-thumbnails.py').read())" -- mclaren-mp4-4
    python -c "exec(open('tools/render-thumbnails.py').read())" -- space-shuttle --only card --samples 32 --out /tmp/t

Each model lists its shots in models/<slug>/thumbnails.json:

    {
      "blend": "mclaren_mp4_4.blend",
      "sun": [3.2, 252],            # elevation and azimuth in degrees (Blender sky: 0 = +Y)
      "scenery": "track",           # track (asphalt, kerbs, fence), field (grass only), sand (flats and dunes) or none
      "exposure": -0.3,             # optional: lower it for a pale subject on pale ground
      "hills": true,                # low distant hills on the horizon
      "ground": -42,                # optional: the height the scenery sits at, when the model doesn't stand on zero
      "fog": {"center": [-75, 0], "size": 330, "height": 9},  # optional low fog bank (Blender units)
      "hide": ["Marker_", "Prop_"], # object-name prefixes left out of the render
      "shots": {
        "card": {"camera": [5.4, 4.3, 0.75], "target": [0.1, 0, 0.5], "lens": 40, "size": [1200, 900], "frame": 1},
        # or "fov": 42 (vertical degrees) instead of "lens"; "shift": -0.2 slides the model right
        "hero": {...}
      }
    }

New models get a matching card by adding that file. The .blend file is never saved.
"""

import argparse
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

ROOT = os.getcwd()


def parse_args():
    p = argparse.ArgumentParser(prog="render-thumbnails.py")
    p.add_argument("slug")
    p.add_argument("--only", default="card,hero")
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--scale", type=int, default=100)
    p.add_argument("--out")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


# --- Small helpers -------------------------------------------------------------------------------

def mat(name, build):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    build(nt, nt.nodes["Principled BSDF"])
    return m


def flat(name, color, roughness=1.0, metallic=0.0):
    def build(nt, p):
        p.inputs["Base Color"].default_value = (*color, 1)
        p.inputs["Roughness"].default_value = roughness
        p.inputs["Metallic"].default_value = metallic
    return mat(name, build)


def plane(name, size, loc, material):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0], size[1], 1)
    o.data.materials.append(material)
    return o


def box(name, dims, loc, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = dims
    o.data.materials.append(material)
    return o


def world_position(nt):
    return nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]


# --- The shared golden-hour preset ---------------------------------------------------------------

def golden_hour(sun_elev, sun_azim):
    """Physical sky with a low sun, a matching warm sun lamp, and neutral colour management."""
    scene = bpy.context.scene
    for o in [o for o in bpy.data.objects if o.type in ('LIGHT', 'CAMERA')]:
        bpy.data.objects.remove(o)
    world = bpy.data.worlds.new("Render_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = math.radians(sun_elev)
    sky.sun_rotation = math.radians(sun_azim)
    sky.altitude = 200
    sky.air_density = 2.0
    sky.aerosol_density = 4.0
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.5
    # A sun lamp along the sky's sun, for crisp long shadows.
    d = bpy.data.lights.new("Sun", 'SUN')
    d.energy = 7.0
    d.angle = math.radians(0.8)
    d.color = (1.0, 0.66, 0.38)
    s = bpy.data.objects.new("Sun", d)
    scene.collection.objects.link(s)
    el, az = math.radians(sun_elev), math.radians(sun_azim)
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    s.rotation_euler = (-to_sun).to_track_quat('-Z', 'Y').to_euler()
    # Khronos PBR Neutral keeps saturated paint (the MP4/4's red) from washing out, unlike AgX.
    scene.view_settings.view_transform = 'Khronos PBR Neutral'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = -0.3


def add_grass():
    def grass(nt, p):
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 3
        nt.links.new(world_position(nt), n.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].color = (0.06, 0.09, 0.02, 1)
        r.color_ramp.elements[1].color = (0.17, 0.2, 0.05, 1)
        nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
        nt.links.new(r.outputs["Color"], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = 1.0
    plane("Render_Grass", (3000, 3000), (0, 0, -0.03), mat("Render_Grass", grass))


def add_track(road_y=-1.5, road_w=13.0):
    """Race track: asphalt, red and white kerbs, white lines, a pit wall and catch fence."""
    def asphalt(nt, p):
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 40
        n.inputs["Detail"].default_value = 8
        nt.links.new(world_position(nt), n.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].color = (0.10, 0.10, 0.105, 1)
        r.color_ramp.elements[1].color = (0.26, 0.26, 0.265, 1)
        nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
        nt.links.new(r.outputs["Color"], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = 0.6
        b = nt.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = 0.15
        nt.links.new(n.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    plane("Render_Road", (600, road_w), (0, road_y, 0.0), mat("Render_Asphalt", asphalt))

    def kerb(nt, p):
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(world_position(nt), sep.inputs["Vector"])
        m1 = nt.nodes.new("ShaderNodeMath")
        m1.operation = 'MULTIPLY'
        m1.inputs[1].default_value = 0.5
        nt.links.new(sep.outputs["X"], m1.inputs[0])
        f = nt.nodes.new("ShaderNodeMath")
        f.operation = 'FRACT'
        nt.links.new(m1.outputs[0], f.inputs[0])
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = 'GREATER_THAN'
        m.inputs[1].default_value = 0.5
        nt.links.new(f.outputs[0], m.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.inputs[6].default_value = (0.75, 0.74, 0.72, 1)
        mix.inputs[7].default_value = (0.55, 0.03, 0.02, 1)
        nt.links.new(m.outputs[0], mix.inputs[0])
        nt.links.new(mix.outputs[2], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = 0.55
    km = mat("Render_Kerb", kerb)
    line = flat("Render_Line", (0.7, 0.7, 0.68), 0.6)
    for side in (-1, 1):
        plane("Render_Kerb", (600, 1.2), (0, road_y + side * (road_w / 2 + 0.6), 0.004), km)
        plane("Render_Line", (600, 0.18), (0, road_y + side * (road_w / 2 - 0.4), 0.003), line)
    wy = road_y - (road_w / 2 + 14)
    box("Render_Wall", (600, 0.4, 1.1), (0, wy, 0.55), flat("Render_Wall", (0.33, 0.33, 0.32)))
    pm = flat("Render_Post", (0.3, 0.31, 0.33), 0.5, 0.8)
    for i in range(-60, 61):
        box("Render_Post", (0.08, 0.08, 3.2), (i * 4.0, wy, 2.65), pm)
    box("Render_Rail", (600, 0.05, 0.05), (0, wy, 4.2), pm)


def add_sand(level=-0.0915):
    """Wind-rippled sand flats to the horizon, with low dunes."""
    def sand(nt, p):
        pos = world_position(nt)
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 0.6
        n.inputs["Detail"].default_value = 9
        nt.links.new(pos, n.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.3, 0.7
        r.color_ramp.elements[0].color = (0.27, 0.21, 0.14, 1)
        r.color_ramp.elements[1].color = (0.40, 0.32, 0.22, 1)
        nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
        nt.links.new(r.outputs["Color"], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = 1.0
        w = nt.nodes.new("ShaderNodeTexWave")
        w.inputs["Scale"].default_value = 3.2
        w.inputs["Distortion"].default_value = 6
        w.inputs["Detail"].default_value = 3
        nt.links.new(pos, w.inputs["Vector"])
        b = nt.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = 0.35
        b.inputs["Distance"].default_value = 0.012
        nt.links.new(w.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    plane("Render_Sand", (3000, 3000), (0, 0, level), mat("Render_Sand", sand))


def add_hills(near=350, far=700, count=40, color=(0.05, 0.06, 0.03)):
    """Low dark hills on the horizon, so it isn't bare."""
    random.seed(7)
    hm = flat("Render_Hill", color)
    for _ in range(count):
        a = random.uniform(0, 2 * math.pi)
        r = random.uniform(near, far)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=(r * math.cos(a), r * math.sin(a), -2))
        h = bpy.context.active_object
        h.name = "Render_Hill"
        h.scale = (random.uniform(80, 200), random.uniform(80, 200), random.uniform(6, 14))
        h.data.materials.append(hm)
        bpy.ops.object.shade_smooth()


def add_fog(center, size, height):
    """A low bank of rolling fog, for tall subjects to rise out of. Only in the render."""
    m = bpy.data.materials.new("Render_Fog")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    volume = nt.nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (1.0, 0.97, 0.95, 1)
    volume.inputs["Anisotropy"].default_value = 0.3
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.4 / height
    noise.inputs["Detail"].default_value = 5
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    pos = world_position(nt)
    nt.links.new(pos, noise.inputs["Vector"])
    nt.links.new(pos, sep.inputs["Vector"])

    def calc(op, a, b):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for socket, value in zip(n.inputs, (a, b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                nt.links.new(value, socket)
        return n.outputs[0]

    # The noise sets how high the fog reaches at each spot; it thickens below that height.
    top = calc('ADD', calc('MULTIPLY', noise.outputs[0], height * 1.55), -height / 3)
    depth = calc('MAXIMUM', calc('SUBTRACT', top, sep.outputs["Z"]), 0)
    density = calc('MINIMUM', calc('MULTIPLY', depth, 1.1 / height), 3.0 / height)
    nt.links.new(density, volume.inputs["Density"])
    nt.links.new(volume.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    box("Render_Fog", (size, size, height), (center[0], center[1], height / 2 + 0.1), m)
    bpy.context.scene.cycles.volume_bounces = 3


# --- Shots ---------------------------------------------------------------------------------------

def shoot(name, shot, out, args):
    scene = bpy.context.scene
    scene.frame_set(shot.get("frame", 1))
    bpy.context.view_layer.update()
    cam_data = bpy.data.cameras.new(name)
    if "fov" in shot:  # vertical field of view in degrees, as the web viewer's camera
        cam_data.sensor_fit = 'VERTICAL'
        cam_data.angle_y = math.radians(shot["fov"])
    else:
        cam_data.lens = shot.get("lens", 40)
    cam_data.clip_end = 5000
    # Slide the frame sideways without turning the camera, e.g. to put the model right of the
    # hero's headline: -0.2 moves the model a fifth of the frame width to the right.
    cam_data.shift_x = shot.get("shift", 0.0)
    cam = bpy.data.objects.new("Render_Cam_" + name, cam_data)
    scene.collection.objects.link(cam)
    cam.location = shot["camera"]
    cam.rotation_euler = (Vector(shot["target"]) - Vector(shot["camera"])).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = shot.get("size", [1200, 900])
    scene.render.resolution_percentage = args.scale
    scene.render.filepath = os.path.join(out, name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("Rendered", scene.render.filepath)


def main():
    args = parse_args()
    model_dir = os.path.join(ROOT, "models", args.slug)
    with open(os.path.join(model_dir, "thumbnails.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(model_dir, cfg["blend"]))
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 90

    hide = tuple(cfg.get("hide", []))
    for o in bpy.data.objects:
        if hide and o.name.startswith(hide):
            o.animation_data_clear()  # so a keyed visibility can't bring it back
            o.hide_render = True

    golden_hour(*cfg.get("sun", [3.2, 252]))
    scene.view_settings.exposure = cfg.get("exposure", -0.3)
    scenery = cfg.get("scenery", "field")
    if scenery in ("track", "field"):
        add_grass()
    if scenery == "track":
        add_track()
    if scenery == "sand":
        add_sand()
    if cfg.get("hills", True):
        add_hills(color=(0.24, 0.19, 0.12) if scenery == "sand" else (0.05, 0.06, 0.03))
    for o in bpy.data.objects:  # the scenery is built around zero: take it to where the model stands
        if o.name.startswith("Render_"):
            o.location.z += cfg.get("ground", 0)
    if "fog" in cfg:
        add_fog(**cfg["fog"])

    out = args.out or os.path.join(model_dir, "renders")
    os.makedirs(out, exist_ok=True)
    only = set(filter(None, args.only.split(",")))
    for name, shot in cfg["shots"].items():
        if not only or name in only:
            shoot(name, shot, out, args)


main()
