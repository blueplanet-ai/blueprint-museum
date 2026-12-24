"""
Transfer the real orbiter's surface from the Smithsonian's 3D scan of Discovery onto this model.
Runs after texture.py:

    python scripts/scan_bake.py                 (with the `bpy` module), or
    blender -b space_shuttle.blend --python-exit-code 1 -P scripts/scan_bake.py [-- Part ...]

The scan ("Orbiter Space Shuttle OV-103 Discovery", Smithsonian Institution, CC0 public domain,
https://sketchfab.com/3d-models/orbiter-space-shuttle-ov-103-discovery-5f7176a2ae284d6b99fc970c9d265c04)
is not stored in the repository: download its glTF binary to scan/discovery_scan.glb first.

Our model and the scan have the same shape to within a few centimetres, so the scan is lined up
nose-to-tail with the orbiter and Cycles bakes its photo color onto each part's existing UV map
("selected to active"). Where the scan has no surface nearby (inside the payload bay, the wheel
wells, the hidden faces of moving parts), rays miss and the procedural texture from texture.py
stays. NASA insignia are painted out (PAINT_OUT below): the site does not show them.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shapes as S  # noqa: E402
import texture  # noqa: E402  (UV unwrapping and the baked-material setup)

MODEL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(MODEL_DIR, "space_shuttle.blend")
TEX_DIR = os.path.join(MODEL_DIR, "textures")
SCAN = os.path.join(MODEL_DIR, "scan", "discovery_scan.glb")
BAKE_FRAME = 720  # doors shut, gear down: the pose the scan was taken in

# part -> color map size
TARGETS = {
    "Fuselage_Forward": 2048, "Fuselage_Mid": 2048, "Fuselage_Aft": 2048,
    "Doors_Port": 2048, "Doors_Starboard": 2048,
    "Wing_Left": 2048, "Wing_Right": 2048,
    "Wing_Left_Elevon_Inboard": 512, "Wing_Left_Elevon_Outboard": 512,
    "Wing_Right_Elevon_Inboard": 512, "Wing_Right_Elevon_Outboard": 512,
    "Tail_Rudder_Left": 512, "Tail_Rudder_Right": 512, "Tail_Fin": 2048,
    "OMS_Pod_Left": 1024, "OMS_Pod_Right": 1024, "BodyFlap": 1024,
    "RCS_Aft_Left": 512, "RCS_Aft_Right": 512,
    "Gear_Door_Nose_Left": 512, "Gear_Door_Nose_Right": 512,  # open, as they are in the scan
    "Gear_Door_Main_Left": 1024, "Gear_Door_Main_Right": 1024,  # see BORROWED_FROM
    # parts texture.py leaves plain: they get a UV map and a skin here
    "SSME_1_Center": 1024, "SSME_2_Left": 1024, "SSME_3_Right": 1024,
    "OMS_Engine_Left": 512, "OMS_Engine_Right": 512,
    "Fuselage_Engine_Shield_Center": 512, "Fuselage_Engine_Shield_Left": 512, "Fuselage_Engine_Shield_Right": 512,
    "OMS_Shield_Left": 256, "OMS_Shield_Right": 256,
}
PLAIN = {"SSME_": (168, 166, 162), "OMS_Engine": (150, 146, 140), "Fuselage_Engine_Shield": (138, 136, 131),
         "OMS_Shield": (138, 136, 131)}  # fallback color where the scan can't reach
# The scan sees the main gear doors edge-on, so each is skinned with the belly tiles this many meters aft of
# its closed position, where the underside has the same slope.
BORROWED_FROM = 4.15
# NASA insignia ("meatball") on the scan: center of the disc, its radius, and how far the red
# swoosh reaches, in this model's coordinates. The site shows no NASA insignia, so they are painted
# over from the blanket around them. The flag, "United States" and "Discovery" stay.
PAINT_OUT = [((-8.40, 5.75, 4.06), 1.10, 1.50),    # port wing, upper surface
             ((-7.56, 4.44, 4.15), 0.18, 0.30),    # the end of its red stroke
             ((-8.75, 2.70, 5.41), 0.37, 0.52),    # aft fuselage, port side
             ((-8.84, -2.72, 5.40), 0.38, 0.52)]   # aft fuselage, starboard side
# The scan is ragged along the wing roots, where its photos could not see into the corner. This box
# (x, |y| and z ranges) on the mid fuselage gets the plain blanket colour found just above it.
WING_ROOT = ((-5.6, -1.5), (2.45, 2.8), (3.9, 4.50))
# Farther forward only the thin strip that the scan leaves out (hidden by its wing glove) does.
GLOVE_ROOT = ((4.6, 9.75), (2.45, 2.8), (2.9, 3.75))
LOOK_STRAIGHT_DOWN = {"Wing_Left", "Wing_Right", "BodyFlap", "Wing_Left_Elevon_Inboard",
                      "Wing_Left_Elevon_Outboard", "Wing_Right_Elevon_Inboard", "Wing_Right_Elevon_Outboard"}  # flat parts: bake along the vertical
EXTRUSION = 0.30   # rays start this far outside our surface...
MAX_RAY = 0.60     # ...and look this far for the scan's
# The nose is built from the scan itself, so its rays can stay close to the skin. That keeps them
# from landing on the open gear doors.
CLOSE = {"Fuselage_Forward": (0.12, 0.42)}


def straighten(scan, roots):
    """Turn and slide the scan sideways until its body is centered on ours all the way along. The
    nose and tail tips alone can't do this: the nose is blunt, so its foremost scan point can sit
    a hand's width to one side."""
    import numpy as np
    bpy.context.view_layer.update()
    P = np.concatenate([np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in scan])
    P = P[(P[:, 2] > 4.3) & (P[:, 2] < 6.2)]  # the body's sides, above the wings
    xs, mids = [], []
    for x in np.arange(-7.0, 17.0, 0.25):
        y = P[np.abs(P[:, 0] - x) < 0.125, 1]
        if len(y) > 20:
            xs.append(x)
            mids.append((y.max() + y.min()) / 2)
    xs, mids = np.array(xs), np.array(mids)
    for _ in range(3):  # a line through the middles, leaving out the odd ones
        slope, offset = np.polyfit(xs, mids, 1)
        off = np.abs(mids - slope * xs - offset)
        keep = off <= max(2.5 * np.median(off), 0.005)
        xs, mids = xs[keep], mids[keep]
    turn = Matrix.Rotation(-math.atan(slope), 4, 'Z') @ Matrix.Translation((0, -offset, 0))
    for r in roots:
        r.matrix_world = turn @ r.matrix_world
    bpy.context.view_layer.update()
    print("scan turned %.2f deg, nose moved %.2f m sideways" % (-math.degrees(math.atan(slope)),
                                                               -(slope * 18.0 + offset)))


