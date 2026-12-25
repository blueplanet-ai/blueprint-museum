"""Animates the flight of Apollo 11 in saturn_v.blend, and the parts visitors can move.

    python scripts/animate.py      (with the `bpy` module, after build_model.py)

The keys below are written for nine timeline phases of 80 frames each. remap() then stretches each phase to
its `frames` in timeline.json, as the site's timeline does. timeline.json also lists what shows when.
Frame 1 is the finished model: the rocket on its platform, and Eagle landed on the Moon.
After the last phase come the moving parts of Explore, from rest (REST) to moved (MOVED); the first stage's
engines swing from one side (REST) through straight (MIDDLE) to the other (MOVED). The site's exhibit.md
names those frames: main() prints them.
"""

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from rocket import height          # noqa: E402
from shapes import polar           # noqa: E402

BLEND = os.path.join(os.path.dirname(HERE), "saturn_v.blend")
PHASE = [1 + 80 * i for i in range(9)] + [721]
TILT = math.radians(62)                                       # how far the rocket leans over in flight
CENTER = Vector((0, 0, 60))                                   # where the action is in the flight phases


REST, MIDDLE, MOVED = 730, 745, 760                           # written as frames here; see remap()
PHASES = json.load(open(os.path.join(os.path.dirname(HERE), "timeline.json")))["phases"]
LAST = sum(p["frames"] for p in PHASES)


def remap(f):
    """From a frame as written here to the frame in the file."""
    if f > 720:
        return f - 720 + LAST
    begin = 1
    for i, p in enumerate(PHASES):
        end = PHASES[i + 1]["start"] if i + 1 < len(PHASES) else 721
        if f < end:
            return round(begin + (f - p["start"]) * p["frames"] / (end - p["start"]))
        begin += p["frames"]


def key(name, prop, *frames):
    """Keyframes as (frame, value) or (frame, value, 'CONSTANT')."""
    o = bpy.data.objects[name]
    frames = [(remap(f), *rest) for f, *rest in frames]
    for f, v, *how in frames:
        setattr(o, prop, v)
        o.keyframe_insert(prop, frame=f)
    act = o.animation_data.action
    hold = {f for f, _, *how in frames if how}
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    if fc.data_path != prop:
                        continue
                    for k in fc.keyframe_points:
                        k.interpolation = 'CONSTANT' if round(k.co[0]) in hold else 'BEZIER'
                        k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
                    fc.update()


def up(z, x=0.0, y=0.0):
    return Vector((x, y, z))


def offset(name, *frames):
    """Slide an object along the rocket's axis: (frame, meters) from where it was built."""
    home = bpy.data.objects[name].location.copy()
    key(name, "location", *[(f, home + (d if isinstance(d, Vector) else up(d)), *how) for f, d, *how in frames])


