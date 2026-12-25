"""
Add the timeline motion to space_shuttle.blend: eight phases of 90 frames at 30 fps.

    python scripts/animate.py            (with the `bpy` module), or
    blender -b space_shuttle.blend --python-exit-code 1 -P scripts/animate.py

Runs after build_model.py and saves the file. Safe to rerun: it clears the old animation first.
Visibility comes from timeline.json, which the web page reads too; everything else is keyed here.

    1   1983  rollout: Discovery is towed out of the Palmdale plant on its own wheels
    91  1984  stacking: the orbiter is lowered onto the tank between the boosters
    181 1984  first launch (STS-41-D)
    271 1988  return to flight (STS-26): boosters, then the tank, fall away; the orbiter turns level in orbit
    361 1990  STS-31: payload bay doors open over the folded Hubble and the robot arm unberths
    451 1990  the arm lifts the Hubble Space Telescope out, holds it while its wings and antennas open, and lets it go
    541 2011  the orbiter docks with the space station (STS-133)
    631 2011  reentry glide, touchdown and the drag chute
"""

import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hubble  # noqa: E402
import shapes as S  # noqa: E402
import build_model as B  # noqa: E402

MODEL_DIR = os.path.dirname(HERE)
class _Objects:
    """bpy.data.objects, looked up fresh (opening a file replaces it)."""
    def __getitem__(self, name):
        return bpy.data.objects[name]

    def get(self, name):
        return bpy.data.objects.get(name)


OBJ = _Objects()


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def track(keys, f):
    """Interpolate a list of (frame, value-tuple) keys with eased segments."""
    if f <= keys[0][0]:
        return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f <= f1:
            t = smooth((f - f0) / (f1 - f0))
            return tuple(a + (b - a) * t for a, b in zip(v0, v1))
    return keys[-1][1]


# ------------------------------------------------------------------------------------------
# Keyframing helpers
# ------------------------------------------------------------------------------------------

def clear_animation():
    for obj in bpy.data.objects:
        obj.animation_data_clear()
        obj.hide_render = obj.hide_viewport = False
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)


_last_quat = {}


def key_matrix(obj, frame, m):
    loc, rot, scale = m.decompose()
    obj.rotation_mode = 'QUATERNION'
    prev = _last_quat.get(obj.name)
    if prev is not None and prev.dot(rot) < 0:
        rot.negate()
    _last_quat[obj.name] = rot.copy()
    obj.location = loc
    obj.rotation_quaternion = rot
    obj.scale = scale
    obj.keyframe_insert("location", frame=frame)
    obj.keyframe_insert("rotation_quaternion", frame=frame)
    obj.keyframe_insert("scale", frame=frame)


def key_euler(obj, frame, rot_deg=None, loc=None, scale=None):
    obj.rotation_mode = 'XYZ'
    if rot_deg is not None:
        obj.rotation_euler = [math.radians(a) for a in rot_deg]
        obj.keyframe_insert("rotation_euler", frame=frame)
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert("location", frame=frame)
    if scale is not None:
        obj.scale = scale
        obj.keyframe_insert("scale", frame=frame)


def key_visibility(timeline):
    scene = bpy.context.scene
    for name, show, hide in timeline["visibility"]:
        obj = OBJ.get(name)
        if obj is None:
            print("visibility: no object", name)
            continue
        objs = [obj] + list(obj.children_recursive)
        for o in objs:
            for frame, hidden in ((scene.frame_start, show > scene.frame_start), (show, False)) + \
                    (((hide, True),) if hide is not None else ()):
                o.hide_render = o.hide_viewport = hidden
                o.keyframe_insert("hide_render", frame=frame)
                o.keyframe_insert("hide_viewport", frame=frame)
        for o in objs:
            if o.animation_data and o.animation_data.action:
                for fc in fcurves(o):
                    if fc.data_path.startswith("hide_"):
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'CONSTANT'


def fcurves(obj):
    act = obj.animation_data.action
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


# ------------------------------------------------------------------------------------------
# Poses
# ------------------------------------------------------------------------------------------

def contact(gear):
    """Where a leg's tires meet the runway, in the orbiter's frame, with its weight on them."""
    lean = math.radians(S.LANDED_PITCH_DEG)
    r = gear["wheel_r"]
    return B.L(gear["pivot"][0] - r * math.sin(lean), 0.0, gear["axle_z"] - r * math.cos(lean))