def import_scan():
    """Import the scan, drop its ground plane and line it up with our orbiter, nose and tail tip."""
    # The drawings' nose and tail tips (not our own mesh's, which is itself measured on the scan).
    nose, tail = bpy.data.objects["Orbiter"].matrix_world @ Vector((18.52, 0.0, 4.65)), \
        bpy.data.objects["Orbiter"].matrix_world @ Vector((-18.48, 0.0375, 16.62))
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(filepath=SCAN)
    new = [o for o in bpy.data.objects if o.name not in before]
    for o in new:
        if o.type == 'MESH' and len(o.data.polygons) < 10:  # the ground plane
            bpy.data.objects.remove(o)
    new = [o for o in bpy.data.objects if o.name not in before]
    roots = [o for o in new if o.parent is None]
    for r in roots:  # the scan's nose points along -y
        r.matrix_world = Matrix.Rotation(math.radians(90), 4, 'Z') @ r.matrix_world
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    scan = [o for o in new if o.type == 'MESH']
    S = []
    for o in scan:
        e = o.evaluated_get(dg)
        S += [e.matrix_world @ v.co for v in e.data.vertices]
    sn, st = max(S, key=lambda p: p.x), max(S, key=lambda p: p.z)
    a_scan = math.atan2((sn - st).z, (sn - st).x)
    a_mine = math.atan2((nose - tail).z, (nose - tail).x)
    R = Matrix.Rotation(a_scan - a_mine, 4, 'Y')
    if abs(math.atan2(((R @ sn) - (R @ st)).z, ((R @ sn) - (R @ st)).x) - a_mine) > 1e-3:
        R = Matrix.Rotation(a_mine - a_scan, 4, 'Y')
    mid_s, mid_m = (R @ sn + R @ st) / 2, (nose + tail) / 2
    T = Matrix.Translation(Vector((mid_m.x - mid_s.x, mid_m.y - mid_s.y, mid_m.z - mid_s.z)))
    for r in roots:
        r.matrix_world = T @ R @ r.matrix_world
    # The scan sits rolled about 1.5 degrees (its right wing higher): level the wing tips.
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    S = []
    for o in scan:
        e = o.evaluated_get(dg)
        S += [e.matrix_world @ v.co for v in e.data.vertices]
    tips = [[p for p in S if sign * p.y > 10.5 and p.z < mid_m.z] for sign in (1, -1)]
    (zl, yl), (zr, yr) = [(sum(p.z for p in t) / len(t), sum(p.y for p in t) / len(t)) for t in tips]
    roll = math.atan2(zr - zl, yl - yr)
    pivot = Vector((0, 0, (zl + zr) / 2))
    Rx = Matrix.Translation(pivot) @ Matrix.Rotation(roll, 4, 'X') @ Matrix.Translation(-pivot)
    for r in roots:
        r.matrix_world = Rx @ r.matrix_world
    straighten(scan, roots)
    print("scan length %.2f m, ours %.2f m, roll %.2f deg" % ((sn - st).length, (nose - tail).length,
                                                            math.degrees(roll)))
    # bake plain photo color: no metal, so the diffuse pass is the full base color
    for o in scan:
        for slot in o.material_slots:
            bsdf = next(n for n in slot.material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            for l in list(bsdf.inputs['Metallic'].links):
                slot.material.node_tree.links.remove(l)
            bsdf.inputs['Metallic'].default_value = 0.0
    return scan


def doubled(a):
    """Twice the size, blended smoothly between pixels (plain repeats leave visible blocks)."""
    import numpy as np
    for axis in (0, 1):
        before = np.concatenate([a.take([0], axis), a.take(range(a.shape[axis] - 1), axis)], axis)
        after = np.concatenate([a.take(range(1, a.shape[axis]), axis), a.take([-1], axis)], axis)
        pair = np.stack([0.75 * a + 0.25 * before, 0.75 * a + 0.25 * after], axis + 1)
        shape = list(a.shape)
        shape[axis] *= 2
        a = pair.reshape(shape).astype(np.float32)
    return a


def inpaint(px, known):
    """Fill the pixels that aren't known from the ones around them (pull-push: average known
    pixels into ever coarser levels, then fill each gap from the finest level that covers it)."""
    import numpy as np
    w = known.astype(np.float32)
    levels = [(px * w[..., None], w)]
    while levels[-1][1].shape[0] > 1:
        v, w = levels[-1]
        h = v.shape[0] // 2
        v = v.reshape(h, 2, h, 2, -1).sum((1, 3))
        w = w.reshape(h, 2, h, 2).sum((1, 3))
        levels.append((v, w))
    fill = levels[-1][0] / np.maximum(levels[-1][1], 1e-6)[..., None]
    for v, w in reversed(levels[:-1]):
        fill = doubled(fill)
        own = v / np.maximum(w, 1e-6)[..., None]
        fill = np.where((w > 0)[..., None], own, fill)
    return np.where(known[..., None], px, fill)


def image_array(img):
    import numpy as np
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def insignia(obj, P, c):
    """Mask of the pixels of obj's new color map that belong to a NASA insignia (P: each pixel's
    position on obj)."""
    import numpy as np
    mask = np.zeros(c.shape[:2], bool)
    spots = [(p, r, reach) for p, r, reach in PAINT_OUT if (np.linalg.norm(P - np.array(p), axis=-1) < r).any()]
    if not spots:
        return mask
    srgb = np.clip(c[..., :3], 0, 1) ** (1 / 2.2)
    tinted = srgb.max(-1) - srgb.min(-1) > 0.085  # the blankets are nearly grey
    for p, rad, reach in spots:
        d = np.linalg.norm(P - np.array(p), axis=-1)
        mask |= (d < rad) | (tinted & (d < reach))
    for _ in range(4):  # take in the soft edges too
        grown = mask.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            grown |= np.roll(np.roll(mask, dy, 0), dx, 1)
        mask = grown
    print("  painted out %d insignia pixels" % mask.sum())
    return mask


def beside_nose_doors(P):
    """Mask of the belly pixels beside the open nose gear doors, where the scan shows hinges and smears."""
    to_drawing = np_matrix(bpy.data.objects["Orbiter"].matrix_world.inverted())
    D = P @ to_drawing[:3, :3].T + to_drawing[:3, 3]
    x, y, z = 18.52 - D[..., 0], abs(D[..., 1]), D[..., 2]
    return (x > 0.85) & (x < 3.95) & (y > 0.55) & (y < 1.0) & (z < 4.2 - 0.2 * x), D


def glove_edge(P):
    """Mask of the pixels along the wing glove's black edge, where some rays slip past the scan's or
    land on the white tiles beyond it."""
    import numpy as np
    to_drawing = np_matrix(bpy.data.objects["Orbiter"].matrix_world.inverted())
    D = P @ to_drawing[:3, :3].T + to_drawing[:3, 3]
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "body_scan.json"), encoding="utf-8") as fh:
        ys, xs = np.array(json.load(fh)["leading_edge"]).T
    x = 18.52 - D[..., 0]
    return (x > 8.75) & (x < 17.8) & (np.interp(x, xs, ys) - abs(D[..., 1]) < 0.15)


