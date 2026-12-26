"""Builds the Apollo 11 Saturn V, the lunar module Eagle and Tranquility Base, and saves saturn_v.blend.

    python scripts/build_model.py      (with the `bpy` module, or `blender --background --python`)

The rocket stands on its launch platform at the origin. Eagle stands on the Moon at the same place: the
site shows one or the other. A second, folded copy of Eagle rides inside the rocket and shares its meshes.
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import eagle          # noqa: E402
import materials      # noqa: E402
import moon           # noqa: E402
import pad            # noqa: E402
import rocket         # noqa: E402
import space          # noqa: E402
from shapes import empty, make, world      # noqa: E402

IN = 0.0254
MODEL_DIR = os.path.dirname(HERE)
CABIN = os.path.join(MODEL_DIR, "scan", "columbia_cabin.glb")
SCORCHED = os.path.join(MODEL_DIR, "scan", "columbia_scorched.glb")
EAGLE_STATION = 3228.0                                        # rocket station level with Eagle's footpads (legs out)


def cabin(parent):
    """Columbia's cabin, from the Smithsonian's CC0 scan of the real one. Its zero is the heat shield."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=CABIN)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    o = next(x for x in new if x.type == 'MESH')
    o.data.transform(Matrix.Translation((0, 0, -0.44)) @ Matrix.Scale(0.965, 4) @ o.matrix_world)      # snug inside our hull
    o.parent = None
    o.matrix_world.identity()
    for x in new:
        if x != o:
            bpy.data.objects.remove(x)
    for i, m in enumerate(o.data.materials):
        m.name = f"Cabin_Scan_{i + 1}"
    for p in o.data.polygons:
        p.use_smooth = True
    o.name = o.data.name = "CM_Cabin"
    o.parent = parent
    o.location = np.array(rocket.at(3751)) - world(parent)


def scorched(parent):
    """Columbia after the heat of reentry: the real one, from the Smithsonian's CC0 scan (see scorched.py)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=SCORCHED)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    o = next(x for x in new if x.type == 'MESH')
    o.data.transform(o.matrix_world)
    o.parent = None
    o.matrix_world.identity()
    for x in new:
        if x != o:
            bpy.data.objects.remove(x)
    o.name = o.data.name = "Prop_Columbia_Scorched"
    o.parent = parent


BLAZE = ((1.0, 1.0), (0.88, 0.93), (0.74, 0.84))           # shells of the first stage's fire


def flames(mats):
    def put(mesh, name, parent, at=(0, 0, 0), like=None):
        o = like.copy() if like else make(mesh, name, mats, None, IN)
        o.name = name
        if like:
            bpy.context.scene.collection.objects.link(o)
        o.parent = parent
        o.location = np.asarray(at, float) * IN
        return o
    get = bpy.data.objects.get
    f1 = put(rocket.flame(1500, 66, 100, "Blaze", BLAZE), "Prop_Flame_F1_1", get("Gimbal_F1_1"), (0, 0, -200))
    for i in range(1, 5):
        put(None, f"Prop_Flame_F1_{i + 1}", get(f"Gimbal_F1_{i + 1}"), (0, 0, -200), f1)
    j2 = put(rocket.flame(520, 36, 110, "Haze"), "Prop_Flame_J2_1", get("Gimbal_J2_1"), (0, 0, -126))
    for i in range(1, 5):
        put(None, f"Prop_Flame_J2_{i + 1}", get(f"Gimbal_J2_{i + 1}"), (0, 0, -126), j2)
    put(None, "Prop_Flame_Third", get("Gimbal_J2_Third"), (0, 0, -126), j2)
    t = None
    root = get("Stack_Tower")
    for i in range(4):
        a = math.radians(90 * i)
        d = np.array([math.sin(a), -math.cos(a), 0])
        o = put(rocket.flame(260, 6, 16) if t is None else None, f"Prop_Flame_Tower_{i + 1}", root, (0, 0, 0), t)
        t = t or o
        o.location = np.array(rocket.at(3978)) + d * 24 * IN - world(root)
        o.rotation_euler = (math.radians(29) * -d[1] * -1, math.radians(29) * -d[0], 0)
    put(rocket.flame(190, 26, 62, "Haze"), "Prop_Flame_Eagle_Landing", get("Gimbal_Eagle"), (0, 0, -46))
    o = put(rocket.flame(150, 14, 40, "Haze"), "Prop_Flame_Eagle_Ascent", get("Fly_Ascent"))
    o.location = (0, 0, (121 - eagle.DECK_TOP) * IN)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    mats = materials.build({**eagle.COLORS, **moon.COLORS})
    top = empty("Rocket", (0, 0, 0), None, 5)
    s = {n: empty(f"Stack_{n}", (0, 0, 0), top, 2) for n in ("First", "Ring", "Second", "Third", "Columbia", "Tower", "Eagle")}
    rocket.first_stage(mats, s["First"])
    rocket.interstage(mats, s["Ring"])
    j2 = rocket.second_stage(mats, s["Second"])
    rocket.third_stage(mats, s["Third"], j2)
    rocket.spacecraft(mats, s["Columbia"], s["Tower"])
    rocket.platform(mats)
    cabin(bpy.data.objects["Fly_Cabin"])
    scorched(bpy.data.objects["Fly_Cabin"])
    e = eagle.build(mats)
    eagle.twin(e, mats, "In_", s["Eagle"], (0, 0, rocket.height(EAGLE_STATION)))
    flames(mats)
    moon.build(mats)
    space.build(mats, rocket.flame(420, 40, 120, "Haze"))
    pad.build(mats, rocket.flame(4100, 200, 250, "Blaze", BLAZE))
    for i, m in list(mats.items()):                           # drop what nothing uses
        if m.users == 0:
            bpy.data.materials.remove(m)
    unique = {o.data.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'}
    drawn = sum(unique[o.data.name] for o in bpy.data.objects if o.type == 'MESH')
    print(f"{len(bpy.data.objects)} objects, {sum(unique.values())} unique triangles, {drawn} drawn")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODEL_DIR, "saturn_v.blend"), compress=True)


main()
