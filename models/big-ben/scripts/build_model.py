"""Builds the Elizabeth Tower with its clock, its bells and the street corner below, and saves big_ben.blend and clockwork.json.

    python scripts/build_model.py      (with the `bpy` module, or `blender --background --python`)

Everything stands in its real place, in meters, with zero 42 m above the ground. The clock is not animated in
Blender: clockwork.json tells the site how each part moves with the time of day, from the real tooth counts.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bells          # noqa: E402
import materials      # noqa: E402
import movement       # noqa: E402
import street         # noqa: E402
import tower          # noqa: E402
from shapes import empty      # noqa: E402

IN = 0.0254
MODEL_DIR = os.path.dirname(HERE)
CLOCK = (0.0, -0.45, 11.17)                                    # the front of the clock's bed: 172 ft up


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = materials.build()
    shaft = ((movement.P(366, 0)[0]) * IN, (movement.P(1690, 0)[0]) * IN, CLOCK[1] - 0.1, CLOCK[1] + 1.7)
    spin = tower.build(mats, shaft)
    clock = empty("Clock", CLOCK, None, 0.5)
    up = (tower.DIAL - CLOCK[2]) / IN
    at = lambda x, y: (x / IN, (y - CLOCK[1]) / IN)
    movement.build(clock, mats, up, [("East", *at(0, -6.35), 0), ("West", *at(0, 6.35), 0), ("North", *at(6.35, 0), 0), ("South", *at(-6.35, 0), 0)])
    inch = lambda px, y: (movement.P(px, 0)[0] * IN, CLOCK[1] + y * IN)
    rods = [inch(1728, 37.2 + (2 * b + 0.5) * 1.85) for b in range(4)]
    bells.build(mats, tower.BELFRY, (inch(420, 52.4), rods, CLOCK[2] + 21 * IN))
    street.build(mats)
    for m in list(mats.values()):
        if m.users == 0:
            bpy.data.materials.remove(m)

    # How far the levers and hammers move, in degrees. Positive is counter-clockwise seen from the front.
    works = {
        "beat": 2,
        "spin": [{"node": n, "by": by, "turns": round(t, 9), "axis": ax} for n, by, t, ax in spin + movement.SPIN],
        "pendulum": {"node": "Swing_Pendulum", "swing": 2.75, "arms": ["Swing_Arm_Right", "Swing_Arm_Left"]},
        "hour": {"every": 4.5, "lever": ["Lift_Strike_Lever", -5.5], "hammer": ["Lift_Hammer_Hour", 9.5]},
        "quarters": {
            "step": 1.1, "lead": 24, "changes": list(movement.CHANGES),
            "bells": [{"levers": [f"Lift_Quarter_Lever_{b + 1}{k}" for k in "AB"], "hammers": [f"Lift_Hammer_{b + 1}{k}" for k in "AB"]} for b in range(4)],
            "lever": 4.0, "hammer": 14.0,
        },
    }
    with open(os.path.join(MODEL_DIR, "clockwork.json"), "w") as f:
        json.dump(works, f, indent=1)
    # Frame 1 shows noon, where the site's clock counts from. Frame 2 is for pictures: nine minutes past ten.
    for o in list(bpy.data.objects):
        if "_Hand_" in o.name and o.name.startswith("Turn_"):
            turns = 9 / 60 if "Minute" in o.name else (10 + 9 / 60) / 12
            o.rotation_mode = 'QUATERNION'
            noon = o.rotation_euler.to_quaternion()
            for frame, angle in ((1, 0.0), (2, turns * 2 * math.pi)):
                o.rotation_quaternion = noon @ Quaternion((0, 1, 0), angle)
                o.keyframe_insert("rotation_quaternion", frame=frame)
    bpy.context.scene.frame_set(1)

    unique = {o.data.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'}
    drawn = {}
    for o in bpy.data.objects:
        if o.type == 'MESH':
            k = o.name.split("_")[0]
            drawn[k] = drawn.get(k, 0) + unique[o.data.name]
    print(len(bpy.data.objects), "objects,", sum(unique.values()), "unique triangles,", sum(drawn.values()), "drawn", drawn)
    for name, n in sorted(unique.items(), key=lambda k: -k[1])[:14]:
        print("  ", name, n)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODEL_DIR, "big_ben.blend"), compress=True)
    assert math.isclose(tower.DIAL, 13.0)


main()
