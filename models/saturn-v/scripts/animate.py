"""Animates the flight of Apollo 11 in saturn_v.blend, and the parts visitors can move.

    python scripts/animate.py      (with the `bpy` module, after build_model.py)

The keys below are written for the timeline's phases as if each had 80 frames. remap() then stretches each phase to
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
from eagle import FOLD             # noqa: E402
from pad import plan as smoke      # noqa: E402
from shapes import polar           # noqa: E402

BLEND = os.path.join(os.path.dirname(HERE), "saturn_v.blend")
TILT = math.radians(62)                                       # how far the rocket leans over in flight
CENTER = Vector((0, 0, 60))                                   # where the action is in the flight phases


PHASES = json.load(open(os.path.join(os.path.dirname(HERE), "timeline.json")))["phases"]
PHASE = [p["start"] for p in PHASES] + [1 + 80 * len(PHASES)]
END = PHASE[-1]
REST, MIDDLE, MOVED = END + 9, END + 24, END + 39             # written as frames here; see remap()
# The phases by name
(LIFTOFF, FIRST, RING, SECOND, ORBIT, TO_MOON, DOCK, AT_MOON, UNDOCK, DESCENT, LAND, WALK, LEAVE, REJOIN, GOODBYE, HOME,
 REENTRY, CHUTES, SPLASH) = PHASE[:-1]
LAST = sum(p["frames"] for p in PHASES)


def remap(f):
    """From a frame as written here to the frame in the file."""
    if f >= END:
        return f - END + 1 + LAST
    begin = 1
    for i, p in enumerate(PHASES):
        end = PHASES[i + 1]["start"] if i + 1 < len(PHASES) else END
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


def pose(station, tilt=TILT, at=CENTER):
    """Rocket location that puts a station at a point of the scene, leaning over toward +X."""
    return at - Matrix.Rotation(tilt, 4, 'Y') @ Vector((0, 0, height(station)))


def globe(name, *frames):
    """The Earth or the Moon: (frame, size, height above its ground, turn in degrees[, the way to it]). A craft in orbit
    hangs at CENTER; turning the globe carries the ground back under it."""
    out = []
    for f, size, above, turn, *way in frames:
        c = CENTER + (way[0] if way else up(-1)) * (1000 * size + above)
        out.append((f, c, size, turn))
    ends = {p - 1 for p in PHASE}
    hold = lambda f: ('CONSTANT',) if f in ends else ()
    key(name, "location", *[(f, c, *hold(f)) for f, c, _, _ in out])
    key(name, "scale", *[(f, Vector((q, q, q)), *hold(f)) for f, _, q, _ in out])
    # Leaning the Earth puts Florida under the start; from there the ground track crosses Africa, as the real one did
    lean = math.radians(28.6) if name == "Prop_Earth" else 0
    key(name, "rotation_euler", *[(f, Vector((lean, -math.radians(a), 0)), *hold(f)) for f, _, _, a in out])
    for layer in bpy.data.objects[name].animation_data.action.layers:         # the ground slides by at a steady speed
        for fc in (c for s in layer.strips for b in s.channelbags for c in b.fcurves if c.data_path == "rotation_euler"):
            for k in fc.keyframe_points:
                if k.interpolation != 'CONSTANT':
                    k.interpolation = 'LINEAR'


def recede(start, h, turn, way):
    """A globe that shrinks with distance behind a craft on its way out: heights, turns and the way to it at the end."""
    out = []
    for i in range(12):
        t = i / 11
        ease = min(1, max(0, t * 1.12 - 0.12))
        out.append((start + round(79 * t), 0.5, h[0] * (h[1] / h[0]) ** (ease ** 1.2), turn[0] + (turn[1] - turn[0]) * t,
                    up(-1).slerp(Vector(way).normalized(), ease ** 0.8)))
    return out


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, remap(MOVED)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    H = 'CONSTANT'
    FLAT = math.radians(90)                                   # lying along the orbit
    zero = Vector((0, 0, 0))

    # The whole rocket: off the platform, leaning over in flight, then only the ship that is left of it
    climb = [(f, up(78 * ((f - 14) / 66) ** 2)) for f in range(14, 80, 11)] + [(80, up(78), H)]
    lean = lambda a: Vector((0, a, 0))
    cabin_at = lambda z, x=0.0: Vector((x, 0, z - height(3751)))                # upright, heat shield at a height
    fall = math.radians(-63)                                  # nose up and back: the heat shield leads
    air = lambda z: CENTER + Vector((z * -0.5, 0, z))
    key("Rocket", "location", (1, up(0)), *climb, (FIRST, pose(1600), H), (RING, pose(2750), H), (SECOND, pose(2700), H),
        (ORBIT, pose(3250, FLAT), H), (TO_MOON, pose(3250)), (TO_MOON + 79, pose(3250, at=CENTER + Vector((9, 0, 5))), H), (DOCK, pose(3700), H),
        (AT_MOON, pose(3560, FLAT), H), (REJOIN, pose(3560, FLAT), H), (HOME, pose(3700)), (HOME + 79, pose(3700, at=CENTER + Vector((5, 0, 3))), H),
        (REENTRY, pose(3751, fall)), (REENTRY + 79, pose(3751, fall, air(-6)), H),
        (CHUTES, cabin_at(40)), (CHUTES + 22, cabin_at(30)), (CHUTES + 79, cabin_at(12), H),
        (SPLASH, cabin_at(8)), (SPLASH + 16, cabin_at(0.1)), (SPLASH + 20, cabin_at(-1.5)), (SPLASH + 26, cabin_at(-0.2)), (SPLASH + 34, cabin_at(-0.7)), (SPLASH + 79, cabin_at(-0.7), H),
        (REST, up(0), H))
    key("Rocket", "rotation_euler", (1, zero, H), (FIRST, lean(TILT), H), (ORBIT, lean(FLAT), H), (TO_MOON, lean(TILT), H), (AT_MOON, lean(FLAT), H),
        (HOME, lean(TILT), H), (REENTRY, lean(fall), H), (CHUTES, lean(math.radians(-7))), (CHUTES + 26, lean(math.radians(5))), (CHUTES + 52, lean(math.radians(-4))), (CHUTES + 79, zero, H), (REST, zero, H))

    # The globes
    FAR = Vector((-0.71, 0.71, -0.3)).normalized()
    globe("Prop_Earth", (FIRST, 1.4, 175, 1), (FIRST + 79, 1.4, 170, 5), (RING, 1.4, 170, 6), (RING + 79, 1.4, 165, 10), (SECOND, 1.3, 128, 14), (SECOND + 79, 1.3, 128, 22),
          (ORBIT, 1.0, 105, 30), (ORBIT + 79, 1.0, 105, 78),
          *recede(TO_MOON, (62, 2600), (262, 285), (-0.56, 0.82, -0.28)),
          (DOCK, 0.5, 2800, 288, FAR), (DOCK + 79, 0.5, 3250, 291, FAR),
          (REENTRY, 1.2, 250, 236), (REENTRY + 79, 1.2, 125, 262))
    globe("Prop_Moon", (AT_MOON, 0.8, 190, 150), (AT_MOON + 79, 0.8, 85, 184), (UNDOCK, 0.8, 85, 190), (UNDOCK + 79, 0.8, 85, 212),
          (DESCENT, 0.8, 95, -50), (DESCENT + 79, 0.8, 26, -24), (REJOIN, 0.8, 80, 150), (REJOIN + 79, 0.8, 80, 176), (GOODBYE, 0.8, 80, 176), (GOODBYE + 79, 0.8, 80, 198),
          *recede(HOME, (52, 2900), (176, 190), (-0.65, 0.73, -0.35)))

    # Stages: dropped one by one in flight; lifted apart in Explore
    offset("Stack_First", (1, 0), (FIRST + 24, 0), (FIRST + 78, -62, H), (REST, 0), (MOVED, 14))
    offset("Stack_Ring", (1, 0), (RING + 8, 0), (RING + 44, -46, H), (REST, 0), (MOVED, 23))
    offset("Stack_Second", (1, 0), (SECOND + 22, 0), (SECOND + 78, -58, H), (REST, 0), (MOVED, 35))
    offset("Stack_Third", (1, 0, H), (REST, 0), (MOVED, 48))
    offset("Stack_Tower", (1, 0), (RING + 42, 0), (RING + 78, Vector((14, 0, 70)), H), (REST, 0), (MOVED, 76))
    offset("Stack_Columbia", (1, 0, H), (REST, 0), (MOVED, 67))
    offset("Stack_Eagle", (1, 0), (DOCK + 68, 0), (DOCK + 79, 10, H), (AT_MOON, 0, H), (REST, 0), (MOVED, 57.5))

    # Turning around to fetch Eagle
    dock = (3646 - 3700) * 0.0254
    home = bpy.data.objects["Fly_Columbia"].location.copy()
    offset("Fly_Columbia", (1, 0), (DOCK + 4, 0), (DOCK + 24, 15), (DOCK + 46, 15), (DOCK + 64, dock), (DOCK + 68, dock), (DOCK + 79, dock + 10, H),
           (AT_MOON, dock, H), (UNDOCK + 30, dock), (UNDOCK + 79, dock + 5), (REJOIN, dock, H), (GOODBYE + 24, dock), (GOODBYE + 79, dock - 3, H), (HOME, 0, H), (REST, 0, H))
    key("Fly_Columbia", "rotation_euler", (1, zero), (DOCK + 24, zero), (DOCK + 46, Vector((math.pi, 0, 0)), H), (HOME, zero, H), (REST, zero, H))

    # Before reentry the service module leaves, and Columbia turns its heat shield to the front
    ahead = Vector((math.pi, 0, 0))                           # nose first, both turned about the joint between them
    joint = 2 * (3751 - 3700) * 0.0254
    offset("Fly_Service", (1, 0, H), (REENTRY, joint), (REENTRY + 8, joint), (REENTRY + 40, Vector((-3, 5, joint + 24))), (REENTRY + 60, Vector((-6, 9, joint + 46)), H), (REST, 0, H))
    key("Fly_Service", "rotation_euler", (1, zero, H), (REENTRY, ahead), (REENTRY + 8, ahead), (REENTRY + 60, ahead + Vector((0.7, 0.4, 0)), H), (REST, zero, H))
    key("Fly_Cabin", "rotation_euler", (1, zero, H), (REENTRY, ahead), (REENTRY + 18, ahead), (REENTRY + 42, zero, H),
        (SPLASH + 17, zero), (SPLASH + 27, Vector((0, math.radians(150), 0))), (SPLASH + 43, Vector((0, math.radians(156), 0))), (SPLASH + 55, Vector((0, math.radians(-8), 0))), (SPLASH + 60, Vector((0, math.radians(5), 0))), (SPLASH + 65, zero, H), (REST, zero, H))
    offset("Fly_Cabin", (1, 0), (SPLASH + 17, 0), (SPLASH + 27, 1.9), (SPLASH + 43, 2.0), (SPLASH + 55, 0, H), (REST, 0, H))
    for k in range(3):
        n = f"Prop_Parachute_{k + 1}"
        out = Vector(polar(20 + 120 * k, 1))
        lean_out = lambda deg: Vector((math.radians(deg) * -out.y, math.radians(deg) * out.x, 0))
        key(n, "rotation_euler", (CHUTES, lean_out(8)), (CHUTES + 30, lean_out(23)), (CHUTES + 55, lean_out(21)), (CHUTES + 79, lean_out(23), H),
            (SPLASH, lean_out(22)), (SPLASH + 18, lean_out(22)), (SPLASH + 40, Vector((0, math.radians(84 + 5 * k), 0)), H))
        key(n, "scale", (CHUTES, Vector((0.1, 0.1, 1.0))), (CHUTES + 9 + 2 * k, Vector((0.3, 0.3, 1.02))), (CHUTES + 26 + 2 * k, Vector((1, 1, 1))), (CHUTES + 79, Vector((1, 1, 1)), H),
            (SPLASH, Vector((1, 1, 1))), (SPLASH + 18, Vector((1, 1, 1))), (SPLASH + 40, Vector((0.35, 0.9, 1)), H))
        key(f"Prop_Float_{k + 1}", "scale", (SPLASH, Vector((0.02,) * 3)), (SPLASH + 30 + 2 * k, Vector((0.02,) * 3)), (SPLASH + 42 + 2 * k, Vector((1, 1, 1)), H))
    # Divers put the collar around Columbia flat, and it fills with air
    key("Prop_Collar", "scale", (SPLASH + 63, Vector((1.12, 1.12, 0.08))), (SPLASH + 66, Vector((1.1, 1.1, 0.12))), (SPLASH + 74, Vector((1, 1, 1)), H))
    key("Prop_Splash", "scale", (SPLASH + 14, Vector((1, 1, 0.1))), (SPLASH + 20, Vector((5.5, 5.5, 4.5))), (SPLASH + 26, Vector((8, 8, 2.4))), (SPLASH + 33, Vector((10, 10, 0.05)), H))
    key("Prop_Heat", "scale", (REENTRY + 46, Vector((0.7, 0.7, 0.05))), (REENTRY + 60, Vector((0.95, 0.95, 0.7))), *[(REENTRY + 60 + 3 * i, Vector((1, 1, 1 + 0.07 * (-1) ** i))) for i in range(1, 6)], (REENTRY + 79, Vector((1, 1, 1.05)), H))
    for k in range(4):
        d = 45 + 90 * k
        n = f"Hinge_Adapter_{k + 1}"
        o = bpy.data.objects[n]
        o.rotation_mode = 'QUATERNION'
        ax = Vector(polar(d + 90, 1))
        turn = lambda deg: Quaternion(ax, math.radians(deg) * OUT)
        away = Vector(polar(d, 34)) + up(9)
        key(n, "rotation_quaternion", (1, turn(0)), (DOCK + 5, turn(0)), (DOCK + 16, turn(48)), (DOCK + 40, turn(100), H), (REST, turn(0)), (MOVED, turn(48)))
        offset(n, (1, 0), (DOCK + 12, 0), (DOCK + 44, away, H), (REST, 0, H))

    # First stage engines: the outer four swing to steer
    for k in range(4):
        key(f"Gimbal_F1_{k + 1}", "rotation_euler", (1, Vector((0, 0, 0)), H), (REST, Vector((0, math.radians(-5), 0))), (MIDDLE, Vector((0, 0, 0))), (MOVED, Vector((0, math.radians(5), 0))))

    # Eagle: from Columbia's nose to the Moon and back
    docked = lambda away=0.0: pose(3560, FLAT) + Matrix.Rotation(FLAT, 4, 'Y') @ up(height(3228) - away)
    free = pose(3560, FLAT) + Matrix.Rotation(FLAT, 4, 'Y') @ up(height(3228) - 8)
    fly = lambda deg, x=0.0, z=0.0: CENTER + Vector((x, 0, z)) - Matrix.Rotation(math.radians(deg), 4, 'Y') @ up(3.2)
    key("Eagle", "location", (1, zero, H), (UNDOCK, docked()), (UNDOCK + 28, docked()), (UNDOCK + 46, free), (UNDOCK + 79, free + Vector((-3, 0, 0)), H),
        (DESCENT, fly(-90, -8, 2)), (DESCENT + 30, fly(-80, -4, 1)), (DESCENT + 60, fly(-24, 3, -2)), (DESCENT + 79, fly(-6, 7, -5), H),
        (LAND, Vector((-15, 6, 30))), (LAND + 34, Vector((-3, 1.2, 9))), (LAND + 62, zero, H),
        (REJOIN, docked(28)), (REJOIN + 26, docked(7)), (REJOIN + 46, docked(), H),
        (GOODBYE + 14, docked()), (GOODBYE + 79, docked(14), H), (REST, zero, H))
    o = bpy.data.objects["Eagle"]
    o.rotation_mode = 'QUATERNION'
    # After undocking, Collins looks Eagle over as it turns
    q = lambda tilt, turn=0.0: Quaternion((0, 1, 0), math.radians(tilt)) @ Quaternion((0, 0, 1), math.radians(turn))
    key("Eagle", "rotation_quaternion", (1, q(0), H), (UNDOCK, q(90)), (UNDOCK + 44, q(90)), *[(UNDOCK + 44 + 7 * i, q(90, 50 * i)) for i in range(1, 5)], (UNDOCK + 79, q(90, 250), H),
        (DESCENT, q(-90, 90)), (DESCENT + 30, q(-80, 90)), (DESCENT + 60, q(-24, 90)), (DESCENT + 79, q(-6, 90), H), (LAND, q(0), H),
        (REJOIN, q(90), H), (GOODBYE + 14, q(90)), (GOODBYE + 79, q(90, 30), H), (REST, q(0), H))
    for k in range(4):                                        # the legs unfold
        key(f"Hinge_Leg_{k + 1}", "rotation_euler", (1, zero, H), (UNDOCK, lean(FOLD)), (UNDOCK + 4, lean(FOLD)), (UNDOCK + 20, zero, H), (REST, zero, H))
    key("Hinge_Hatch", "rotation_euler", (1, Vector((0, 0, 0)), H), (WALK + 4, Vector((0, 0, 0))), (WALK + 26, Vector((0, 0, math.radians(88))), H),
        (LEAVE, Vector((0, 0, 0)), H), (REST, Vector((0, 0, 0))), (MOVED, Vector((0, 0, math.radians(88)))))
    tray = bpy.data.objects["Hinge_Tray"]
    tray.rotation_mode = 'QUATERNION'
    fold = lambda deg: Quaternion(Vector(polar(45, 1)), math.radians(deg) * OUT)
    key("Hinge_Tray", "rotation_quaternion", (1, fold(0), H), (WALK + 14, fold(0)), (WALK + 40, fold(112), H), (REST, fold(0)), (MOVED, fold(112)))
    offset("Fly_Ascent", (1, 0), (LEAVE + 12, 0), *[(LEAVE + 12 + 11 * i, 44 * (i / 6) ** 2) for i in range(1, 6)], (LEAVE + 78, 44, H), (REJOIN, 0, H), (REST, 0), (MOVED, 9))
    key("Env_Moon_Flag", "rotation_euler", (1, Vector((0, 0, 0))), (LEAVE + 18, Vector((0, 0, 0))), (LEAVE + 34, Vector((math.radians(86), 0, 0)), H), (REST, Vector((0, 0, 0)), H))
    key("Hinge_Radar", "rotation_euler", (1, Vector((0, 0, 0)), H), (REST, Vector((0, 0, 0))), (MOVED, Vector((math.radians(-75), 0, 0))))

    # Flames flicker
    burn = {"Prop_Flame_J2": (FIRST + 34, SECOND + 22), "Prop_Flame_Third": (SECOND + 40, ORBIT + 14, TO_MOON + 6, TO_MOON + 74),
            "Prop_Flame_Tower": (RING + 42, RING + 79), "Prop_Flame_Eagle_L": (DESCENT, LAND + 62), "Prop_Flame_Eagle_A": (LEAVE + 10, LEAVE + 80), "Prop_Flame_Columbia": (AT_MOON + 8, AT_MOON + 66, HOME + 8, HOME + 66)}
    rng = np.random.default_rng(3)
    for o in bpy.data.objects:
        for start, times in burn.items():
            if o.name.startswith(start):
                w = rng.uniform(0.94, 1.05, 200)
                key(o.name, "scale", (1, Vector((1, 1, 1))), *[(f, Vector((w[i], w[i], w[-i - 1] ** 2))) for i, f in enumerate(f for a, b in zip(times[::2], times[1::2]) for f in range(a, b, 5))])
    # The first stage's fire ends at the deflector below the pad until the rocket has climbed clear of it
    rise = lambda f: 78 * max(0, (f - 14) / 66) ** 2 if f <= 80 else 1e3
    for i in range(5):
        w = rng.uniform(0.94, 1.05, 60)
        key(f"Prop_Flame_F1_{i + 1}", "scale", (1, Vector((1, 1, 1))), *[(f, Vector((w[j], w[j], min(1.5, (rise(f) + 13.5) / 38.1) * w[-j - 1]))) for j, f in enumerate(range(5, FIRST + 23, 3))])
    for n in ("Prop_Fire_South", "Prop_Fire_North"):
        grow = lambda f: min(1.0, 0.15 + (f - 5) / 9) * (1 if f < 44 else max(0.05, 1 - (f - 44) / 26))
        key(n, "scale", *[(f, Vector((1, 1, grow(f) * rng.uniform(0.93, 1.05)))) for f in range(5, 72, 3)])
    for i, (_, begin, a, b, size, _) in enumerate(smoke()):
        n, a, b = f"Prop_Smoke_{i + 1:02d}", Vector(a), Vector(b)
        z = bpy.data.objects[n].rotation_euler.z
        at = [begin + (80 - begin) * t / 6 for t in range(7)]
        out = [1 - (1 - t / 6) ** 1.9 for t in range(7)]      # fast out of the trench, then slower and slower
        key(n, "location", *[(round(f), a.lerp(b, u)) for f, u in zip(at, out)])
        key(n, "scale", *[(round(f), Vector((1, 1, 1)) * max(4, size * u ** 0.75)) for f, u in zip(at, out)])
        key(n, "rotation_euler", (begin, Vector((0, 0, z))), (80, Vector((0.25, 0.1, z + 0.35))))
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print(len(bpy.data.actions), "animated objects; rest, middle and moved are frames", *map(remap, (REST, MIDDLE, MOVED)))


OUT = 1                                                       # sense of rotation that opens a panel outward
main()
