"""
Moving parts for the Explore buttons, keyed on the empties and shape keys build_model.py makes
(frames at 30 fps):

    Wing warping    Roll left / Level / Roll right   frames 10 / 25 / 40     (cradle, wings and rudder together)
    Elevator        Down / Level / Up                frames 50 / 62 / 74     (with the pilot's lever)
    Engine          Stopped / Running                frames 100 to 220       (two propeller turns, repeated)
    Takeoff         On the rail / In the air         frames 240 / 330        (the truck is left on the rail)

    python scripts/animate.py      (after build_model.py)
"""

import math
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.dirname(HERE)
THROW, ROD = 0.0508, 0.254
TURNS = 2                       # propeller turns in the loop: 46 chain links pass
CRANK_TURNS = 6                 # really 5.75 (23 teeth to 8); a whole number so that the loop joins up
START, END = 100, 220


def key(obj, frame, loc=None, rot=None):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert("location", frame=frame)
    if rot is not None:
        obj.rotation_euler = rot
        obj.keyframe_insert("rotation_euler", frame=frame)


def shape_key(obj, name, frame, value):
    k = obj.data.shape_keys.key_blocks[name]
    k.value = value
    k.keyframe_insert("value", frame=frame)


def curves(holder):
    ad = holder.animation_data
    if ad and ad.action:
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    yield from bag.fcurves


def smooth(holder, kind):
    for fc in curves(holder):
        for kp in fc.keyframe_points:
            kp.interpolation = kind


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "wright_flyer.blend"))
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, 330
    ob = bpy.data.objects

    # Wing warping: 1 rolls right. The rudder turns with the wings to hold the nose straight.
    cradle, rudder = ob["Slide_Cradle"], ob["Hinge_Rudder"]
    rest = cradle.location.copy()
    warped = [o for o in ob if o.type == 'MESH' and o.data.shape_keys and "Warp" in o.data.shape_keys.key_blocks]
    for frame, v in ((10, -1), (25, 0), (40, 1)):
        for o in warped:
            shape_key(o, "Warp", frame, v)
        key(cradle, frame, loc=(rest[0], rest[1] - 0.075 * v, rest[2]))
        key(rudder, frame, rot=(0, 0, math.radians(12) * v))

    # Elevator: positive turns the nose down. The posts follow with their Down and Up shape keys.
    posts = [o for o in ob if o.type == 'MESH' and o.data.shape_keys and "Down" in o.data.shape_keys.key_blocks]
    for frame, a in ((50, 13), (62, 0), (74, -13)):
        r = math.radians(a)
        for name in ("Upper", "Lower", "Link"):
            key(ob[f"Hinge_Elevator_{name}"], frame, rot=(0, r, 0))
        for o in posts:
            shape_key(o, "Down", frame, max(0, a / 13))
            shape_key(o, "Up", frame, max(0, -a / 13))
        key(ob["Hinge_Elevator_Lever"], frame, rot=(0, r * 1.6, 0))

    # Engine: the crank and the right propeller turn one way; the crossed chain turns the left one back
    for name, turns in (("Spin_Crank", CRANK_TURNS), ("Spin_Crank_Front", CRANK_TURNS), ("Spin_Cam", CRANK_TURNS / 2), ("Spin_Propeller_Right", TURNS), ("Spin_Propeller_Left", -TURNS)):
        o = ob[name]
        tilt = o.rotation_euler[1]
        key(o, START, rot=(0, tilt, 0))
        key(o, END, rot=(math.tau * turns, tilt, 0))
        smooth(o, 'LINEAR')
    for n in range(1, 5):
        piston, rod = ob[f"Slide_Piston_{n}"], ob[f"Swing_Rod_{n}"]
        p0, r0 = piston.location.copy(), rod.location.copy()
        side = -1 if n in (1, 4) else 1
        cy = r0[1] + side * THROW                              # the crank's centre line
        for frame in range(START, END + 1):
            a = math.tau * CRANK_TURNS * (frame - START) / (END - START)
            y, z = -side * THROW * math.cos(a), -side * THROW * math.sin(a)
            reach = math.sqrt(ROD ** 2 - z ** 2)
            key(piston, frame, loc=(p0[0], cy + y + reach, p0[2]))
            key(rod, frame, loc=(r0[0], cy + y, r0[2] + z), rot=(-math.asin(z / ROD), 0, 0))
        smooth(piston, 'LINEAR')
        smooth(rod, 'LINEAR')
    # Each chain steps on by one link, over and over
    for name, links in (("Drive_Chain_Left", 23 * TURNS), ("Drive_Chain_Right", 23 * TURNS), ("Engine_Timing_Chain", 6 * CRANK_TURNS)):
        step = (END - START) / links
        for i in range(links):
            shape_key(ob[name], "Step", START + i * step, 0)
            shape_key(ob[name], "Step", START + (i + 1) * step - 0.01, 1)
        smooth(ob[name].data.shape_keys, 'LINEAR')

    # Takeoff: 36 feet along the rail, then up; the truck runs on a little and stays behind
    flyer, truck = ob["Flyer"], ob["Slide_Truck"]
    t0 = truck.location.copy()
    for i in range(0, 91, 3):
        t = i / 90
        x = 11.0 * t ** 1.8
        up = max(0.0, (t - 0.60) / 0.40)
        lift = 2.4 * up * up * (3 - 2 * up)
        pitch = -math.radians(5.5) * math.sin(math.pi * min(1, up * 1.15)) if up < 0.87 else 0
        key(flyer, 240 + i, loc=(x, 0, lift), rot=(0, pitch, 0))
        key(truck, 240 + i, loc=(t0[0] + min(x, 5.6 + (x - 5.6) * 0.35 if x > 5.6 else x), 0, 0))
    scene.frame_set(1)
    for o in warped:
        o.data.shape_keys.key_blocks["Warp"].value = 0
    # Frame 1 must be the resting pose
    for frame in (1,):
        for o in warped:
            shape_key(o, "Warp", frame, 0)
        for o in posts:
            shape_key(o, "Down", frame, 0)
            shape_key(o, "Up", frame, 0)
        key(cradle, frame, loc=rest)
        key(rudder, frame, rot=(0, 0, 0))
        for name in ("Upper", "Lower", "Link", "Lever"):
            key(ob[f"Hinge_Elevator_{name}"], frame, rot=(0, 0, 0))
    scene.frame_set(1)
    bpy.ops.wm.save_mainfile(compress=True)
    print("saved animation")


main()