def np_matrix(m):
    import numpy as np
    return np.array([list(row) for row in m])


def beside_main_doors(P):
    """How much to cover (0 to 1) of the wing's underside along the main gear doors' hinges, where the scan
    shows the open wells, and a mask of the clean skin behind it."""
    import numpy as np
    to_drawing = np_matrix(bpy.data.objects["Orbiter"].matrix_world.inverted())
    D = P @ to_drawing[:3, :3].T + to_drawing[:3, 3]
    x, y = 18.52 - D[..., 0], abs(D[..., 1])
    (x0, x1), (_, y1), _ = S.MAIN_WELL.values()
    below = (y > y1 - 0.05) & (y < y1 + 0.45) & (D[..., 2] < 3.4)
    fade = lambda v, a, b: np.clip((b - v) / (b - a), 0, 1)  # 1 up to a, 0 from b on
    cover = fade(y, y1 + 0.32, y1 + 0.42) * fade(x, x1 - 0.05, x1 + 0.1) * fade(-x, 0.0 - x0, 0.1 - x0)
    return cover * below, below & (x > x1 + 0.25) & (x < x1 + 5.0), D


def borrow(maps, cover, near, D, out=0.0, aft=0.0):
    """Cover part of the maps with the clean skin of `near` that lies `out` meters farther from the
    centerline and `aft` meters behind. `cover` says how much, 0 to 1."""
    import numpy as np
    from mathutils.kdtree import KDTree
    rows, cols = np.nonzero(near)
    tree = KDTree(len(rows))
    for k, p in enumerate(D[near].tolist()):
        tree.insert(p, k)
    tree.balance()
    zone = cover > 0
    at = np.argwhere(zone)
    share = cover[zone][:, None].astype(np.float32)
    pick = []
    for x, y, z in D[zone].tolist():
        side = 1 if y > 0 else -1
        pick.append(tree.find((x - aft, y + side * out, z + out * 0.5))[1])
    for a in maps:
        a[at[:, 0], at[:, 1]] += (a[rows[pick], cols[pick]] - a[at[:, 0], at[:, 1]]) * share


