"""
Moving parts for the Explore buttons, keyed on hinge empties (frames at 30 fps):

    Steering        Left / Center / Right      frames 100 / 110 / 120   (front wheels and steering wheel)
    Wheels          Stopped / Rolling          frames 130 to 160        (one full turn forward, repeated)
    Bodywork        On / Off                   frames 200 / 230         (engine cover, sidepods, roll hoop lift off)
    Nose            On / Off                   frames 240 / 265         (nose cone and front wing slide forward)

    python -c "exec(open('scripts/animate.py').read())"     (after build_model.py and texture.py)
"""

import math
import os

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "scripts")
MODEL_DIR = os.path.dirname(HERE)
XF, XR = 2.875 / 2, -2.875 / 2


def empty(name, loc, parent=None):
    e = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
    if e.name not in bpy.context.scene.collection.all_objects:
        bpy.data.collections["Car"].objects.link(e)
    e.empty_display_size = 0.15
    if parent:
        e.parent = parent
        e.matrix_parent_inverse = parent.matrix_world.inverted()
    bpy.context.view_layer.update()
    mw = e.matrix_world.copy()
    mw.translation = Vector(loc)
    e.matrix_world = mw
    bpy.context.view_layer.update()
    return e


def attach(obj, hinge):
    bpy.context.view_layer.update()
    mw = obj.matrix_world.copy()
    obj.parent = hinge
    obj.matrix_parent_inverse = hinge.matrix_world.inverted()
    obj.matrix_world = mw


def key(obj, frame, loc=None, rot=None):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert("location", frame=frame)
    if rot is not None:
        obj.rotation_euler = rot
        obj.keyframe_insert("rotation_euler", frame=frame)


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "mclaren_mp4_4.blend"))
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, 265
    scene.frame_set(1)
    ob = bpy.data.objects

    # Wheels: spin hinges at each hub; front ones sit inside steering hinges on the kingpin
    for corner, xc, yc, r in (("Front_Left", XF, 0.912, 0.3125), ("Front_Right", XF, -0.912, 0.3125),
                              ("Rear_Left", XR, 0.835, 0.33), ("Rear_Right", XR, -0.835, 0.33)):
        parent = None
        if corner.startswith("Front"):
            parent = empty(f"Hinge_Steer_{corner}", (xc, 0.80 * math.copysign(1, yc), r))
        spin = empty(f"Hinge_Spin_{corner}", (xc, yc, r), parent)
        for part in ("Tyre", "Rim", "Nut"):
            attach(ob[f"Wheel_{corner}_{part}"], spin)
        if parent:                                 # calipers steer with the front wheels but never spin
            attach(ob[f"Brake_{corner}"], parent)

    # Steering wheel turns about its column
    col = Vector((XF - 0.73, 0, 0.535))
    sw = empty("Hinge_Steer_Cockpit_Wheel", col)
    sw.rotation_euler = (0, math.radians(-62), 0)   # line the hinge up with the column
    attach(ob["Cockpit_Steering_Wheel"], sw)

    # Removable bodywork and nose
    cover = empty("Hinge_Cover", (XF - 1.9, 0, 0.5))
    for o in list(ob):
        if o.name.startswith("Body_Cover_"):
            attach(o, cover)
    nose = empty("Hinge_Nose", (XF + 0.2, 0, 0.3))
    for name in ("Body_Nose", "Wing_Front", "Wing_Front_Endplates", "Wing_Front_Endplates_Inner"):
        attach(ob[name], nose)

    lock = math.radians(20)
    for corner in ("Front_Left", "Front_Right"):
        h = ob[f"Hinge_Steer_{corner}"]
        for f, a in ((100, lock), (110, 0.0), (120, -lock)):
            key(h, f, rot=(0, 0, a))
    # The hinge is tilted with the column, so turning about its local X turns the wheel in its plane
    for f, a in ((100, math.radians(-90)), (110, 0.0), (120, math.radians(90))):
        key(sw, f, rot=(a, math.radians(-62), 0))
    for corner in ("Front_Left", "Front_Right", "Rear_Left", "Rear_Right"):
        h = ob[f"Hinge_Spin_{corner}"]
        key(h, 130, rot=(0, 0, 0))
        key(h, 160, rot=(0, 2 * math.pi, 0))         # the top of the wheel moves towards the nose
    base = cover.location.copy()
    key(cover, 200, loc=base)
    key(cover, 230, loc=base + Vector((-0.25, 0, 0.85)))
    base = nose.location.copy()
    key(nose, 240, loc=base)
    key(nose, 265, loc=base + Vector((0.75, 0, 0)))

    # Smooth starts and stops; the full-turn spin stays linear
    for o in ob:
        ad = o.animation_data
        if not (ad and ad.action):
            continue
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'LINEAR' if o.name.startswith("Hinge_Spin") else 'BEZIER'
    scene.frame_set(1)
    bpy.ops.wm.save_mainfile()
    print("saved animation")


main()
