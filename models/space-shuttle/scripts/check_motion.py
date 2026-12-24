"""
Check that the orbiter's moving parts clear everything around them, and that parts which belong inside
stay out of sight. Changes nothing; run it after build_model.py and animate.py:

    python scripts/check_motion.py      (with the `bpy` module)

1. Every state of the engines, body flap and rudder in Explore is tested against the body, tail and pods, and
   against every state of the other moving parts.
2. The orbiter is looked at from thousands of random directions with the gear down, the gear up and the
   controls swung; the robot arm, the payload bay, the tops of the wheel wells and stowed landing gear must not show.
"""
import itertools
import os
import random
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MODEL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATES = (730, 740, 750)  # the Explore states' frames: one way, rest, the other way
MOVING = {
    "center engine": ["SSME_1_Center"], "left engine": ["SSME_2_Left"], "right engine": ["SSME_3_Right"],
    "left OMS engine": ["OMS_Engine_Left"], "right OMS engine": ["OMS_Engine_Right"],
    "body flap": ["BodyFlap"], "rudder": ["Tail_Rudder_Left", "Tail_Rudder_Right"],
}
FIXED = ("Tail_Fin", "Fuselage_Aft", "Fuselage_Engine_Shield_", "OMS_Pod_", "OMS_Shield_", "RCS_Aft_", "Wing_Left", "Wing_Right")
# These meet out of sight: engines pass through the wall and pods behind their heat shields, and the
# rudder turns inside the fin's back edge.
MAY_MEET = {("engine", "Fuselage_Aft"), ("OMS engine", "OMS_Pod_"), ("rudder", "Tail_Fin")}
INSIDE = ("Arm_", "PayloadBay_", "Cabin_", "Power_")


def tree_of(names, root, dg):
    verts, faces = [], []
    for name in names:
        e = bpy.data.objects[name].evaluated_get(dg)
        mesh = e.to_mesh()
        m = root.matrix_world.inverted() @ e.matrix_world
        base = len(verts)
        verts += [m @ v.co for v in mesh.vertices]
        faces += [tuple(base + i for i in p.vertices) for p in mesh.polygons]
        e.to_mesh_clear()
    return BVHTree.FromPolygons(verts, faces)


def crossings(scene, root):
    found = []
    moving, fixed = {}, {}
    for frame in STATES:
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        for part, names in MOVING.items():
            moving[part, frame] = tree_of(names, root, dg)
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.name.startswith(FIXED):
            fixed[o.name] = tree_of([o.name], root, dg)
    for (part, frame), tree in moving.items():
        for name, other in fixed.items():
            if any(part.endswith(p) and name.startswith(n) for p, n in MAY_MEET):
                continue
            n = len(tree.overlap(other))
            if n:
                found.append(f"{part} at frame {frame} cuts {name} ({n} faces)")
    for (a, fa), (b, fb) in itertools.combinations(moving, 2):
        if a != b:
            n = len(moving[a, fa].overlap(moving[b, fb]))
            if n:
                found.append(f"{a} at frame {fa} cuts {b} at frame {fb} ({n} faces)")
    return found


def showing_through(scene, root, rays=60000):
    found = []
    outside = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(("Env_", "Prop_", "Tank_", "Booster_"))]
    for frame in (720, 668, 730, 750):
        scene.frame_set(frame)
        for o in outside:
            o.hide_viewport = True
        dg = bpy.context.evaluated_depsgraph_get()
        rnd = random.Random(1)
        seen = {}
        for _ in range(rays):
            target = Vector((rnd.uniform(-15, 18), rnd.uniform(-4.5, 4.5), rnd.uniform(2.5, 9.5)))
            way = Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized()
            m = root.matrix_world
            hit, _, _, _, o, _ = scene.ray_cast(dg, m @ (target + way * 60), (m.to_3x3() @ -way).normalized())
            if hit and (o.name.startswith(INSIDE) or ("Wheel_Well" in o.name and way.z > 0.3) or (frame == 668 and o.name.startswith("Gear_") and "Door" not in o.name)):
                seen[o.name] = seen.get(o.name, 0) + 1
        found += [f"{name} shows at frame {frame} ({n} of {rays} rays)" for name, n in seen.items()
                  if n > rays * 2e-5]  # one or two rays can slip between two doors
    return found


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "space_shuttle.blend"))
    scene, root = bpy.context.scene, bpy.data.objects["Orbiter"]
    problems = crossings(scene, root) + showing_through(scene, root)
    for p in problems:
        print("PROBLEM:", p)
    print(f"{len(problems)} problems" if problems else "All clear")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