MAIN_CONTACT, NOSE_CONTACT = contact(S.MAIN_GEAR), contact(S.NOSE_GEAR)
LAYOUT = B.stack_layout()
ORBIT = Matrix.Translation((20.0, 0.0, 150.0))


def ground_pose(cx, cz, pitch_deg):
    """Orbiter with its main-wheel contact point at (cx, 0, cz), pitched nose-down by pitch_deg."""
    return (Matrix.Translation((cx, 0.0, cz)) @ Matrix.Rotation(math.radians(pitch_deg), 4, 'Y')
            @ Matrix.Translation(-MAIN_CONTACT))


LANDED_X = MAIN_CONTACT.x
LANDING = [(0, (-74.0, 17.0, 4.0)),  # in view of the web page's camera from the first frame
            (39, (-62.0, 12.0, 0.0)), (63, (-25.0, 2.0, -6.0)),
           (73, (-14.0, 0.25, -7.0)), (81, (-8.5, 0.0, -2.0)), (85, (-6.4, 0.0, S.LANDED_PITCH_DEG - 1.0)),
           (89, (LANDED_X, 0.0, S.LANDED_PITCH_DEG))]


def landing_pose(df):
    cx, cz, p = track(LANDING, df)
    return ground_pose(cx, cz, p)


# ------------------------------------------------------------------------------------------
# Landing gear (in the orbiter's frame)
# ------------------------------------------------------------------------------------------

DOOR_OPEN = {"Main": 96.0, "Nose": 88.0}
GEAR_DOWN, GEAR_UP = 760, 790  # Explore's own copy of the motion, with the orbiter parked


def gear_motion(t):
    """(how far the doors are open, how far the legs are down), each 0 to 1, at `t` from stowed (0) to down (1)."""
    return min(t / 0.36, 1.0), smooth((t - 0.30) / 0.70)


def leg_stretch(gear, at_contact, f):
    """How far a leg reaches below its loaded length: fully in the air, less once its tires touch the runway."""
    p = root_matrix(f) @ at_contact
    down = root_matrix(f).to_3x3() @ Vector((0, 0, -1))
    return min(max(p.z / -down.z, 0.0), gear["stretch"])


def parked_stretch(gear, at_contact, down):
    """The same for Explore, where the legs fold with the orbiter parked: only as far as the runway allows."""
    lean = math.radians(S.LANDED_PITCH_DEG)
    up = Vector((-math.sin(lean), 0, math.cos(lean)))
    pivot = B.L(gear["pivot"][0], 0.0, gear["pivot"][1])
    turn = Matrix.Rotation(math.radians(-gear["stowed"] * (1 - down)), 3, 'Y')
    axle = pivot + turn @ Vector((0, 0, gear["axle_z"] - gear["pivot"][1]))
    drop = -(turn @ Vector((0, 0, -1))).dot(up)  # how much lower the tires get per meter of stretch
    clear = (axle - at_contact).dot(up) - gear["wheel_r"]
    return min(clear / drop, gear["stretch"]) if drop > 0.01 else gear["stretch"]


def aim(obj, frame, at, toward, rest_at, rest_toward):
    """Key a link that was built from rest_at toward rest_toward, so that it runs from `at` toward `toward`."""
    turn = (rest_toward - rest_at).rotation_difference(toward - at)
    key_matrix(obj, frame, Matrix.Translation(at) @ turn.to_matrix().to_4x4())


def key_leg(name, gear, side, frame, down, stretch):
    """Pose one leg, its piston, torque link and braces."""
    up = Vector((0, 0, 1))
    at = lambda p: B.L(p[0], side * gear["y"], p[1])
    pivot = at(gear["pivot"])
    swing = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(-gear["stowed"] * (1 - down)), 4, 'Y')
    key_matrix(OBJ[name], frame, swing)
    slide = Vector((0, 0, -stretch))
    key_matrix(OBJ[f"{name}_Piston"], frame, Matrix.Translation(slide))
    top, bottom, half = gear["torque"]
    a, b0 = at(top) - pivot, at(bottom) - pivot
    aft = Vector((-1, 0, 0))
    rest, apex = B.fold(a, b0, half, half, aft), B.fold(a, b0 + slide, half, half, aft)
    aim(OBJ[f"{name}_Torque_Upper"], frame, a, apex, a, rest)
    aim(OBJ[f"{name}_Torque_Lower"], frame, b0 + slide, apex, b0, rest)
    # the drag brace: its knee breaks upward as the leg swings forward
    top, knee0, end0 = (at(p) for p in gear["brace"])
    end = swing @ (end0 - pivot)
    knee = B.fold(top, end, (knee0 - top).length, (end0 - knee0).length, up)
    aim(OBJ[f"{name}_Brace_Upper"], frame, top, knee, top, knee0)
    aim(OBJ[f"{name}_Brace_Lower"], frame, knee, end, knee0, end0)
    if "lock" in gear:
        end0, half = at(gear["lock"][0]), gear["lock"][1]
        end = swing @ (end0 - pivot)
        rest, mid = B.fold(knee0, end0, half, half, up), B.fold(knee, end, half, half, up)
        aim(OBJ[f"{name}_Lock_Front"], frame, knee, mid, knee0, rest)
        aim(OBJ[f"{name}_Lock_Back"], frame, end, mid, end0, rest)