def door_edge(obj, P):
    """Mask of the pixels along a nose door's edges, where the scan shows its seals and hinges."""
    m = np_matrix(obj.matrix_world.inverted())
    x, y = abs(P @ m[0, :3] + m[0, 3]), abs(P @ m[1, :3] + m[1, 3])
    half = max(abs(v.co.x) for v in obj.data.vertices)
    return (x > half - 0.06) | (y < 0.07) | (y > 0.58)


def give_skin(obj, size):
    """UV-unwrap a part that has no baked texture yet and give it a plain one to bake into."""
    import numpy as np
    rgb = next(c for p, c in PLAIN.items() if obj.name.startswith(p))
    texture.smart_uv(obj)
    color = bpy.data.images.new(f"{obj.name}_color", size, size)
    color.pixels.foreach_set(np.tile(np.array(texture.lin(rgb), np.float32), size * size))
    relief = bpy.data.images.new(f"{obj.name}_normal", size, size)
    relief.colorspace_settings.name = 'Non-Color'
    relief.pixels.foreach_set(np.tile(np.array((0.5, 0.5, 1.0, 1.0), np.float32), size * size))
    mat = texture.baked_material(obj, color, relief, 0.5)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.data.polygons.foreach_set("material_index", [0] * len(obj.data.polygons))


