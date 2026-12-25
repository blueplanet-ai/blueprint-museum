"""
Check that the orbiter's moving parts clear everything around them, and that parts which belong inside
stay out of sight. Changes nothing; run it after build_model.py and animate.py:

    python scripts/check_motion.py      (with the `bpy` module)

1. Every state of the engines, body flap and rudder in Explore is tested against the body, tail and pods, and
   against every state of the other moving parts.
2. The landing gear is followed frame by frame as it folds, in the Timeline and in Explore: no leg, brace or wheel
   may cut the wing, the body, a well or a door.
3. Hubble is followed frame by frame as it rides in the bay, is lifted out, opens its wings and is let go: it may
   touch nothing but the arm's end effector, and its wings and antennas may not cut its body, the arm or each other.
4. The orbiter is looked at from thousands of random directions with the gear down, the gear up and the
   controls swung; the robot arm, the payload bay, the tops of the wheel wells and stowed landing gear must not show.
"""
import itertools
import os
import random
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes as S  # noqa: E402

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


def tree_away_from(names, root, dg, pins):
    """Like tree_of, without the faces that turn in a bracket: those close to one of `pins`."""
    verts, faces = [], []
    for name in names:
        e = bpy.data.objects[name].evaluated_get(dg)
        mesh = e.to_mesh()
        m = root.matrix_world.inverted() @ e.matrix_world
        base = len(verts)
        verts += [m @ v.co for v in mesh.vertices]
        for p in mesh.polygons:
            c = m @ p.center
            if all((c - q).length > 0.24 for q in pins):
                faces.append(tuple(base + i for i in p.vertices))
        e.to_mesh_clear()
    return BVHTree.FromPolygons(verts, faces)


def gear_crossings(scene, root):
    found = {}
    legs = [("Gear_Main_Left", S.MAIN_GEAR, 1), ("Gear_Main_Right", S.MAIN_GEAR, -1), ("Gear_Nose", S.NOSE_GEAR, 1)]
    meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    dg = bpy.context.evaluated_depsgraph_get()
    around = {n: tree_of([n], root, dg) for n in meshes if n.startswith(("Wing_Left", "Wing_Right", "Fuselage_")) and "Elevon" not in n
              and "Shield" not in n}
    for frame in (*range(670, 690), *range(760, 791, 2)):
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        doors = {n: tree_of([n], root, dg) for n in meshes if n.startswith("Gear_Door_")}
        for name, gear, side in legs:
            pins = [Vector((18.52 - x, side * gear["y"] + s * (gear["half_width"] + 0.05), z))
                    for x, z in (gear["pivot"], gear["brace"][0]) for s in (-1, 1)]
            tree = tree_away_from([n for n in meshes if n.startswith(name)], root, dg, pins)
            for other, t in [*around.items(), *doors.items()]:
                n = len(tree.overlap(t))
                if n:
                    found.setdefault((name, other), []).append((frame, n))
    return [f"{a} cuts {b} at frames {hits[0][0]} to {hits[-1][0]} (up to {max(n for _, n in hits)} faces)" for (a, b), hits in found.items()]


def hubble_crossings(scene, root, frames=range(361, 541)):
    found, places, trees, seen = {}, {}, {}, {}
    meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    scope = [n for n in meshes if n.startswith("Prop_Hubble")]
    near = [n for n in meshes if n.startswith(("Arm_", "PayloadBay_", "Doors_", "Fuselage_", "Tail_", "OMS_Pod_", "Cabin_", "Wing_"))
            and n != "PayloadBay_Docking_System"]  # not aboard in 1990
    # A mast turns in its mount, a blanket hangs on its drum, and the end effector holds the fixture
    joined = {frozenset(p) for p in [("Prop_Hubble", n) for n in scope if "Blanket" not in n] +
              [(f"Prop_Hubble_Wing_{s}", f"Prop_Hubble_Blanket_{s}") for s in ("Left", "Right")] + [("Prop_Hubble", "Arm_End_Effector")]}
    for frame in frames:
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        for n in scope + near:  # only what moved since the last frame is measured again
            at = root.matrix_world.inverted() @ bpy.data.objects[n].evaluated_get(dg).matrix_world
            place = tuple(round(v, 6) for row in at for v in row)
            if places.get(n) != place:
                places[n], trees[n] = place, tree_of([n], root, dg)
        pairs = [*itertools.product(scope, near), *itertools.combinations(scope, 2)]
        if frame > 450:
            pairs += itertools.product([n for n in near if n.startswith("Arm_") and n != "Arm_Base"], [n for n in near if not n.startswith("Arm_")])
        for a, b in pairs:
            if frozenset((a, b)) in joined:
                continue
            now = (places[a], places[b])
            if seen.get((a, b), (None,))[0] != now:
                seen[a, b] = now, len(trees[a].overlap(trees[b]))
            n = seen[a, b][1]
            if n:
                found.setdefault((a, b), []).append((frame, n))
    return [f"{a} cuts {b} at frames {hits[0][0]} to {hits[-1][0]} (up to {max(n for _, n in hits)} faces)" for (a, b), hits in found.items()]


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
    problems = crossings(scene, root) + gear_crossings(scene, root) + hubble_crossings(scene, root) + showing_through(scene, root)
    for p in problems:
        print("PROBLEM:", p)
    print(f"{len(problems)} problems" if problems else "All clear")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