def key_gear_doors(frame, open_share):
    for where, wide in DOOR_OPEN.items():
        for side, sign in (("Left", 1), ("Right", -1)):
            key_euler(OBJ[f"Gear_Door_{where}_{side}"], frame, (sign * wide * open_share, 0, 0))
    for side, sign in (("Left", 1), ("Right", -1)):
        door, cylinder, rod = (OBJ[f"Gear_Door_Main_{part}{side}"] for part in ("", "Cylinder_", "Rod_"))
        on_door = Vector(OBJ[f"Gear_Door_Main_Rod_End_{side}"].location)
        mount = door.parent.matrix_basis
        end = lambda share: mount @ Matrix.Translation(door.location) @ Matrix.Rotation(math.radians(sign * DOOR_OPEN["Main"] * share), 4, 'X') @ on_door
        well = B.L(S.MAIN_DOOR_ROD[0], sign * S.MAIN_DOOR_ROD[1][0], S.MAIN_DOOR_ROD[1][1])
        aim(cylinder, frame, well, end(open_share), well, end(0.0))
        aim(rod, frame, end(open_share), well, end(0.0), well)


def key_gear():
    """Down for the rollout, stowed until the landing, then lowered; and once more for Explore's buttons."""
    legs = [("Gear_Main_Left", S.MAIN_GEAR, 1, MAIN_CONTACT), ("Gear_Main_Right", S.MAIN_GEAR, -1, MAIN_CONTACT),
            ("Gear_Nose", S.NOSE_GEAR, 0, NOSE_CONTACT)]
    t_of = {f: (f - 670) / 18 for f in range(670, 689)}  # in the glide, a moment before touchdown
    t_of |= {f: 1.0 for f in (1, 90, *range(689, 721))}
    t_of |= {f: (GEAR_UP - f) / (GEAR_UP - GEAR_DOWN) for f in range(GEAR_DOWN, GEAR_UP + 1)}
    t_of[91] = 0.0
    for f in sorted(t_of):
        doors, down = gear_motion(t_of[f])
        for name, gear, side, touch in legs:
            in_air = 91 <= f <= 720
            stretch = leg_stretch(gear, touch, f) if in_air else max(parked_stretch(gear, touch, down), 0.0)
            key_leg(name, gear, side, f, down, stretch)
        key_gear_doors(f, doors)


MATED = (Matrix.Translation(LAYOUT["orbiter"]) @ Matrix.Rotation(math.radians(-90), 4, 'Y'))


def stack_motion(f):
    """Motion of the whole launch stack, as a matrix applied to its parts' pad positions."""
    if f < 196:
        dz = 0.0
    elif f < 270:
        dz = 60.0 * ((f - 196) / 74.0) ** 2
    else:
        dz = 60.0 + 0.62 * (f - 270)
    tilt = 52.0 * smooth((f - 236) / 90.0)
    pivot = Vector((0.0, 0.0, LAYOUT["srb_base"] + 25.0))
    return (Matrix.Translation((0, 0, dz)) @ Matrix.Translation(pivot) @
            Matrix.Rotation(math.radians(tilt), 4, 'Y') @ Matrix.Translation(-pivot))