def pose(station):
    """Rocket location and rotation that put a station at the middle of the scene, leaning over."""
    r = Matrix.Rotation(TILT, 4, 'Y')
    return CENTER - r @ Vector((0, 0, height(station)))


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, remap(MOVED)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    H = 'CONSTANT'
    P = PHASE

    # The whole rocket: off the platform, then leaning over in flight
    climb = [(f, up(78 * ((f - 14) / 66) ** 2)) for f in range(14, 80, 11)] + [(80, up(78), H)]
    lean = Vector((0, TILT, 0))
    key("Rocket", "location", (1, up(0)), *climb, (P[1], pose(1600), H), (P[2], pose(2750), H), (P[3], pose(2700), H),
        (P[4], pose(2950), H), (P[5], pose(3700), H), (P[6], up(0), H), (REST, up(0)))
    key("Rocket", "rotation_euler", (1, Vector((0, 0, 0)), H), (P[1], lean, H), (P[6], Vector((0, 0, 0)), H))

    # Stages: dropped one by one in flight; lifted apart in Explore
    offset("Stack_First", (1, 0), (P[1] + 24, 0), (P[1] + 78, -62, H), (REST, 0), (MOVED, 14))
    offset("Stack_Ring", (1, 0), (P[2] + 8, 0), (P[2] + 44, -46, H), (REST, 0), (MOVED, 23))
    offset("Stack_Second", (1, 0), (P[3] + 22, 0), (P[3] + 78, -58, H), (REST, 0), (MOVED, 35))
    offset("Stack_Third", (1, 0, H), (REST, 0), (MOVED, 48))
    offset("Stack_Tower", (1, 0), (P[2] + 42, 0), (P[2] + 78, Vector((14, 0, 70)), H), (REST, 0), (MOVED, 76))
    offset("Stack_Columbia", (1, 0, H), (REST, 0), (MOVED, 67))
    offset("Stack_Eagle", (1, 0), (P[5] + 68, 0), (P[5] + 79, 10, H), (REST, 0), (MOVED, 57.5))

    # Turning around to fetch Eagle
    dock = (3646 - 3700) * 0.0254
    offset("Fly_Columbia", (1, 0), (P[5] + 4, 0), (P[5] + 24, 15), (P[5] + 46, 15), (P[5] + 64, dock), (P[5] + 68, dock), (P[5] + 79, dock + 10, H), (REST, 0, H))
    key("Fly_Columbia", "rotation_euler", (1, Vector((0, 0, 0))), (P[5] + 24, Vector((0, 0, 0))), (P[5] + 46, Vector((math.pi, 0, 0)), H), (REST, Vector((0, 0, 0)), H))
    for k in range(4):
        d = 45 + 90 * k
        n = f"Hinge_Adapter_{k + 1}"
        o = bpy.data.objects[n]
        o.rotation_mode = 'QUATERNION'
        ax = Vector(polar(d + 90, 1))
        turn = lambda deg: Quaternion(ax, math.radians(deg) * OUT)
        away = Vector(polar(d, 34)) + up(9)
        key(n, "rotation_quaternion", (1, turn(0)), (P[5] + 5, turn(0)), (P[5] + 16, turn(48)), (P[5] + 40, turn(100), H), (REST, turn(0)), (MOVED, turn(48)))
        offset(n, (1, 0), (P[5] + 12, 0), (P[5] + 44, away, H), (REST, 0, H))

    # First stage engines: the outer four swing to steer
    for k in range(4):
        key(f"Gimbal_F1_{k + 1}", "rotation_euler", (1, Vector((0, 0, 0)), H), (REST, Vector((0, math.radians(-5), 0))), (MIDDLE, Vector((0, 0, 0))), (MOVED, Vector((0, math.radians(5), 0))))

    # Eagle: landing, unloading, liftoff
    offset("Eagle", (1, 0, H), (P[6], Vector((-15, 6, 30))), (P[6] + 34, Vector((-3, 1.2, 9))), (P[6] + 62, 0), (REST, 0, H))
    key("Hinge_Hatch", "rotation_euler", (1, Vector((0, 0, 0)), H), (P[7] + 4, Vector((0, 0, 0))), (P[7] + 26, Vector((0, 0, math.radians(88))), H),
        (P[8], Vector((0, 0, 0)), H), (REST, Vector((0, 0, 0))), (MOVED, Vector((0, 0, math.radians(88)))))
    tray = bpy.data.objects["Hinge_Tray"]
    tray.rotation_mode = 'QUATERNION'
    fold = lambda deg: Quaternion(Vector(polar(45, 1)), math.radians(deg) * OUT)
    key("Hinge_Tray", "rotation_quaternion", (1, fold(0), H), (P[7] + 14, fold(0)), (P[7] + 40, fold(112), H), (REST, fold(0)), (MOVED, fold(112)))
    offset("Fly_Ascent", (1, 0), (P[8] + 12, 0), *[(P[8] + 12 + 11 * i, 44 * (i / 6) ** 2) for i in range(1, 6)], (P[8] + 78, 44, H), (REST, 0), (MOVED, 9))
    key("Env_Moon_Flag", "rotation_euler", (1, Vector((0, 0, 0))), (P[8] + 18, Vector((0, 0, 0))), (P[8] + 34, Vector((math.radians(86), 0, 0)), H), (REST, Vector((0, 0, 0)), H))
    key("Hinge_Radar", "rotation_euler", (1, Vector((0, 0, 0)), H), (REST, Vector((0, 0, 0))), (MOVED, Vector((math.radians(-75), 0, 0))))

    # Flames flicker
    burn = {"Prop_Flame_F1": (5, P[1] + 23), "Prop_Flame_J2": (P[1] + 34, P[3] + 22), "Prop_Flame_Third": (P[3] + 40, P[5]),
            "Prop_Flame_Tower": (P[2] + 42, P[2] + 79), "Prop_Flame_Eagle_L": (P[6], P[6] + 62), "Prop_Flame_Eagle_A": (P[8] + 10, P[8] + 80)}
    rng = np.random.default_rng(3)
    for o in bpy.data.objects:
        for start, (a, b) in burn.items():
            if o.name.startswith(start):
                w = rng.uniform(0.94, 1.05, 200)
                key(o.name, "scale", (1, Vector((1, 1, 1))), *[(f, Vector((w[i], w[i], w[-i - 1] ** 2))) for i, f in enumerate(range(a, b, 5))])
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print(len(bpy.data.actions), "animated objects; rest, middle and moved are frames", *map(remap, (REST, MIDDLE, MOVED)))


OUT = 1                                                       # sense of rotation that opens a panel outward
main()
