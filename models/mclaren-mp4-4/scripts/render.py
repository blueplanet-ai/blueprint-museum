"""
Render the MP4/4 from views matched to the reference photos, in the grey studio, for checking.

    python -c "exec(open('scripts/render.py').read())" -- --only compare --samples 32 --out /tmp/mp44

The card and hero come from the museum's shared golden-hour script, with this model's shots in
thumbnails.json (run from the repository root):

    python -c "exec(open('tools/render-thumbnails.py').read())" -- mclaren-mp4-4

The .blend file is never saved.
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "scripts")
MODEL_DIR = os.path.dirname(HERE)

# name: (camera position, target, focal length mm, width, height, frame)
SHOTS = {
    "card": ((5.4, 4.3, 0.75), (0.1, 0.0, 0.5), 40, 1200, 900, 1),
    "hero": ((6.4, 4.4, 1.25), (0.0, 0.0, 0.42), 50, 2000, 900, 1),
}
# Views that match reference photos (see the reference sheet's numbering)
COMPARE = {
    "01-front-straight": ((5.6, 0.0, 1.05), (0.1, 0.0, 0.38), 40, 800, 600, 1),
    "04-front-left-34": ((4.4, 3.2, 2.25), (0.35, 0.10, 0.20), 30, 800, 600, 1),
    "09-front-right-34": ((4.6, -3.9, 1.40), (0.10, 0.0, 0.30), 35, 800, 600, 1),
    "13-side-left": ((-0.1, 17.5, 0.9), (-0.1, 0.0, 0.45), 120, 800, 600, 1),
    "17-rear-right-34": ((-4.6, -2.6, 1.35), (-0.9, 0.0, 0.40), 32, 800, 600, 1),
    "20-rear-high": ((-5.0, 0.0, 2.25), (-0.6, 0.0, 0.40), 32, 800, 600, 1),
    "27-close-bare-chassis": ((-0.35, -1.75, 1.75), (-0.6, -0.15, 0.28), 22, 800, 600, 1),
    "sidepod-low": ((-0.55, -1.15, 0.30), (1.45, -0.55, 0.52), 26, 640, 800, 1),
    "sidepod-front-high": ((1.55, 1.05, 1.45), (0.35, 0.55, 0.40), 24, 800, 800, 1),
    "rear-straight": ((-6.2, 0.0, 0.75), (-1.2, 0.0, 0.42), 55, 800, 800, 1),
    "rear-right-low": ((-2.4, -1.45, 0.45), (-1.25, -0.35, 0.40), 26, 800, 800, 1),
    "rear-deck-high": ((-2.6, 0.0, 1.55), (-0.9, 0.0, 0.45), 30, 800, 800, 1),
    "08-front-left-high": ((4.1, 2.35, 1.95), (0.55, 0.05, 0.40), 30, 800, 600, 1),
    "22-cockpit-rear-left": ((-0.75, 1.15, 1.35), (0.75, 0.05, 0.45), 26, 800, 600, 1),
    "windscreen-front": ((3.4, 0.0, 1.05), (0.9, 0.0, 0.52), 24, 800, 600, 1),
    "cockpit-above": ((0.05, 0.75, 1.75), (0.42, 0.0, 0.35), 30, 800, 600, 1),
    "top": ((0.0, 0.0, 14.0), (0.0, 0.0, 0.0), 80, 800, 600, 1),
}


def parse_args():
    p = argparse.ArgumentParser(prog="render.py")
    p.add_argument("--only", default="compare")
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--scale", type=int, default=100)
    p.add_argument("--out", default=os.path.join(MODEL_DIR, "renders"))
    p.add_argument("--frame", type=int, default=0)
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def setup_studio():
    scene = bpy.context.scene
    for o in [o for o in bpy.data.objects if o.type in ('LIGHT', 'CAMERA')]:
        bpy.data.objects.remove(o)
    world = bpy.data.worlds.new("Render_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.62, 0.64, 0.68, 1)
    bg.inputs["Strength"].default_value = 0.55

    def light(name, kind, loc, rot, energy, size=1.0):
        d = bpy.data.lights.new(name, kind)
        d.energy = energy
        if kind == 'AREA':
            d.size = size
        o = bpy.data.objects.new(name, d)
        o.location = loc
        o.rotation_euler = rot
        scene.collection.objects.link(o)
    light("Key", 'AREA', (2.5, 3.0, 4.5), (math.radians(35), 0, math.radians(140)), 900, 4.0)
    light("Fill", 'AREA', (-3.0, -3.5, 3.5), (math.radians(45), 0, math.radians(-40)), 350, 5.0)
    light("Top", 'AREA', (0, 0, 6), (0, 0, 0), 500, 6.0)
    # Floor that catches shadows
    if "Render_Floor" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
        f = bpy.context.active_object
        f.name = "Render_Floor"
        m = bpy.data.materials.new("Render_Floor")
        m.use_nodes = True
        p = m.node_tree.nodes["Principled BSDF"]
        p.inputs["Base Color"].default_value = (0.32, 0.33, 0.35, 1)
        p.inputs["Roughness"].default_value = 0.45
        f.data.materials.append(m)


def mat(name, build):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; build(nt, nt.nodes["Principled BSDF"]); return m

def plane(name, size, loc, material, scale=(1,1,1)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.active_object; o.name = name; o.scale = (size[0], size[1], 1)
    o.data.materials.append(material); return o

def box(name, dims, loc, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object; o.name = name; o.scale = dims
    o.data.materials.append(material); return o

def setup_golden(sun_elev=6.0, sun_azim=200.0):
    """Track at golden hour: asphalt, red/white kerbs, grass, a pit wall and fence, low warm sun."""
    scene = bpy.context.scene
    for o in [o for o in bpy.data.objects if o.type in ('LIGHT', 'CAMERA')]:
        bpy.data.objects.remove(o)
    for o in [o for o in bpy.data.objects if o.name.startswith("Render_Floor")]:
        bpy.data.objects.remove(o)
    world = bpy.data.worlds.new("Render_World"); scene.world = world; world.use_nodes = True
    nt = world.node_tree; bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = math.radians(sun_elev); sky.sun_rotation = math.radians(sun_azim)
    sky.altitude = 200; sky.air_density = 2.0; sky.aerosol_density = 4.0
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.5
    # Sun light matching the sky's sun, for crisp long shadows
    d = bpy.data.lights.new("Sun", 'SUN'); d.energy = 7.0; d.angle = math.radians(0.8)
    d.color = (1.0, 0.66, 0.38)
    s = bpy.data.objects.new("Sun", d); scene.collection.objects.link(s)
    el, az = math.radians(sun_elev), math.radians(sun_azim)
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))  # Blender sky: rot 0 = +Y
    s.rotation_euler = (-to_sun).to_track_quat('-Z', 'Y').to_euler()
    # Asphalt
    def wpos(nt):
        g = nt.nodes.new("ShaderNodeNewGeometry"); return g.outputs["Position"]
    def asphalt(nt, p):
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 40; n.inputs["Detail"].default_value = 8
        nt.links.new(wpos(nt), n.inputs["Vector"])
        n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 0.6
        nt.links.new(wpos(nt), n2.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = (0.10, 0.10, 0.105, 1); r.color_ramp.elements[1].color = (0.26, 0.26, 0.265, 1)
        mx = nt.nodes.new("ShaderNodeMath"); mx.operation = 'MULTIPLY_ADD'
        nt.links.new(n.outputs["Fac"], mx.inputs[0]); mx.inputs[1].default_value = 0.7; nt.links.new(n2.outputs["Fac"], mx.inputs[2])
        nt.links.new(n.outputs["Fac"], r.inputs["Fac"]); nt.links.new(r.outputs["Color"], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = 0.6
        b = nt.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 0.15
        nt.links.new(n.outputs["Fac"], b.inputs["Height"]); nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    road_w = 13.0
    plane("Render_Road", (600, road_w), (0, -1.5, 0.0), mat("Render_Asphalt", asphalt))
    def kerb(nt, p):
        sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(wpos(nt), sep.inputs["Vector"])
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = 'MULTIPLY'; m1.inputs[1].default_value = 0.5
        nt.links.new(sep.outputs["X"], m1.inputs[0])
        f = nt.nodes.new("ShaderNodeMath"); f.operation = 'FRACT'; nt.links.new(m1.outputs[0], f.inputs[0])
        m = nt.nodes.new("ShaderNodeMath"); m.operation = 'GREATER_THAN'; m.inputs[1].default_value = 0.5
        nt.links.new(f.outputs[0], m.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs[6].default_value = (0.75, 0.74, 0.72, 1); mix.inputs[7].default_value = (0.55, 0.03, 0.02, 1)
        nt.links.new(m.outputs[0], mix.inputs[0]); nt.links.new(mix.outputs[2], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = 0.55
    km = mat("Render_Kerb", kerb)
    line = mat("Render_Line", lambda nt, p: (p.inputs["Base Color"].__setattr__("default_value", (0.7, 0.7, 0.68, 1)), p.inputs["Roughness"].__setattr__("default_value", 0.6)))
    for side in (-1, 1):
        y = -1.5 + side * (road_w / 2 + 0.6)
        k = plane("Render_Kerb", (600, 1.2), (0, y, 0.004), km)
        plane("Render_Line", (600, 0.18), (0, -1.5 + side * (road_w / 2 - 0.4), 0.003), line)
    # Grass
    def grass(nt, p):
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 3; nt.links.new(wpos(nt), n.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = (0.06, 0.09, 0.02, 1); r.color_ramp.elements[1].color = (0.17, 0.2, 0.05, 1)
        nt.links.new(n.outputs["Fac"], r.inputs["Fac"]); nt.links.new(r.outputs["Color"], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = 1.0
    plane("Render_Grass", (3000, 3000), (0, 0, -0.03), mat("Render_Grass", grass))
    # Pit wall and catch fence on the far side of the road
    wy = -1.5 - (road_w / 2 + 14)
    wm = mat("Render_Wall", lambda nt, p: p.inputs["Base Color"].__setattr__("default_value", (0.33, 0.33, 0.32, 1)))
    box("Render_Wall", (600, 0.4, 1.1), (0, wy, 0.55), wm)
    pm = mat("Render_Post", lambda nt, p: (p.inputs["Base Color"].__setattr__("default_value", (0.3, 0.31, 0.33, 1)), p.inputs["Metallic"].__setattr__("default_value", 0.8)))
    for i in range(-60, 61):
        box("Render_Post", (0.08, 0.08, 3.2), (i * 4.0, wy, 2.1 + 0.55), pm)
    box("Render_Rail", (600, 0.05, 0.05), (0, wy, 4.2), pm)
    # Distant low hills and a tree line, so the horizon isn't bare
    import random
    random.seed(7)
    hm = mat("Render_Hill", lambda nt, p: (p.inputs["Base Color"].__setattr__("default_value", (0.05, 0.06, 0.03, 1)), p.inputs["Roughness"].__setattr__("default_value", 1.0)))
    tm = mat("Render_Tree", lambda nt, p: (p.inputs["Base Color"].__setattr__("default_value", (0.025, 0.035, 0.012, 1)), p.inputs["Roughness"].__setattr__("default_value", 1.0)))
    for i in range(40):
        a = random.uniform(0, 2 * math.pi); r = random.uniform(350, 700)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=(r * math.cos(a), r * math.sin(a), -2))
        h = bpy.context.active_object; h.name = "Render_Hill"
        h.scale = (random.uniform(80, 200), random.uniform(80, 200), random.uniform(6, 14)); h.data.materials.append(hm)
        bpy.ops.object.shade_smooth()
    scene.view_settings.view_transform = 'Khronos PBR Neutral'
    try:
        scene.view_settings.look = 'None'
    except Exception as e:
        print('LOOK', e, scene.view_settings.bl_rna.properties['look'].enum_items.keys())
    scene.view_settings.exposure = -0.3


# Sun for the golden-hour card: (elevation, azimuth) in degrees
CARD_SUN = (3.2, 252.0)


def shoot(name, shot, args):
    scene = bpy.context.scene
    pos, target, lens, w, h, frame = shot
    scene.frame_set(args.frame or frame)
    for o in bpy.data.objects:
        if o.name.startswith("Body_Cover_"):
            o.hide_render = "bare" in name
    bpy.context.view_layer.update()
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam = bpy.data.objects.new("Render_Cam_" + name, cam_data)
    scene.collection.objects.link(cam)
    cam.location = pos
    d = Vector(target) - Vector(pos)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.resolution_percentage = args.scale
    scene.render.filepath = os.path.join(args.out, name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)


def main():
    args = parse_args()
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "mclaren_mp4_4.blend"))
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = 'AgX'
    for o in bpy.data.objects:
        if o.name.startswith(("Marker_", "Hinge_")):
            o.hide_render = True
    os.makedirs(args.out, exist_ok=True)
    only = set(args.only.split(","))
    if "card" in only:
        setup_golden(*CARD_SUN)
        shoot("card", SHOTS["card"], args)
        only.discard("card")
        bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)  # back to a clean scene for the studio shots
        main_studio(args, only)
        return
    main_studio(args, only)


def main_studio(args, only):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0
    for o in bpy.data.objects:
        if o.name.startswith(("Marker_", "Hinge_")):
            o.hide_render = True
    setup_studio()
    shots = dict(SHOTS)
    if "compare" in only:
        only |= set(COMPARE)
    shots.update(COMPARE)
    for name, shot in shots.items():
        if name in only:
            shoot(name, shot, args)


main()