def root_matrix(f):
    if f <= 90:
        # 1983 rollout: towed slowly forward on its own wheels.
        return Matrix.Translation((-14.0 * (1 - smooth((f - 1) / 89)), 0, 0)) @ landing_pose(89)
    if f <= 180:
        off = track([(91, (-16.0, 0.0, 22.0)), (128, (-4.0, 0.0, 5.0)), (152, (0.0, 0.0, 0.0))], f)
        return Matrix.Translation(off) @ MATED
    if f <= 325:
        return stack_motion(f) @ MATED
    if f <= 360:
        start = stack_motion(325) @ MATED
        # back away from the tank along the stack's -X, then turn level in orbit
        away = stack_motion(325).to_3x3() @ Vector((-1, 0, 0))
        t1 = smooth((f - 325) / 10.0)
        moved = Matrix.Translation(away * 4.0 * t1) @ start
        t2 = smooth((f - 332) / 28.0)
        loc0, q0, _ = moved.decompose()
        loc1, q1, _ = ORBIT.decompose()
        if q0.dot(q1) < 0:
            q1.negate()
        return Matrix.Translation(loc0.lerp(loc1, t2)) @ q0.slerp(q1, t2).to_matrix().to_4x4()
    if f <= 630:
        return ORBIT.copy()
    return landing_pose(min((f - 631) * 89 / 84, 89))  # wheels stop by 715


def tank_matrix(f):
    if f <= 325:
        return stack_motion(min(f, 325))
    m = stack_motion(325)
    d = f - 325
    local = (Matrix.Translation((0.16 * d, 0, -0.35 * d)) @
             Matrix.Translation((0, 0, LAYOUT["et_base"] + 23)) @ Matrix.Rotation(math.radians(0.5 * d), 4, 'Y') @
             Matrix.Translation((0, 0, -(LAYOUT["et_base"] + 23))))
    return m @ local


def booster_matrix(f, sign):
    if f <= 286:
        return stack_motion(f)
    d = f - 286
    m = stack_motion(f)
    c = Vector((0, sign * S.SRB_OFFSET_Y, LAYOUT["srb_base"] + 22.0))
    local = (Matrix.Translation((0.05 * d, sign * 0.42 * d, -1.15 * d)) @ Matrix.Translation(c) @
             Matrix.Rotation(math.radians(-sign * 0.7 * d), 4, 'X') @ Matrix.Translation(-c))
    return m @ local


# ------------------------------------------------------------------------------------------
# Robot arm inverse kinematics (in the orbiter's frame)
# ------------------------------------------------------------------------------------------

SHOULDER = B.L(*S.ARM_SHOULDER)


def arm_ik(tip, out=(0.0, 0.0, 1.0)):
    """Joint angles (yaw, shoulder pitch, elbow, and the wrist's three) that put the end effector's tip at `tip`.
    `out` points from the tip back along the end effector: straight up when it reaches down into the bay."""
    out = Vector(out).normalized()
    wrist = Vector(tip) + out * S.ARM_WRIST
    d = wrist - SHOULDER
    yaw = math.atan2(-d.y, -d.x)
    h = math.hypot(d.x, d.y)
    v = d.z
    l1, l2 = S.ARM_UPPER, S.ARM_LOWER
    c2 = (h * h + v * v - l1 * l1 - l2 * l2) / (2 * l1 * l2)
    if c2 > 1.0:
        raise ValueError(f"The arm can't reach {tuple(tip)}")
    a2 = -math.acos(max(-1.0, c2))  # elbow up
    a1 = math.atan2(v, h) - math.atan2(l2 * math.sin(a2), l1 + l2 * math.cos(a2))
    boom = Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(a1 + a2, 3, 'Y')
    turn = Vector((-1, 0, 0)).rotation_difference(boom.inverted() @ -out).to_euler('XYZ')
    return tuple(math.degrees(a) for a in (yaw, a1, a2, *turn))


def key_arm(frame, angles):
    yaw, a1, a2, *wrist = angles
    key_euler(OBJ["Arm_Upper_Boom"], frame, (0, a1, yaw))
    key_euler(OBJ["Arm_Lower_Boom"], frame, (0, a2, 0))
    key_euler(OBJ["Arm_Wrist"], frame, wrist)


STOWED = (0.0,) * 6
RAISED = Vector((B.NOSE_X - 15.5, 0.6, 11.8))