def straight_down_cage(obj):
    """A copy of obj with its upper and lower faces pushed straight up and down. Baking from it
    sends the rays vertically, so the scan's markings land on a flat part without the sideways
    stretch that rays along a curved airfoil's normals give."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = obj.evaluated_get(dg)
    mesh = bpy.data.meshes.new_from_object(e)
    W = e.matrix_world
    R3 = W.to_3x3()
    for v in mesh.vertices:
        n = (R3 @ v.normal).normalized()
        p = W @ v.co
        d = Vector((0, 0, math.copysign(1, n.z))) if abs(n.z) > 0.35 else n
        v.co = p + d * 0.45
    cage = bpy.data.objects.new(f"{obj.name}_cage", mesh)
    bpy.context.scene.collection.objects.link(cage)
    return cage


def resized(a, size):
    """Scale a square pixel array to size x size (sizes are powers of two)."""
    n = a.shape[0]
    while a.shape[0] < size:
        a = doubled(a)
    if n > size:
        k = n // size
        return a.reshape(size, k, size, k, -1).mean((1, 3))
    return a


def door_over_belly(door):
    """A stand-in for a main gear door that shares its mesh: shut, and moved aft over a plain stretch of belly."""
    mount = door.parent
    stand_in = bpy.data.objects.new(door.name + "_stand_in", door.data)
    bpy.context.scene.collection.objects.link(stand_in)
    aft = Matrix.Translation((-BORROWED_FROM, 0, 0))
    root = bpy.data.objects["Orbiter"].matrix_world
    stand_in.matrix_world = root @ aft @ mount.matrix_basis @ Matrix.Translation(door.location)
    return stand_in


def bake_part(obj, scan, size):
    """Bake the scan's color and surface relief onto obj; return (color, relief) images."""
    import numpy as np
    if obj.name.startswith(tuple(PLAIN)):
        give_skin(obj, size)
    mat = obj.material_slots[0].material
    tree = mat.node_tree
    tex = {n.image.name.rsplit("_", 1)[1]: n for n in tree.nodes
           if n.type == 'TEX_IMAGE' and n.image and n.image.name.rsplit("_", 1)[-1] in ("color", "normal")}
    pc, pn = (resized(image_array(tex[k].image), size) for k in ("color", "normal"))
    color = bpy.data.images.new(f"{obj.name}_color_scan", size, size)
    relief = bpy.data.images.new(f"{obj.name}_normal_scan", size, size)
    relief.colorspace_settings.name = 'Non-Color'
    zero = np.zeros(size * size * 4, np.float32)
    color.pixels.foreach_set(zero)
    relief.pixels.foreach_set(zero)  # pixels left at 0 are rays that found no scan surface
    node = tree.nodes.new('ShaderNodeTexImage')
    tree.nodes.active = node
    shells = [m for m in obj.modifiers if m.type == 'SOLIDIFY']
    for m in shells:
        m.show_render = m.show_viewport = False
    bpy.ops.object.select_all(action='DESELECT')
    for s in scan:
        s.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    own = bpy.data.images.new(f"{obj.name}_position", size, size, float_buffer=True)
    cage = straight_down_cage(obj) if obj.name in LOOK_STRAIGHT_DOWN else None
    for img, kind in ((color, 'DIFFUSE'), (relief, 'NORMAL')):
        node.image = img
        kw = dict(pass_filter={'COLOR'}) if kind == 'DIFFUSE' else dict(normal_space='TANGENT')
        if cage:
            kw.update(use_cage=True, cage_object=cage.name)
        else:
            extrusion, max_ray = CLOSE.get(obj.name, (EXTRUSION, MAX_RAY))
            kw.update(cage_extrusion=extrusion, max_ray_distance=max_ray)
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, margin=0, use_clear=False, **kw)
    if cage:
        mesh = cage.data
        bpy.data.objects.remove(cage)
        bpy.data.meshes.remove(mesh)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    node.image = own
    bpy.ops.object.bake(type='POSITION', margin=0, use_clear=True)  # where each pixel is on our part
    for m in shells:
        m.show_render = m.show_viewport = True
    tree.nodes.remove(node)

    c, n = image_array(color), image_array(relief)
    P = image_array(own)[..., :3]
    bpy.data.images.remove(own)
    hit = n[..., 3] > 0.5
    logo = insignia(obj, P, c)
    # A ray that went through a gap in the scan lands on its inside: the surface it finds faces
    # away from ours. Those pixels are filled in from the photo around them.
    inside = hit & (n[..., 2] < 0.62)
    # The insignia are only paint, so the relief under them stays.
    good = hit & ~inside
    if obj.name.startswith("Gear_Door_Nose"):
        good &= ~door_edge(obj, P)
    edge = glove_edge(P) if obj.name in ("Wing_Left", "Wing_Right") else np.zeros(hit.shape, bool)
    good &= ~(edge & (c[..., :3].mean(-1) > 0.07))
    c, n = inpaint(c, good & ~logo), inpaint(n, good)
    grain = doubled(doubled(np.random.default_rng(1).normal(0, 1, (size // 4, size // 4, 1)).astype(np.float32)))
    if logo.any():  # a little of the blanket's own mottling, so the patch doesn't look blank
        c[logo, :3] *= 1 + 0.012 * grain[logo]
    if obj.name.startswith("Gear_Door_Nose"):
        # Our doors don't hang at quite the angle of the scan's, so only the fine relief is kept.
        k = 32
        broad = np.repeat(np.repeat(resized(n, size // k), k, 0), k, 1)
        n[..., :2] -= broad[..., :2] - 0.5
        n[..., :2] = 0.5 + (n[..., :2] - 0.5) * 0.7
        c[..., :3] *= 0.6  # hanging open, the doors caught more light than the belly they close into
    # where there is no scan nearby at all, keep the procedural texture
    miss = ~hit & ~edge
    c[miss], n[miss] = pc[miss], pn[miss]
    if obj.name == "Fuselage_Forward":
        zone, D = beside_nose_doors(P)
        near = good & ~zone & (D[..., 0] > 14.0) & (D[..., 0] < 18.2) & (D[..., 2] < 5.0)
        borrow((c, n), zone & (P != 0).any(-1), near, D, out=0.42)
    if obj.name in ("Wing_Left", "Wing_Right"):
        cover, near, D = beside_main_doors(P)
        borrow((c, n), cover * (P != 0).any(-1), near & good, D, aft=BORROWED_FROM + 0.2)
    if obj.name == "Fuselage_Mid":
        within = lambda v, r: (v > r[0]) & (v < r[1])
        for (xs, ys, zs), where in ((WING_ROOT, True), (GLOVE_ROOT, ~hit)):
            for y in (1, -1):
                side = within(P[..., 0], xs) & within(y * P[..., 1], ys)
                root, above = side & within(P[..., 2], zs) & where, side & within(P[..., 2], (zs[1], zs[1] + 0.12))
                c[root], n[root] = np.median(c[above], axis=0), np.median(n[above], axis=0)
                c[root, :3] *= 1.05 + 0.02 * grain[root]  # the photo gets lighter and mottled higher up
    color.pixels.foreach_set(c.ravel())
    relief.pixels.foreach_set(n.ravel())
    for kind, img in (("color", color), ("normal", relief)):
        old = tex[kind].image
        tex[kind].image = img
        bpy.data.images.remove(old)
        img.name = f"{obj.name}_{kind}"
    print("%s: %.0f%% of pixels from the scan, %.1f%% filled in" % (obj.name, 100 * hit.mean(), 100 * inside.mean()),
          flush=True)
    return color, relief


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=BLEND)
    scene = bpy.context.scene
    scene.frame_set(BAKE_FRAME)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 1
    before = {k: set(getattr(bpy.data, k)) for k in ("meshes", "materials", "images", "textures")}
    before_objects = set(bpy.data.objects.keys())
    scan = import_scan()
    parts = (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or list(TARGETS)
    out = os.environ.get("SCAN_OUT", TEX_DIR)
    for name in parts:
        obj = bpy.data.objects[name]
        stand_in = door_over_belly(obj) if name.startswith("Gear_Door_Main") else None
        images = bake_part(stand_in or obj, scan, TARGETS[name])
        if stand_in:
            bpy.data.objects.remove(stand_in)
        for img, kind in zip(images, ("color", "normal")):
            img.name = f"{name}_{kind}"
            path = os.path.join(out, f"{name}_{kind}.jpg")
            img.file_format = 'JPEG'
            img.save(filepath=path, quality=88)
            img.filepath = path if out != TEX_DIR else f"//textures/{name}_{kind}.jpg"
            img.source = 'FILE'
        print("baked", name, flush=True)
    for o in [o for o in bpy.data.objects if o.name not in before_objects]:  # the scan and its empties
        bpy.data.objects.remove(o)
    for kind, had in before.items():  # drop the scan's meshes, material and packed photos
        coll = getattr(bpy.data, kind)
        for block in [b for b in coll if b not in had and b.users == 0]:
            coll.remove(block)
        for block in [b for b in coll if b not in had and b.name.startswith("Image_")]:
            coll.remove(block)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND if out == TEX_DIR else os.path.join(out, "test.blend"))


if __name__ == "__main__":
    main()