def lerp_angles(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ------------------------------------------------------------------------------------------
# Hubble's release (in the orbiter's frame)
# ------------------------------------------------------------------------------------------

HUBBLE_BAY = B.L(17.65, -0.05, 6.39)
HUBBLE_HELD = Vector((1.8, -3.4, 16.0))  # where the arm holds it while its wings open
GRAB, LIFT, OPEN, RELEASE = 461, 464, 486, 514  # arm on the fixture; out of the bay; wings start; let go


def hubble_pose(frame):
    """Up out of the bay, then a roll that brings the arm to its port side,
    clear of the wings, and after the release a slow drift away."""
    t = min(max((frame - LIFT) / (OPEN - LIFT), 0.0), 1.0)
    rise, turn = smooth(t / 0.8), smooth(t)
    at = Vector([a + (b - a) * w for a, b, w in zip(HUBBLE_BAY, HUBBLE_HELD, (turn, turn, rise))])
    m = (Matrix.Translation(at) @ Matrix.Rotation(math.radians(-8 * turn), 4, 'Y') @
         Matrix.Rotation(math.radians(-130 * turn), 4, 'X'))
    k = max(frame - RELEASE, 0)
    drift = k * k / (k + 8) if k else 0.0  # eases away
    return Matrix.Translation(Vector((-0.04, -0.06, 0.08)) * drift) @ m


def fixture(frame, gap=0.0):
    """Where the end effector goes to hold the telescope, `gap` metres off the fixture, and its direction."""
    m = hubble_pose(frame)
    out = m.to_3x3() @ hubble.GRAPPLE_OUT
    return m @ hubble.GRAPPLE + out * gap, out


def key_hubble_release():
    """Step 6: grapple, lift, open the wings and antennas on the arm, let go, back off and stow."""
    up = arm_ik(RAISED)
    hover = arm_ik(*fixture(GRAB, 0.9))
    for f in range(451, GRAB - 3):
        key_arm(f, lerp_angles(up, hover, smooth((f - 451) / (GRAB - 4 - 451))))
    for f in range(GRAB - 4, GRAB + 1):
        key_arm(f, arm_ik(*fixture(GRAB, 0.9 * (1 - smooth((f - GRAB + 4) / 4)))))
    for f in range(GRAB + 1, RELEASE + 1):
        key_arm(f, arm_ik(*fixture(f)))
    for f in range(RELEASE + 1, 541):  # straight back off the fixture
        key_arm(f, arm_ik(*fixture(RELEASE, 1.6 * smooth((f - RELEASE) / 16))))
    back = arm_ik(*fixture(RELEASE, 1.6))
    for k in range(0, 25):
        key_arm(541 + k, lerp_angles(back, STOWED, smooth(k / 24)))

    scope = OBJ["Prop_Hubble"]
    for f in (1, *range(LIFT, 541)):
        key_matrix(scope, f, hubble_pose(f))
    for name, side in (("Left", 1), ("Right", -1)):
        for f in range(OPEN, OPEN + 10):
            key_euler(OBJ[f"Prop_Hubble_Wing_{name}"], f, (0, 0, side * 90 * smooth((f - OPEN) / 9)))
        for f in range(OPEN + 9, OPEN + 25):
            key_euler(OBJ[f"Prop_Hubble_Blanket_{name}"], f, scale=(1, 1, 0.03 + 0.97 * smooth((f - OPEN - 9) / 15)))
    for name, side in (("Top", 1), ("Bottom", -1)):
        for f in range(OPEN + 6, OPEN + 23):
            a = math.radians(-90 * smooth((f - OPEN - 6) / 16))
            # the bottom boom is the top one, turned half around the telescope
            m = Matrix.Rotation(0 if side > 0 else math.pi, 4, 'X') @ Matrix.Rotation(a, 4, 'Y')
            m.translation = OBJ[f"Prop_Hubble_Antenna_{name}"].location
            key_matrix(OBJ[f"Prop_Hubble_Antenna_{name}"], f, m)


# Motions only for the Explore page's moving-part buttons, after the timeline's last frame (720),
# so the timeline never shows them. Each hinge empty turns about its local X (see hinge() in
# build_model.py): it rests level through frame 740 and the buttons play to frame 730 or 750.
EXPLORE_MOTIONS = {
    # empty-name prefix: (angle at frame 730, angle at frame 750), degrees
    "Elevon_Hinge_": (30, -15),  # trailing edge up 30, down 15 (the real limits are 33 and 18)
    "BodyFlap_Hinge": (11.7, -22.5),  # its real travel
    "Rudder_Hinge": (-27, 27),  # trailing edge to port, to starboard
    "Speedbrake_Hinge_Left": (0, -45),  # both halves splay out, about 87 degrees in all
    "Speedbrake_Hinge_Right": (0, 45),
    "Gimbal_SSME_1": (7.5, -7.5),  # nozzle exhaust swung up and down
    "Gimbal_SSME_2": (7.5, -4.5),  # the lower two stay clear of the body flap when it is up
    "Gimbal_SSME_3": (7.5, -4.5),
    "Gimbal_OMS_": (6, -6),
}


def key_explore_motions():
    scene = bpy.context.scene
    scene.frame_end = GEAR_UP
    for obj in bpy.data.objects:
        for prefix, (a, b) in EXPLORE_MOTIONS.items():
            if obj.name.startswith(prefix):
                obj.rotation_mode = 'XYZ'
                rest = obj.rotation_euler.copy()
                for frame, angle in ((1, 0), (720, 0), (730, a), (740, 0), (750, b)):
                    obj.rotation_euler = (rest.x + math.radians(angle), rest.y, rest.z)
                    obj.keyframe_insert("rotation_euler", frame=frame)
                obj.rotation_euler = rest


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "space_shuttle.blend"))
    scene = bpy.context.scene
    with open(os.path.join(MODEL_DIR, "timeline.json"), encoding="utf-8") as fh:
        timeline = json.load(fh)
    clear_animation()
    _last_quat.clear()

    # Markers for each phase
    scene.timeline_markers.clear()
    for p in timeline["phases"]:
        scene.timeline_markers.new(p["marker"], frame=p["start"])

    root, tank = OBJ["Orbiter"], OBJ["Tank_External"]
    for f in range(1, 721):
        key_matrix(root, f, root_matrix(f))
        if 90 <= f <= 362:
            key_matrix(tank, f, tank_matrix(f))
            key_matrix(OBJ["Booster_Left"], f, booster_matrix(f, 1))
            key_matrix(OBJ["Booster_Right"], f, booster_matrix(f, -1))

    key_gear()

    # Payload bay doors open in orbit and close before reentry.
    for name, sign in (("Doors_Port", -1), ("Doors_Starboard", 1)):
        d = OBJ[name]
        for frame, angle in ((1, 0), (368, 0), (396, 175.5), (630, 175.5), (631, 0)):  # shut in the cut to the landing
            key_euler(d, frame, (sign * angle, 0, 0))

    # Robot arm: unberth, lift Hubble out and let it go (1990), stow again before the space station (2011).
    key_arm(1, STOWED)
    key_arm(400, STOWED)
    up = arm_ik(RAISED)
    for k in range(0, 46, 3):
        m = lerp_angles(STOWED, up, smooth(k / 45))
        key_arm(400 + k, (up[0] * smooth((k - 6) / 39), *m[1:]))  # up first, then across: Hubble is under it
    key_hubble_release()
    key_arm(720, STOWED)

    # Space station: approaches and docks onto the docking ring.
    iss = OBJ["Prop_Space_Station"]
    dock = B.L(S.STATION_PAYLOAD_BAY[0] + 1.25, 0.0, 4.4 + 2.85)
    key_euler(iss, 1, (0, 0, 0), loc=dock + Vector((0, 0, 40)))
    key_euler(iss, 561, (0, 0, 0), loc=dock + Vector((0, 0, 40)))
    key_euler(iss, 614, (0, 0, 0), loc=dock)

    # Plumes and launch smoke grow as they light.
    for name in ("Prop_Plume_SSME_1_Center", "Prop_Plume_SSME_2_Left", "Prop_Plume_SSME_3_Right"):
        o = OBJ[name]
        key_euler(o, 186, scale=(0.4, 0.4, 0.2))
        key_euler(o, 194, scale=(1, 1, 1))
    for name in ("Prop_Plume_Booster_Left", "Prop_Plume_Booster_Right"):
        o = OBJ[name]
        key_euler(o, 196, scale=(0.5, 0.5, 0.15))
        key_euler(o, 204, scale=(1, 1, 1))
    smoke = OBJ["Prop_Launch_Smoke"]
    key_euler(smoke, 192, scale=(0.3, 0.3, 0.3))
    key_euler(smoke, 270, scale=(1.5, 1.5, 1.3))

    # Drag chute streams out behind the tail after touchdown.
    chute = OBJ["Prop_Drag_Chute"]
    key_euler(chute, 703, scale=(0.05, 0.05, 0.05))
    key_euler(chute, 713, scale=(1, 1, 1))

    key_explore_motions()
    key_visibility(timeline)
    scene.frame_set(720)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODEL_DIR, "space_shuttle.blend"), compress=True)
    print("Animated and saved")


if __name__ == "__main__":
    main()
