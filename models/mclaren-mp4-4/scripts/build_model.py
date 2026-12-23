"""
Build the McLaren MP4/4 (1988) from the published dimensions and the reference photos.

    python -c "exec(open('scripts/build_model.py').read())"     (with the `bpy` module)

Sources: Honda's spec sheet (wheelbase 2,875 mm, tracks 1,824 / 1,670 mm, 13 in wheels 11.75 /
16.3 in wide), Ultimatecarpage (length 4,394, width 2,134, height 940 mm), and outlines traced from
side and front photos calibrated by the wheelbase and front track (see the reference sheet).

Axes: X forward (nose at +X), Y to the car's left, Z up, metres; origin on the ground halfway
between the axles. Station `u` is the distance rearward from the front axle line: x = XF - u.

Writes mclaren_mp4_4.blend. Then run texture.py (livery bake), animate.py and export_web.py.
"""

import math
import os
import sys

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "scripts")
sys.path.insert(0, HERE)
import shapes  # noqa: E402
from shapes import box, curve, loft, new_object, superellipse, tube, wing  # noqa: E402

MODEL_DIR = os.path.dirname(HERE)

WHEELBASE = 2.875
XF, XR = WHEELBASE / 2, -WHEELBASE / 2
TRACK_F, TRACK_R = 1.824, 1.670
TYRE_F = dict(R=0.3125, W=0.32, rim=0.1651, rim_w=0.2985)   # 13 x 11.75 in
TYRE_R = dict(R=0.330, W=0.43, rim=0.1651, rim_w=0.414)     # 13 x 16.3 in


def X(u):
    return XF - u


# ---------------------------------------------------------------- materials

def mat(name, color, rough=0.5, metal=0.0, coat=0.0, alpha=1.0, emit=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.05
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        m.surface_render_method = 'BLENDED'
    return m


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


M = {}
TEX_DIR = os.path.join(MODEL_DIR, "textures")
FONT = "/usr/share/fonts/opentype/inter/Inter-Black.otf"


def tyre_lettering(material):
    """Gold GOODYEAR and EAGLE on the sidewalls, as one strip that wraps once round the tyre
    (U = angle, V = rim to tread; see tyre_uvs). 4096 x 400 keeps the letters in proportion."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = 4096, 400
    rubber, gold = (35, 35, 35), (196, 166, 104)
    im = Image.new("RGB", (W, H), rubber)
    font = ImageFont.truetype(FONT, 150)
    for word, centre, width in (("GOODYEAR", 0.25, 980), ("EAGLE", 0.75, 600)):
        bb = font.getbbox(word)
        txt = Image.new("L", (bb[2] + 40, bb[3] + 40), 0)
        ImageDraw.Draw(txt).text((20, 20), word, font=font, fill=255)
        txt = txt.crop(txt.getbbox()).resize((width, 92))   # wide, like the real sidewall type
        x0 = int(W * centre - width / 2)
        y0 = int(H * (1 - 0.70))                              # cap tops at 70% of the way to the tread
        im.paste(Image.new("RGB", txt.size, gold), (x0, y0), txt)
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, "tyre_lettering.png")
    im.save(path)
    tree = material.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=True)
    tree.links.new(tex.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])


def make_materials():
    M['white'] = mat("Paint_White", srgb('#f4f4f0'), 0.22, coat=0.6)
    M['red'] = mat("Paint_Red", srgb('#e63a24'), 0.3, coat=0.6)
    M['livery'] = mat("Livery", srgb('#f4f4f0'), 0.25, coat=0.6)  # gets the baked texture
    M['black'] = mat("Black_Satin", srgb('#1b1b1c'), 0.55)
    M['carbon'] = mat("Carbon", srgb('#242527'), 0.35, coat=0.4)
    M['tyre'] = mat("Tyre_Rubber", srgb('#232323'), 0.82)
    tyre_lettering(M['tyre'])
    M['rim'] = mat("Wheel_Black", srgb('#1a1a1a'), 0.45, metal=0.3)
    M['nut'] = mat("Steel_Bright", srgb('#c9ccd0'), 0.25, metal=1.0)
    M['steel'] = mat("Steel_Exhaust", srgb('#9a8f86'), 0.35, metal=1.0)
    M['alu'] = mat("Aluminium_Core", srgb('#b9bcc0'), 0.4, metal=1.0)
    M['mag'] = mat("Magnesium_Grey", srgb('#6f7378'), 0.55, metal=0.6)
    M['crackle'] = mat("Engine_Black_Crackle", srgb('#202122'), 0.7)
    M['disc'] = mat("Carbon_Brake", srgb('#2e2d2c'), 0.7)
    M['glass'] = mat("Windscreen_Smoked", srgb('#0d0f12'), 0.05, alpha=0.74)
    M['mirror'] = mat("Mirror_Glass", srgb('#d8dde2'), 0.02, metal=1.0)
    M['bladder'] = mat("Fuel_Cell_Rubber", srgb('#2b2a28'), 0.8)
    M['suede'] = mat("Suede_Black", srgb('#141414'), 0.95)
    M['seat'] = mat("Seat_Fabric", srgb('#5a5b5f'), 0.9)
    M['strap'] = mat("Harness_Webbing", srgb('#8b8d90'), 0.85)
    M['light'] = mat("Rain_Light", srgb('#c0201a'), 0.2)
    M['core'] = mat("Radiator_Core", srgb('#2c2d2f'), 0.5, metal=0.5)
    M['bronze'] = mat("Driveshaft_Bronze", srgb('#8a6a48'), 0.35, metal=0.9)
    M['inlet'] = mat("Inlet_Dark", srgb('#0c0c0c'), 0.9)


# ---------------------------------------------------------------- body

# Monocoque and nose: (u, half-width, bottom z, top z)
TUB = [
    (-0.82, 0.055, 0.100, 0.190),
    (-0.74, 0.078, 0.095, 0.240),
    (-0.55, 0.102, 0.095, 0.315),
    (-0.30, 0.122, 0.100, 0.395),
    (0.00, 0.160, 0.095, 0.470),
    (0.25, 0.205, 0.085, 0.540),
    (0.50, 0.265, 0.080, 0.600),
    (0.66, 0.290, 0.080, 0.625),
    (0.82, 0.305, 0.080, 0.610),
    (1.05, 0.310, 0.080, 0.585),
    (1.30, 0.305, 0.080, 0.575),
    (1.42, 0.290, 0.080, 0.560),
]
NOSE_SPLIT = 0.0   # the nose cone bolts to the front bulkhead here


def tub_shoulder(u):
    """How square the upper corners are: a flat-topped nose with crisp shoulders, sides that slope in
    beside the windscreen where the mirrors stand (photos 01 and 08), and a squarer tub behind."""
    return curve([(-0.82, 3.4), (-0.60, 3.4), (0.00, 4.0), (0.22, 2.1), (0.50, 1.75), (0.70, 1.70), (0.95, 4.6), (1.42, 4.6)], u)


def tub_ring(u, count=48):
    hw = curve([(s[0], s[1]) for s in TUB], u)
    zb = curve([(s[0], s[2]) for s in TUB], u)
    zt = curve([(s[0], s[3]) for s in TUB], u)
    return superellipse(X(u), hw, zb, zt, tub_shoulder(u), 6.0, count)


OPENING = (0.665, 1.34)   # the cockpit opening: from the dash, under the back of the windscreen, to the seat back


def opening_hw(u):
    return 0.185 + 0.050 * math.sin(math.pi / 2 * min(1.0, max(0.0, (u - OPENING[0]) / 0.18)))


def tub_top(u, y):
    """Height of the tub's upper surface at half-width y."""
    hw, zb, zt = (curve([(s[0], s[i]) for s in TUB], u) for i in (1, 2, 3))
    n = tub_shoulder(u)
    return (zb + zt) / 2 + (zt - zb) / 2 * max(0.0, 1 - (y / hw) ** n) ** (1 / n)


def stations(u0, u1, step):
    n = max(2, int(round((u1 - u0) / step)) + 1)
    return [u0 + (u1 - u0) * i / (n - 1) for i in range(n)]


def build_tub():
    # Nose cone, with a rounded tip
    bm = bmesh.new()
    us = stations(-0.82, NOSE_SPLIT, 0.03)
    rings = [tub_ring(u) for u in us]
    tip = Vector((X(-0.835), 0, 0.155))
    caps, vs = loft(bm, rings, cap_start=False)
    tv = bm.verts.new(tip)
    first = vs[0]
    for j in range(len(first)):
        bm.faces.new((tv, first[(j + 1) % len(first)], first[j]))
    nose = new_object("Body_Nose", bm, M['livery'])

    # Monocoque with the cockpit opening cut out
    bm = bmesh.new()
    us = stations(NOSE_SPLIT, 1.42, 0.03)
    loft(bm, [tub_ring(u) for u in us])
    tub = new_object("Body_Monocoque", bm, M['livery'])
    cutter_bm = bmesh.new()
    rings = []
    for u in stations(OPENING[0], OPENING[1], 0.04):
        # The opening goes down to just above the tub's floor, so the whole cockpit is hollow
        hw = opening_hw(u)
        rings.append([(X(u), -hw, 0.094), (X(u), hw, 0.094), (X(u), hw, 1.2), (X(u), -hw, 1.2)])
    loft(cutter_bm, rings)
    cutter = new_object("Cutter_Cockpit", cutter_bm, smooth=False)
    mod = tub.modifiers.new("cockpit", 'BOOLEAN')
    mod.object = cutter
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    bpy.context.view_layer.objects.active = tub
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter)

    # Cockpit interior liner (dark), so the opening doesn't show white inside
    bm = bmesh.new()
    rings = []
    for u in stations(OPENING[0] + 0.004, OPENING[1] - 0.004, 0.04):
        hw = opening_hw(u) - 0.006
        top = tub_top(u, hw) - 0.006
        rings.append([(X(u), -hw, top), (X(u), -hw, 0.10), (X(u), hw, 0.10), (X(u), hw, top)])
    loft(bm, rings, closed=False)
    for ring in (rings[0], rings[-1]):                # the bulkheads at each end
        (x, hw, top) = ring[3]
        ys = [hw * (-1 + k / 8) for k in range(17)]
        u = XF - x
        bm.faces.new([bm.verts.new(p) for p in [(x, y, tub_top(u, abs(y)) - 0.006) for y in ys] + [(x, hw, 0.10), (x, -hw, 0.10)]])
    new_object("Cockpit_Liner", bm, M['black'], smooth=False)
    return nose, tub


# Bodywork: one shell from the sidepod inlets to the end of the tail. Only the left half is
# described; it is mirrored, so both sides always match.
#
# Stations (u, w, h, R): half-width, height of the flat pod top, radius of the outer top edge.
POD = [
    (0.88, 0.622, 0.434, 0.050),
    (0.92, 0.652, 0.440, 0.048),
    (1.00, 0.682, 0.454, 0.044),
    (1.10, 0.695, 0.460, 0.040),
    (1.40, 0.698, 0.460, 0.040),
    (1.80, 0.698, 0.450, 0.040),
    (2.08, 0.695, 0.444, 0.040),
    (2.14, 0.672, 0.442, 0.040),
    (2.20, 0.616, 0.440, 0.040),
    (2.40, 0.415, 0.435, 0.036),
    (2.50, 0.336, 0.434, 0.032),
    (2.60, 0.296, 0.433, 0.030),
    (2.75, 0.281, 0.433, 0.030),
    (3.00, 0.279, 0.432, 0.030),
]
# Height the pod top sweeps up to where it meets the tub, ahead of the engine cover
POD_RISE = [(0.88, 0.075), (1.00, 0.105), (1.32, 0.105), (1.34, 0.100)]
# Engine cover sections: height at each y in COVER_Y. A narrow spine that falls in a hollow curve
# to the pod tops, then a flat tail deck with a raised centre over the oil cooler.
COVER_Y = (0.0, 0.06, 0.09, 0.12, 0.15, 0.21, 0.285)
COVER = [
    (1.34, (0.588, 0.588, 0.588, 0.587, 0.585, 0.578, 0.557)),
    (1.40, (0.622, 0.620, 0.612, 0.602, 0.592, 0.568, 0.525)),
    (1.48, (0.738, 0.732, 0.705, 0.655, 0.605, 0.545, 0.485)),
    (1.60, (0.735, 0.728, 0.708, 0.652, 0.575, 0.522, 0.468)),
    (1.80, (0.724, 0.714, 0.688, 0.620, 0.570, 0.518, 0.458)),
    (2.00, (0.703, 0.690, 0.658, 0.600, 0.568, 0.513, 0.450)),
    (2.20, (0.670, 0.655, 0.624, 0.593, 0.568, 0.507, 0.443)),
    (2.40, (0.620, 0.611, 0.599, 0.582, 0.562, 0.497, 0.437)),
    (2.60, (0.560, 0.551, 0.542, 0.528, 0.507, 0.446, 0.434)),
    (2.80, (0.492, 0.484, 0.472, 0.456, 0.442, 0.434, 0.433)),
    (3.00, (0.462, 0.461, 0.459, 0.452, 0.438, 0.433, 0.432)),
]
U_POD, U_COVER, U_TAIL = 0.88, 1.34, 3.00
Y_IN = 0.28                                       # the pods start here, just inside the tub side
SKIRT_TOP = 0.090
# Side outlet: (front edge, end of the visible radiator, end of the ramp, foot, depth)
SCOOP = (1.14, 1.31, 1.72, 0.125, 0.100)
# Nine louvres on each flank of the cover: first edge, pitch, width, and the y range they span
LOUVRES = (1.565, 0.074, 0.048, 0.094, 0.195)
RING_Y = (0, 0.018, 0.034, 0.054, 0.062, 0.070, 0.078, 0.086, 0.094, 0.102, 0.111, 0.121, 0.133, 0.146,
          0.161, 0.178, 0.195, 0.215, 0.236, 0.258, 0.28)
N_TOP, N_ARC, N_FLANK = 12, 6, 12


def pod_dims(u):
    return tuple(curve([(s[0], s[i]) for s in POD], u) for i in (1, 2, 3))


def scoop_depth(u):
    """How far the flank is set in: deep behind the front edge, then a ramp back out to flush."""
    a, b, c, _, deep = SCOOP
    if u < a or u >= c:
        return 0.0
    if u <= b:
        return 0.025 + (deep - 0.025) * (u - a) / (b - a)
    return deep * (1 - (u - b) / (c - b)) ** 1.6


def top_z(u, y):
    """Height of the upper surface at (u, y)."""
    w, h, _ = pod_dims(u)
    if u < U_COVER - 1e-6:
        rise = curve(POD_RISE, u)
        knots = [(Y_IN, h + rise), (0.305, h + 0.60 * rise), (0.335, h + 0.24 * rise), (0.375, h + 0.05 * rise),
                 (0.42, h), (0.80, h)]
    else:
        row = [curve([(s[0], s[1][i]) for s in COVER], u) for i in range(len(COVER_Y))]
        knots = list(zip(COVER_Y, row))
        edge = row[-1] - h
        knots += [(0.32, h + 0.40 * edge), (0.37, h + 0.06 * edge), (0.42, h), (0.80, h)]
    return curve(knots, y)


def diffuser_z(u):
    """Upper surface of the diffuser: kicks up early, then flattens."""
    return curve([(2.55, 0.062), (2.62, 0.082), (2.70, 0.120), (2.80, 0.152), (2.90, 0.174), (3.00, 0.190),
                  (3.10, 0.210), (3.22, 0.240)], u)


def body_foot(u):
    return SKIRT_TOP if u < 2.55 else max(SKIRT_TOP, diffuser_z(u) + 0.004)


def body_ring(u):
    """Left half of the section as (y, z), from the centreline out over the top and down the flank.
    Returns (points, number that belong to the engine cover)."""
    w, h, R = pod_dims(u)
    inner = min(Y_IN, 0.80 * (w - R))
    pts = [(y / Y_IN * inner, top_z(u, y / Y_IN * inner)) for y in RING_Y]
    for k in range(1, N_TOP + 1):
        y = inner + (w - R - inner) * k / N_TOP
        pts.append((y, top_z(u, y)))
    h = pts[-1][1]
    for k in range(1, N_ARC + 1):
        a = 0.5 * math.pi * (1 - k / N_ARC)
        pts.append((w - R + R * math.cos(a), h - R + R * math.sin(a)))
    foot = body_foot(u)
    d = scoop_depth(u)
    zt, zb = h - R - 0.004, max(SCOOP[3], foot + 0.02)
    pts.append((w, zt))
    for k in range(N_FLANK + 1):
        pts.append((w - d, zt - 0.002 + (zb + 0.002 - zt + 0.002) * k / N_FLANK))
    pts += [(w, zb), (w, foot)]
    return pts


J_COVER = len(RING_Y) - 1                          # last ring index that belongs to the cover
J_SCOOP = len(RING_Y) + N_TOP + N_ARC + 1          # first ring index on the scoop floor


def recess(bm, faces, depth, material):
    """Sink a patch of faces straight in, leaving walls round its edge."""
    n = Vector()
    for f in faces:
        n += f.normal
    n.normalize()
    out = bmesh.ops.extrude_face_region(bm, geom=faces)
    new = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace)]
    bmesh.ops.translate(bm, verts=[g for g in out["geom"] if isinstance(g, bmesh.types.BMVert)], vec=-n * depth)
    if faces[0].is_valid:
        bmesh.ops.delete(bm, geom=[f for f in faces if f.is_valid], context='FACES_ONLY')
    for f in new:
        f.material_index = material
        for e in f.edges:
            for g in e.link_faces:
                if g not in new and abs(g.normal.dot(n)) < 0.7 and g.calc_area() < 0.01:
                    g.material_index = material


def build_body_shell():
    a, b, c, _, _ = SCOOP
    u0, pitch, width, ya, yb = LOUVRES
    keep = [a - 0.0015, a, b, c, U_COVER, 1.425, 1.468]
    for k in range(9):
        keep += [u0 + pitch * k, u0 + pitch * k + width]
    us = sorted(keep + [u for u in stations(U_POD, U_TAIL, 0.02) if min(abs(u - k) for k in keep) > 0.008])
    bm = bmesh.new()
    grid = []
    for u in us:
        ring = body_ring(u)
        first = 0 if u >= U_COVER - 1e-6 else J_COVER
        grid.append([bm.verts.new((X(u), y, z)) if j >= first else None for j, (y, z) in enumerate(ring)])
    faces = {}
    for i in range(len(us) - 1):
        for j in range(len(grid[0]) - 1):
            q = (grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j])
            if None in q:
                continue
            um = (us[i] + us[i + 1]) / 2
            if a < um < b and J_SCOOP <= j < J_SCOOP + N_FLANK:
                continue                           # open: the radiator shows through here
            faces[i, j] = bm.faces.new(q)
    # Turn the inner edge of the pod top down to the tub, so there is no gap along the cockpit side
    lip = [(i, bm.verts.new((X(u), Y_IN - 0.006, min(tub_top(u, Y_IN), top_z(u, Y_IN)) - 0.015)))
           for i, u in enumerate(us) if u <= U_COVER + 1e-6]
    for (i, v), (k, w) in zip(lip[:-1], lip[1:]):
        faces[i, 'lip'] = bm.faces.new((v, grid[i][J_COVER], grid[k][J_COVER], w))
    bm.normal_update()
    if faces[len(us) - 2, 0].normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=list(faces.values()))
        bm.normal_update()

    # Louvres, and the two slots in the front of the roll-hoop fairing
    cuts = []
    ring_y = list(RING_Y)
    j0, j1 = ring_y.index(ya), ring_y.index(yb)
    for k in range(9):
        lo, hi = u0 + pitch * k, u0 + pitch * k + width
        cuts.append([faces[i, j] for i in range(len(us) - 1) if lo < (us[i] + us[i + 1]) / 2 < hi for j in range(j0, j1)])
    cuts.append([faces[i, 2] for i in range(len(us) - 1) if 1.425 < (us[i] + us[i + 1]) / 2 < 1.468])
    for patch in cuts:
        recess(bm, patch, 0.028, 1)

    # Front inlet: a thin rolled lip, then a dark duct back to the slanted radiator
    front = [v for v in grid[0] if v is not None]
    w, h, _ = pod_dims(U_POD)
    y0, y1, z0, z1 = Y_IN, w - 0.024, SKIRT_TOP + 0.004, h - 0.026
    foot = [bm.verts.new((X(U_POD), w + (Y_IN - w) * k / 6, SKIRT_TOP)) for k in range(1, 7)]
    front += foot
    def inset(v, f, x, slant=False):
        y = min(max(v.co.y, y0), y1)
        z = min(max(v.co.z, z0), z1)
        if v in foot:
            z = z0
        y, z = v.co.y + (y - v.co.y) * f, v.co.z + (z - v.co.z) * f
        return bm.verts.new((X(radiator_u(y) + 0.012) if slant else x, y, z))
    rows = [front]
    rows.append([inset(v, 0.35, X(U_POD) + 0.007) for v in front])
    rows.append([inset(v, 0.80, X(U_POD) + 0.006) for v in front])
    rows.append([inset(v, 1.0, X(U_POD) - 0.004) for v in front])
    rows.append([inset(v, 1.0, 0, True) for v in front])
    for r, (p, q) in enumerate(zip(rows[:-1], rows[1:])):
        for j in range(len(front) - 1):
            f = bm.faces.new((p[j], p[j + 1], q[j + 1], q[j]))
            floor = p[j] in foot or p[j + 1] in foot or front[j] in foot or front[j + 1] in foot
            f.material_index = 1 if r == 3 or floor else 0
    f = bm.faces.new(rows[-1])
    f.material_index = 1

    # Close the front of the cover down to the tub, and give the open tail a black inside
    i = us.index(U_COVER)
    low = [bm.verts.new((X(U_COVER), v.co.y, 0.42)) for v in grid[i][:J_COVER + 1]]
    for j in range(J_COVER):
        bm.faces.new((grid[i][j], grid[i][j + 1], low[j + 1], low[j]))
    lining = []
    for i in [i for i, u in enumerate(us) if u >= 2.56]:
        ring = [(v.co.y, v.co.z) for v in grid[i]]
        inside = []
        for j, (y, z) in enumerate(ring):
            p, q = ring[max(j - 1, 0)], ring[min(j + 1, len(ring) - 1)]
            ty, tz = (q[0] - p[0], q[1] - p[1]) if j else (1.0, 0.0)
            n = math.hypot(ty, tz) or 1
            inside.append(bm.verts.new((grid[i][j].co.x, max(0.0, y + 0.006 * tz / n), z - 0.006 * ty / n)))
        lining.append(inside)
    for p, q in zip(lining[:-1], lining[1:]):
        for j in range(len(p) - 1):
            bm.faces.new((p[j], p[j + 1], q[j + 1], q[j])).material_index = 1
    for j in range(len(lining[-1]) - 1):
        bm.faces.new((grid[-1][j], grid[-1][j + 1], lining[-1][j + 1], lining[-1][j]))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0003)
    bmesh.ops.mirror(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), axis='Y', merge_dist=0.0003,
                     matrix=Matrix.Identity(4))
    shell = new_object("Body_Cover_Shell", bm, [M['livery'], M['inlet']])
    shell.data.set_sharp_from_angle(angle=math.radians(38))
    build_cover_fasteners()
    return shell


def build_cover_fasteners():
    """The screws of the access panel ahead of each side outlet, and along the skirt."""
    bm = bmesh.new()
    for side in (1, -1):
        for (u, z) in ((0.972, 0.395), (1.122, 0.395), (0.972, 0.135), (0.955, 0.070), (1.45, 0.070), (1.95, 0.070)):
            w = pod_dims(u)[0] + 0.0005
            shapes.lathe(bm, [(0.0055, -0.002), (0.0055, 0.0012), (0.0, 0.0012), (0.0, -0.002)], (X(u), w * side, z), 'Y', 10)
    return new_object("Body_Cover_Fasteners", bm, M['nut'], smooth=False)


def build_roll_hoop():
    """The roll hoop behind the driver's head: a tall arch, upright in front and raked at the back."""
    path = [(0.066, 0.712), (0.064, 0.745), (0.060, 0.800), (0.054, 0.845)]
    path += [(0.054 * math.cos(a), 0.848 + 0.043 * math.sin(a)) for a in [math.pi * k / 14 for k in range(1, 14)]]
    path += [(-y, z) for (y, z) in ((0.054, 0.845), (0.060, 0.800), (0.064, 0.745), (0.066, 0.712))]
    bm = bmesh.new()
    rings = []
    for i, (y, z) in enumerate(path):
        p, q = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        ty, tz = q[0] - p[0], q[1] - p[1]
        n = math.hypot(ty, tz)
        ny, nz = tz / n, -ty / n                   # across the band, in the plane of the arch
        uf, ur = 1.480 + 0.10 * (z - 0.70), 1.650 - 0.58 * (z - 0.70)
        t, c = 0.011, 0.006
        rings.append([(X(uu), y + ny * k, z + nz * k) for (uu, k) in
                      ((uf, -t + c), (uf, t - c), (uf + c, t), (ur - c, t), (ur, t - c), (ur, -t + c), (ur - c, -t), (uf + c, -t))])
    loft(bm, rings)
    hoop = new_object("Body_Cover_Roll_Hoop", bm, M['livery'])
    hoop.data.set_sharp_from_angle(angle=math.radians(50))
    return hoop


def build_floor_and_diffuser():
    # Flat floor: a thin plate, with a deep black skirt standing flush under the sidepods
    bm = bmesh.new()
    pods = [(u, pod_dims(u)[0]) for u in stations(U_POD, 2.08, 0.04)]
    outline = [(0.05, 0.19), (0.86, 0.22)] + pods + [(2.30, 0.690), (2.52, 0.690), (2.56, 0.545), (2.60, 0.545)]
    top = [(X(u), w - 0.008, 0.062) for (u, w) in outline] + [(X(u), 0.008 - w, 0.062) for (u, w) in reversed(outline)]
    bot = [(x, y, 0.045) for (x, y, _) in top]
    loft(bm, [list(reversed(bot)), list(reversed(top))])
    for side in (1, -1):
        edge = [(U_POD, 0.29), (U_POD, 0.45)] + [(u, pod_dims(u)[0]) for u in stations(U_POD, 2.54, 0.02)]
        rows = []
        for (dz, inn) in ((0.045, 0.0), (SKIRT_TOP, 0.0), (SKIRT_TOP, 0.012), (0.050, 0.012)):
            rows.append([(X(u + (inn if k < 2 else 0)), (w - (inn if k >= 2 else 0)) * side, dz) for k, (u, w) in enumerate(edge)])
        rings = [[r[k] for r in rows] for k in range(len(edge))]
        loft(bm, rings)
    new_object("Body_Floor", bm, M['carbon'], smooth=False)

    # Diffuser: kicks up behind the floor and flattens out, with a lower channel under the gearbox
    bm = bmesh.new()
    hw, ch = 0.540, 0.085
    us = stations(2.55, 3.22, 0.03)
    low = lambda u: curve([(2.55, 0.050), (2.70, 0.056), (2.80, 0.090), (2.90, 0.122), (3.00, 0.146), (3.22, 0.168)], u)
    section = lambda u, t: ([(-hw, diffuser_z(u) + t), (-ch - 0.004, diffuser_z(u) + t), (-ch, low(u) + t),
                             (ch, low(u) + t), (ch + 0.004, diffuser_z(u) + t), (hw, diffuser_z(u) + t)])
    loft(bm, [[(X(u), y, z) for (y, z) in section(u, -0.010) + list(reversed(section(u, -0.001)))] for u in us])
    new_object("Body_Diffuser", bm, M['carbon'], smooth=False)
    # Tall side fences reaching almost to the ground, and a lower strake each side of the channel
    bm = bmesh.new()
    for side in (1, -1):
        for (y, zf, ue) in ((0.542, 0.085, 3.25), (0.325, 0.110, 3.12)):
            foot = [(2.62, 0.050), (ue - 0.02, zf), (ue, zf + 0.02), (ue, diffuser_z(min(ue, 3.22)) - 0.05)]
            head = [(u, diffuser_z(u) + (0.006 if y > 0.5 else -0.008)) for u in reversed(stations(2.62, ue - 0.05, 0.06))]
            prof = foot + head
            loft(bm, [[(X(u), (y - 0.003) * side, z) for (u, z) in prof], [(X(u), (y + 0.003) * side, z) for (u, z) in prof]])
        # small fence at the floor edge just ahead of the rear tyre
        prof = [(2.22, 0.062), (2.52, 0.062), (2.52, 0.175), (2.44, 0.150)]
        loft(bm, [[(X(u), 0.651 * side, z) for (u, z) in prof], [(X(u), 0.657 * side, z) for (u, z) in prof]])
    new_object("Body_Floor_Fences", bm, M['carbon'], smooth=False)


def build_front_wing():
    bm = bmesh.new()
    # Main plane runs under the nose; flaps either side of it
    wing(bm, X(-0.86), 0.085, 0.29, -0.745, 0.745, 3, 0.09, 0.05)
    for (a, b) in ((0.13, 0.745), (-0.745, -0.13)):
        wing(bm, X(-0.60), 0.140, 0.20, a, b, 22, 0.09, 0.07)
    objs = [new_object("Wing_Front", bm, M['white'])]
    # Endplates: a low leading edge rising to a tall back, white outside and black inside
    bm, inner = bmesh.new(), bmesh.new()
    prof = [(-0.88, 0.055), (-0.40, 0.055), (-0.40, 0.30), (-0.44, 0.315), (-0.83, 0.125), (-0.88, 0.105)]
    for side in (1, -1):
        y = 0.752 * side
        loft(bm, [[(X(u), y, z) for (u, z) in prof], [(X(u), y + 0.008 * side, z) for (u, z) in prof]])
        loft(inner, [[(X(u), y - 0.004 * side, z) for (u, z) in prof], [(X(u), y, z) for (u, z) in prof]])
    objs.append(new_object("Wing_Front_Endplates", bm, M['livery'], smooth=False))
    objs.append(new_object("Wing_Front_Endplates_Inner", inner, M['black'], smooth=False))
    return objs


def build_rear_wing():
    """Three elements between tall endplates, on twin plates standing on the gearbox."""
    objs = []
    bm = bmesh.new()
    wing(bm, X(2.99), 0.775, 0.345, -0.492, 0.492, 8, 0.12, 0.05)
    objs.append(new_object("Wing_Rear_Main", bm, M['red']))
    bm = bmesh.new()
    wing(bm, X(3.300), 0.836, 0.095, -0.492, 0.492, 27, 0.10, 0.05)      # narrow slat
    wing(bm, X(3.362), 0.878, 0.120, -0.492, 0.492, 42, 0.09, 0.05)      # top flap
    for y in (-0.004,):                                                    # link holding the slat and flap together
        box(bm, (X(3.345), y, 0.868), (0.05, 0.008, 0.05), Matrix.Rotation(math.radians(35), 3, 'Y'))
    objs.append(new_object("Wing_Rear_Flap", bm, M['white']))

    # Endplates: rounded top front corner, a foot that rises to the back, and a tongue bolted to the
    # diffuser. Red outside, black inside.
    r = 0.045
    prof = [(2.93 + r - r * math.cos(a), 0.96 - r + r * math.sin(a)) for a in [0.5 * math.pi * k / 6 for k in range(7)]]
    prof += [(3.455, 0.960), (3.455, 0.425), (3.265, 0.388), (3.235, 0.360), (3.214, 0.245), (3.205, 0.236), (3.180, 0.236),
             (3.171, 0.245), (3.150, 0.352), (3.120, 0.388), (2.975, 0.470), (2.93, 0.520)]
    outer, inner = bmesh.new(), bmesh.new()
    bolts = bmesh.new()
    for side in (1, -1):
        y = 0.498
        loft(outer, [[(X(u), (y + k) * side, z) for (u, z) in prof] for k in (0.0052, 0.006)])
        loft(inner, [[(X(u), (y - k) * side, z) for (u, z) in prof] for k in (0.004, -0.0050)])
        for (u, z) in ((3.10, 0.80), (3.22, 0.815), (3.335, 0.862), (3.385, 0.900), (3.41, 0.935), (3.193, 0.262), (3.193, 0.285)):
            shapes.lathe(bolts, [(0.005, 0.0), (0.005, 0.0015), (0.0, 0.0015), (0.0, 0.0)] if side > 0 else
                         [(0.005, 0.0), (0.005, -0.0015), (0.0, -0.0015), (0.0, 0.0)], (X(u), 0.504 * side, z), 'Y', 8)
    objs.append(new_object("Wing_Rear_Endplates", outer, M['livery'], smooth=False))
    objs.append(new_object("Wing_Rear_Endplates_Inner", inner, M['black'], smooth=False))
    objs.append(new_object("Wing_Rear_Bolts", bolts, M['black'], smooth=False))

    bm = bmesh.new()
    prof = [(3.055, 0.370), (3.300, 0.370), (3.285, 0.560), (3.255, 0.800), (3.075, 0.785), (3.055, 0.600)]
    for side in (1, -1):
        loft(bm, [[(X(u), (0.031 + k) * side, z) for (u, z) in prof] for k in (0.0, 0.007)])
        flange = [(3.300, 0.370), (3.285, 0.560), (3.255, 0.795), (3.249, 0.795), (3.279, 0.560), (3.294, 0.370)]
        loft(bm, [[(X(u), (0.031 + k) * side, z) for (u, z) in flange] for k in (-0.012, 0.0)])
    objs.append(new_object("Wing_Rear_Pillars", bm, M['black'], smooth=False))
    return objs


def tub_side(u, z):
    """Half-width of the tub at height z."""
    hw, zb, zt = (curve([(s[0], s[i]) for s in TUB], u) for i in (1, 2, 3))
    ys = [k * hw / 400 for k in range(401)]
    return max([y for y in ys if tub_top(u, y) >= z], default=0.0)


def build_mirrors_and_screen():
    """Small rounded mirrors on black swan-neck stalks. Position and size come from photos 01 and 13:
    centre 26 cm out and 57 cm up, 7.6 cm wide and 5 cm tall, rounded in front and flat behind."""
    shell, glass, stalk = bmesh.new(), bmesh.new(), bmesh.new()
    cu, cy, cz = 0.700, 0.262, 0.571                      # middle of the flat back face
    w, h = 0.038, 0.025
    # (distance ahead of the back face, width, bottom and top as fractions of the half size)
    SEC = [(0.000, 1.00, -1.00, 1.00), (0.012, 1.00, -1.00, 1.00), (0.024, 0.985, -0.99, 0.95), (0.036, 0.95, -0.96, 0.82),
           (0.046, 0.89, -0.90, 0.65), (0.054, 0.80, -0.80, 0.45), (0.060, 0.66, -0.66, 0.22), (0.064, 0.44, -0.48, 0.00),
           (0.0655, 0.20, -0.32, -0.14)]
    for side in (1, -1):
        turn = Matrix.Translation((X(cu), cy * side, cz)) @ Matrix.Rotation(math.radians(7 * side), 4, 'Z')
        def ring(d, fw, lo, hi):
            pts = shapes.superellipse(d, w * fw, h * lo, h * hi, 4.5, 4.5, 40)
            return [tuple(turn @ Vector((x, y, z))) for (x, y, z) in pts]
        rim = 0.94
        inner = [(0.006, rim - 0.01, -rim + 0.02, rim - 0.02), (0.0, rim, -rim + 0.01, rim - 0.01)]
        loft(shell, [ring(*r) for r in inner + SEC])
        loft(glass, [ring(d, rim - 0.012, -rim + 0.022, rim - 0.022) for d in (0.0035, 0.0062)])
        # screw in the inner end
        p = turn @ Vector((0.018, 0, 0))
        shapes.lathe(stalk, [(0.0035, 0.0), (0.0035, -0.0012 * side), (0.0, -0.0012 * side), (0.0, 0.0)],
                     (p.x, p.y - w * side, p.z), 'Y', 10)
        # Stalk: straight down from the housing, then a bend in to a small round foot on the tub side
        fu, fz = 0.690, 0.487
        fy = tub_side(fu, fz)
        path = [(0.676, cy, cz - h + 0.003), (0.676, cy, 0.536), (0.678, cy - 0.001, 0.522), (0.681, cy - 0.005, 0.510),
                (0.685, cy - 0.013, 0.499), (0.688, (cy + fy) / 2 - 0.004, 0.491), (fu, fy - 0.004, fz)]
        pts = [Vector((X(u), y * side, z)) for (u, y, z) in path]
        rings = []
        for i, c in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            e1 = t.cross(Vector((1, 0, 0))).normalized()
            e2 = t.cross(e1)
            rings.append([tuple(c + 0.0042 * (math.cos(a) * e1 + math.sin(a) * e2)) for a in [2 * math.pi * k / 12 for k in range(12)]])
        loft(stalk, rings)
        for (r, y0, y1) in ((0.011, -0.006, 0.0025), (0.0075, 0.0, 0.006)):
            shapes.lathe(stalk, [(r, y0 * side), (r, y1 * side), (0.0, y1 * side), (0.0, y0 * side)], (X(fu), fy * side, fz), 'Y', 18)
        shapes.lathe(stalk, [(0.007, -0.002), (0.007, 0.004), (0.0, 0.004), (0.0, -0.002)], (X(0.676), cy * side, cz - h - 0.001), 'Z', 14)
    ob = new_object("Body_Mirrors", shell, M['red'])
    ob.data.set_sharp_from_angle(angle=math.radians(45))
    new_object("Body_Mirror_Glass", glass, M['mirror'], smooth=False)
    ob = new_object("Body_Mirror_Stalks", stalk, M['black'])
    ob.data.set_sharp_from_angle(angle=math.radians(45))
    build_windscreen()


# Windscreen: half-width of its foot along the car, and the height of its crown (photos 01, 08, 22 and 31)
SCREEN_FOOT = [(0.195, 0.000), (0.202, 0.030), (0.215, 0.050), (0.240, 0.073), (0.280, 0.097), (0.320, 0.114), (0.400, 0.138),
               (0.480, 0.158), (0.560, 0.174), (0.660, 0.194)]
SCREEN_CROWN = [(0.195, 0.527), (0.240, 0.545), (0.320, 0.574), (0.400, 0.602), (0.480, 0.627), (0.540, 0.647), (0.575, 0.664), (0.600, 0.688)]
SCREEN_BAND = 0.032       # width of the black band that holds it down


def build_windscreen():
    """A dark smoked bubble from a point far up the nose, widening to the dash and ending in a tall
    hoop ahead of the steering wheel. A black band with rivets holds its foot to the tub."""
    rows, cols = 26, 28
    bm = bmesh.new()
    rings = []
    for k in range(rows + 1):
        s = (k / rows) ** 1.3
        u0 = 0.1955 + (0.600 - 0.1955) * s
        ring = []
        for i in range(cols + 1):
            t = -math.cos(math.pi * i / cols)
            u = u0 + 0.060 * s ** 3 * t ** 4                 # the back edge sweeps rearward at the sides
            foot_u = u0 + 0.060 * s ** 3
            hw = curve(SCREEN_FOOT, foot_u)
            y = hw * t
            foot = tub_top(foot_u, hw) - 0.002
            arch = max(0.0, 1 - abs(t) ** 2.2) ** 0.5
            z = foot + (curve(SCREEN_CROWN, u0) - foot) * arch
            ring.append((X(u), y, max(z, tub_top(u, abs(y)) + (0.002 if abs(t) < 0.999 else -0.002))))
        rings.append(ring)
    loft(bm, rings, closed=False)
    new_object("Body_Windscreen", bm, M['glass'])

    # Band: a strip lying on the tub, outside and just inside the foot, with a rivet every 4 cm
    foot = [(curve([(p[0], p[1]) for p in SCREEN_FOOT], u), u) for u in
            [0.1955 + (0.655 - 0.1955) * (k / 60) ** 1.8 for k in range(61)]]
    line = [Vector((u, -y)) for (y, u) in reversed(foot)] + [Vector((u, y)) for (y, u) in foot[1:]]
    bm = bmesh.new()
    rings, rivets, run = [], [], 0.0
    for i, p in enumerate(line):
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        out = Vector((-d.y, d.x))
        if out.x * (p.x - 0.60) + out.y * p.y < 0:
            out = -out
        ring = []
        for (k, lift) in ((-0.55, -0.004), (-0.55, 0.004), (0.45, 0.003), (0.45, -0.004)):
            q = p + out * (SCREEN_BAND * k)
            ring.append((X(q.x), q.y, tub_top(q.x, abs(q.y)) + lift))
        rings.append(ring)
        if i:
            run += (p - line[i - 1]).length
        if run >= 0.042 * (len(rivets) + 0.5):
            q = p + out * (SCREEN_BAND * 0.10)
            rivets.append((X(q.x), q.y, tub_top(q.x, abs(q.y)) + 0.0030))
    loft(bm, rings)
    ob = new_object("Body_Windscreen_Band", bm, M['black'])
    ob.data.set_sharp_from_angle(angle=math.radians(40))
    bm = bmesh.new()
    for c in rivets:
        shapes.lathe(bm, [(0.0036, 0.0), (0.0030, 0.0012), (0.0016, 0.0020), (0.0, 0.0022), (0.0, 0.0)], c, 'Z', 10)
    new_object("Body_Windscreen_Rivets", bm, M['nut'])


# ---------------------------------------------------------------- wheels and suspension

def tyre_profile(R, W, rim):
    """Closed (radius, width) outline of a slick: flat tread, tight shoulders, and a sidewall that
    bulges out past the tread width and tucks back in to the rim flange."""
    sh = 0.032                       # shoulder radius
    tw = W / 2 - 0.008               # half-width at the tread edge
    bulge = 0.016
    side = []                        # one sidewall, from the bead up to the shoulder (r, w)
    n = 14
    for i in range(n + 1):
        f = i / n
        r = rim + 0.004 + f * (R - sh - rim - 0.004)
        w = tw - 0.022 * (1 - f) ** 3 + bulge * math.sin(math.pi * min(1.0, f * 1.15)) ** 1.5
        side.append((r, w))
    shoulder = []
    for k in range(1, 7):
        a = 0.5 * math.pi * k / 6
        shoulder.append((R - sh + sh * math.sin(a), tw - sh + sh * math.cos(a) + 0.0))
    tread = [(R, tw - sh - 0.01), (R, -(tw - sh - 0.01))]
    right = side + shoulder                      # +w side, bead to crown
    left = [(r, -w) for (r, w) in reversed(right)]
    rim_in = [(rim, -(tw - 0.03)), (rim, tw - 0.03)]
    return rim_in + right + tread + left


def tyre_uvs(bm, c, rim, R):
    """Polar UVs for the sidewall lettering: U runs round the tyre (read clockwise from outside on
    both walls), V from the rim (0) to the tread (1). textures/tyre_lettering.png wraps round once."""
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal if f.normal.length > 0 else Vector((0, 1, 0))
        wall = math.copysign(1, (f.calc_center_median().y - c[1]) or 1)
        us = []
        for lp in f.loops:
            p = lp.vert.co
            a = math.atan2(p.z - c[2], p.x - c[0]) / (2 * math.pi)
            us.append((a if wall > 0 else -a) % 1.0)
        if max(us) - min(us) > 0.5:
            us = [x + 1.0 if x < 0.5 else x for x in us]
        for lp, x in zip(f.loops, us):
            r = math.hypot(lp.vert.co.x - c[0], lp.vert.co.z - c[2])
            v = (r - rim) / (R - rim)
            if abs(n.y) < 0.35:          # tread and shoulders: plain rubber row at the top of the map
                v = 0.995
            lp[uv].uv = (x, min(0.995, max(0.0, v)))


def build_wheel(name, c, t, side):
    """A wheel at centre c. Returns its objects (tyre, rim, nut, disc)."""
    objs = []
    bm = bmesh.new()
    prof = tyre_profile(t['R'], t['W'], t['rim'])
    # resample sidewall to closed loop ordering for lathe: profile goes inner->outer->inner
    shapes.lathe(bm, prof, c, 'Y', 96)
    tyre_uvs(bm, c, t['rim'], t['R'])
    objs.append(new_object(f"Wheel_{name}_Tyre", bm, M['tyre']))

    bm = bmesh.new()
    hw = t['rim_w'] / 2
    rim = t['rim']
    # Deep-dish rim: barrel, a rolled outer flange, a dish stepping in to six broad spokes and the hub
    face = side * hw                       # outer flange plane, relative to the hub centre
    dish = side * (hw - 0.075)             # where the spokes meet the dish
    shapes.lathe(bm, [(rim - 0.010, -hw), (rim, -hw), (rim, hw - 0.01), (rim + 0.012, hw - 0.004),
                      (rim + 0.012, hw), (rim - 0.004, hw), (rim - 0.010, hw - 0.02)]
                 if side > 0 else
                 [(rim - 0.010, hw), (rim - 0.010, -(hw - 0.02)), (rim - 0.004, -hw), (rim + 0.012, -hw),
                  (rim + 0.012, -(hw - 0.004)), (rim, -(hw - 0.01)), (rim, hw)], c, 'Y', 64)
    shapes.lathe(bm, [(rim - 0.010, face - side * 0.02), (rim - 0.030, dish + side * 0.004),
                      (rim - 0.034, dish - side * 0.004), (rim - 0.014, face - side * 0.028)], c, 'Y', 64)
    cv = Vector(c)
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        d = Vector((math.cos(a), 0, math.sin(a)))
        rot = Matrix.Rotation(-a, 3, 'Y')
        mid = cv + Vector((0, dish - side * 0.010, 0)) + d * ((rim - 0.03 + 0.05) / 2)
        box(bm, mid, (rim - 0.03 - 0.05, 0.018, 0.058), rot)
    shapes.lathe(bm, [(0.060, dish - side * 0.035), (0.060, dish + side * 0.005), (0.035, dish + side * 0.02),
                      (0.0, dish + side * 0.02), (0.0, dish - side * 0.035)], c, 'Y', 32)
    objs.append(new_object(f"Wheel_{name}_Rim", bm, M['rim']))
    face_y = c[1] + dish + side * 0.02

    bm = bmesh.new()
    shapes.lathe(bm, [(0.024, 0.0), (0.024, 0.032), (0.0, 0.032), (0.0, 0.0)],
                 (c[0], face_y, c[2]), 'Y', 6)
    if side < 0:
        for v in bm.verts:
            v.co.y = face_y - (v.co.y - face_y)
    objs.append(new_object(f"Wheel_{name}_Nut", bm, M['nut'], smooth=False))

    bm = bmesh.new()
    dy = -side * 0.06
    shapes.lathe(bm, [(0.135, -0.016), (0.135, 0.016), (0.06, 0.016), (0.06, -0.016)],
                 (c[0], c[1] + dy, c[2]), 'Y', 40)
    for k in (-1, 1):   # two calipers per wheel
        a = math.radians(90 + 45 * k) if name.startswith("Front") else math.radians(90 + 50 * k)
        box(bm, (c[0] + 0.12 * math.cos(a) * (1 if name.startswith("Front") else -1), c[1] + dy, c[2] + 0.12 * math.sin(a)),
            (0.07, 0.06, 0.04))
    objs.append(new_object(f"Brake_{name}", bm, M['disc'], smooth=False))
    return objs


def build_suspension():
    bm = bmesh.new()
    for s in (1, -1):
        y = lambda v: v * s  # noqa: E731
        xf = XF
        # Front: wishbones to the tub, pullrod to the lower front of the tub, track rod
        tube(bm, (xf, y(0.80), 0.425), (xf + 0.20, y(0.18), 0.40), 0.024, 10, 0.32)
        tube(bm, (xf, y(0.80), 0.425), (xf - 0.26, y(0.19), 0.38), 0.024, 10, 0.32)
        tube(bm, (xf, y(0.81), 0.185), (xf + 0.26, y(0.15), 0.14), 0.024, 10, 0.32)
        tube(bm, (xf, y(0.81), 0.185), (xf - 0.30, y(0.17), 0.12), 0.024, 10, 0.32)
        tube(bm, (xf - 0.02, y(0.77), 0.41), (xf - 0.06, y(0.19), 0.14), 0.016, 10, 0.75)
        tube(bm, (xf - 0.09, y(0.79), 0.30), (xf - 0.08, y(0.17), 0.31), 0.012)
        # Rear: wishbones to the gearbox, pushrod up to the rocker, driveshaft
        xr = XR
        tube(bm, (xr, y(0.66), 0.45), (xr + 0.28, y(0.14), 0.37), 0.024, 10, 0.32)
        tube(bm, (xr, y(0.66), 0.45), (xr - 0.10, y(0.12), 0.37), 0.024, 10, 0.32)
        tube(bm, (xr, y(0.68), 0.185), (xr + 0.36, y(0.15), 0.185), 0.024, 10, 0.32)
        tube(bm, (xr, y(0.68), 0.185), (xr - 0.12, y(0.10), 0.225), 0.024, 10, 0.32)
        tube(bm, (xr + 0.02, y(0.65), 0.20), (xr + 0.06, y(0.17), 0.385), 0.016, 10, 0.75)
        tube(bm, (xr - 0.10, y(0.66), 0.31), (xr - 0.12, y(0.10), 0.31), 0.012)
    new_object("Suspension_Links", bm, M['black'])
    bm = bmesh.new()
    for s in (1, -1):
        for (xc, yc, zc) in ((XF, 0.80, 0.3125), (XR, 0.70, 0.33)):
            box(bm, (xc, yc * s, zc), (0.08, 0.05, 0.24))   # tucked inside the rim barrel
    new_object("Suspension_Uprights", bm, M['black'], smooth=False)
    bm = bmesh.new()
    for s in (1, -1):
        tube(bm, (XR, 0.66 * s, 0.33), (XR, 0.16 * s, 0.30), 0.022, 10)
    new_object("Suspension_Driveshafts", bm, M['bronze'])


# ---------------------------------------------------------------- power unit and inside

def slatted_core(bm, center, length, height, depth, lean_deg, side, pitch=0.012):
    """A heat-exchanger core: a frame with thin fins, leaning outward by lean_deg."""
    rot = Matrix.Rotation(math.radians(lean_deg * side), 3, 'X')
    cx, cy, cz = center
    box(bm, center, (length, depth * 0.35, height), rot)              # tube block behind the fins
    for k in range(int(length / pitch)):
        x = cx - length / 2 + (k + 0.5) * pitch
        box(bm, (x, cy, cz), (0.002, depth, height * 0.96), rot)      # fins
    for dz in (-height / 2, height / 2):                              # header tanks
        off = rot @ Vector((0, 0, dz))
        box(bm, (cx, cy + off.y, cz + off.z), (length + 0.02, depth + 0.01, 0.025), rot)


def build_engine():
    xe0, xe1 = X(1.64), X(2.20)          # front and back of the V6
    xc = (xe0 + xe1) / 2
    L = xe0 - xe1
    bm = bmesh.new()
    box(bm, (xc, 0, 0.17), (L, 0.24, 0.16))                       # crankcase, dry sump
    box(bm, (xe0 + 0.02, 0, 0.25), (0.04, 0.30, 0.26))            # front cover
    for s in (1, -1):
        rot = Matrix.Rotation(math.radians(40 * s), 3, 'X')
        off = rot @ Vector((0, 0, 0.10))
        box(bm, (xc, off.y, 0.25 + off.z), (L * 0.96, 0.14, 0.17), rot)  # cylinder bank
    new_object("Engine_Block", bm, M['mag'], smooth=False)

    bm = bmesh.new()
    for s in (1, -1):
        rot = Matrix.Rotation(math.radians(40 * s), 3, 'X')
        off = rot @ Vector((0, 0, 0.20))
        box(bm, (xc, off.y, 0.25 + off.z), (L * 0.92, 0.15, 0.045), rot)  # cam covers
        for k in range(3):                                                   # ribs over each pair of cylinders
            xk = xe0 - 0.08 - k * 0.19
            off2 = rot @ Vector((0, 0, 0.228))
            box(bm, (xk, off2.y, 0.25 + off2.z), (0.11, 0.12, 0.012), rot)
    # Inlet plenum: the big log along the top of the vee, with six runners into the heads
    shapes.lathe(bm, [(0.072, -L / 2 - 0.02), (0.072, L / 2), (0.0, L / 2), (0.0, -L / 2 - 0.02)], (xc - 0.01, 0, 0.52), 'X', 24)
    for k in range(3):
        xk = xe0 - 0.08 - k * 0.19
        for s in (1, -1):
            tube(bm, (xk, 0.03 * s, 0.48), (xk, 0.10 * s, 0.39), 0.026, 10)
    new_object("Engine_Covers_Plenum", bm, M['crackle'])

    bm = bmesh.new()
    shapes.lathe(bm, [(0.055, 0.0), (0.055, 0.11), (0.0, 0.11), (0.0, 0.0)], (xe0 - 0.02, 0, 0.52), 'X', 24)  # throttle body
    for s in (1, -1):    # fuel rails and injectors
        tube(bm, (xe0 - 0.03, 0.115 * s, 0.455), (xe1 + 0.03, 0.115 * s, 0.455), 0.007)
        for k in range(3):
            xk = xe0 - 0.08 - k * 0.19
            tube(bm, (xk, 0.115 * s, 0.455), (xk, 0.10 * s, 0.415), 0.009)
    new_object("Engine_Throttle", bm, M['alu'])

    # Turbochargers sit low beside the front of the engine, outboard of the exhausts
    bm = bmesh.new()
    steel = bmesh.new()
    soot = bmesh.new()
    for s in (1, -1):
        tc = Vector((X(1.78), 0.31 * s, 0.17))
        shapes.lathe(bm, [(0.085, -0.04), (0.085, 0.04), (0.028, 0.04), (0.028, -0.04)], tuple(tc), 'X', 28)   # compressor
        shapes.lathe(bm, [(0.068, 0.04), (0.068, 0.10), (0.028, 0.10), (0.028, 0.04)], tuple(tc), 'X', 28)    # turbine
        shapes.lathe(bm, [(0.03, 0.10), (0.03, 0.16), (0.0, 0.16), (0.0, 0.10)], tuple(tc), 'X', 12)
        for k in range(3):     # three primaries per bank, down from the head to the turbine
            xk = xe0 - 0.08 - k * 0.19
            mid = Vector((xk, 0.25 * s, 0.24))
            tube(steel, (xk, 0.19 * s, 0.30), mid, 0.021)
            tube(steel, mid, tc + Vector((-0.07, -0.02 * s, 0.03)), 0.021)
        bend = Vector((X(2.45), 0.215 * s, 0.255))                                          # tailpipe, open at the end
        end = Vector((X(2.93), 0.195 * s, 0.290))
        tube(steel, tc + Vector((-0.12, 0, 0)), bend, 0.034, 16)
        tube(steel, bend, end, 0.034, 16)
        tube(soot, end - (end - bend).normalized() * 0.01, end + (end - bend).normalized() * 0.001, 0.030, 16)
        tube(steel, tc + Vector((0.05, 0.04 * s, 0.05)), (X(1.60), 0.40 * s, 0.27), 0.034)  # to the intercooler
        tube(steel, (X(1.52), 0.34 * s, 0.375), (xe0 - 0.05, 0.05 * s, 0.53), 0.034)          # intercooler to plenum
    new_object("Turbo_Housings", bm, M['alu'])
    new_object("Turbo_Pipes", steel, M['steel'])
    new_object("Turbo_Pipe_Ends", soot, M['inlet'])


def radiator_u(y):
    """The water radiator stands at a slant: its outer end is just inside the inlet, its inner end further back."""
    return 0.935 + (0.60 - y) * 1.05


def ribbed_panel(bm, p, q, z0, z1, thick, side, pitch=0.0085, proud=0.004):
    """An upright heat-exchanger face from p to q (u, y) with fine horizontal ribs. Seen from
    the ribbed side, p is on the right for the left half of the car."""
    a, b = Vector((X(p[0]), p[1], 0)), Vector((X(q[0]), q[1], 0))
    n = (b - a).cross(Vector((0, 0, 1))).normalized()
    def slab(k0, k1, za, zb):
        ring = lambda z: [tuple(Vector((v.x, v.y * side, z))) for v in (a + n * k0, b + n * k0, b + n * k1, a + n * k1)]
        loft(bm, [ring(za), ring(zb)])
    slab(0.0, -thick, z0, z1)
    for k in range(int((z1 - z0) / pitch)):
        z = z0 + (k + 0.5) * pitch
        slab(0.0, proud, z - 0.0018, z + 0.0018)


def build_cooling():
    bm_ic, bm_rad, bm_side = bmesh.new(), bmesh.new(), bmesh.new()
    a, b, _, foot, deep = SCOOP
    for s in (1, -1):
        slatted_core(bm_ic, (X(1.50), 0.42 * s, 0.265), 0.36, 0.24, 0.08, 32, s, 0.010)   # intercooler
        # water radiator across the inlet, and the ribbed outlet face behind the side opening
        ribbed_panel(bm_rad, (radiator_u(0.335), 0.335), (radiator_u(0.590), 0.590), 0.120, 0.400, 0.045, s)
        w = pod_dims(a)[0]
        ribbed_panel(bm_side, (a - 0.004, w - 0.030), (b + 0.006, w - deep - 0.006), foot - 0.006, 0.420, 0.030, s)
    new_object("Cooling_Intercooler", bm_ic, M['alu'], smooth=False)
    new_object("Cooling_Radiator", bm_rad, M['core'], smooth=False)
    new_object("Cooling_Radiator_Outlet", bm_side, M['core'], smooth=False)


def build_fuel_and_gearbox():
    bm = bmesh.new()
    loft(bm, [[(X(1.44 + 0.16 * sx), y, z) for (sx, y) in ((0, -hw), (0, hw), (1, hw), (1, -hw))]
              for (hw, z) in ((0.24, 0.11), (0.24, 0.40), (0.15, 0.53))])
    new_object("Fuel_Cell", bm, M['bladder'], smooth=False)

    # Cast magnesium casing: rounded sections tapering to the back, flanges, ribs, bosses and bolts
    bm = bmesh.new()
    SEC = [(2.22, 0.160, 0.100, 0.395), (2.40, 0.150, 0.105, 0.398), (2.48, 0.125, 0.120, 0.400), (2.72, 0.112, 0.145, 0.402),
           (2.95, 0.100, 0.172, 0.398), (3.06, 0.090, 0.180, 0.378), (3.12, 0.062, 0.200, 0.345)]
    sec = lambda u: [curve([(s[0], s[i]) for s in SEC], u) for i in (1, 2, 3)]
    loft(bm, [shapes.superellipse(X(u), *sec(u), 3.2, 3.6, 36) for u in stations(2.22, 3.12, 0.05)])
    casing = new_object("Gearbox_Casing", bm, M['mag'])
    casing.data.set_sharp_from_angle(angle=math.radians(40))
    bm = bmesh.new()
    for u in (2.46, 2.74, 2.98):                        # joint flanges, with bolts all round
        hw, z0, z1 = sec(u)
        loft(bm, [shapes.superellipse(X(u + d), hw + 0.010, z0 - 0.008, z1 + 0.006, 3.2, 3.6, 36) for d in (-0.007, 0.007)])
        for (x, y, z) in shapes.superellipse(X(u), hw + 0.004, z0 - 0.002, z1, 3.2, 3.6, 14):
            shapes.lathe(bm, [(0.007, -0.016), (0.007, 0.016), (0.0, 0.016), (0.0, -0.016)], (x, y, z), 'X', 6)
    for s in (1, -1):
        for k in range(4):                               # stiffening ribs between the flanges
            z = 0.20 + 0.05 * k
            for (ua, ub) in ((2.49, 2.72), (2.76, 2.96)):
                hw = min(sec(ua)[0], sec(ub)[0])
                box(bm, (X((ua + ub) / 2), (hw + 0.001) * s, z), (ub - ua, 0.012, 0.008))
        shapes.lathe(bm, [(0.078, 0.0), (0.078, 0.020 * s), (0.055, 0.045 * s), (0.034, 0.055 * s), (0.0, 0.055 * s), (0.0, 0.0)],
                     (XR, 0.098 * s, 0.300), 'Y', 28)    # output housings
        for k in range(8):
            t = 2 * math.pi * k / 8
            shapes.lathe(bm, [(0.006, 0.0), (0.006, 0.026 * s), (0.0, 0.026 * s), (0.0, 0.0)],
                         (XR + 0.068 * math.cos(t), 0.098 * s, 0.300 + 0.068 * math.sin(t)), 'Y', 6)
    # selector housing and pump on the back cover, offset to the car's right as in the photos
    shapes.lathe(bm, [(0.018, -0.045), (0.032, -0.035), (0.034, 0.02), (0.030, 0.035), (0.0, 0.035), (0.0, -0.045)], (X(3.10), -0.095, 0.300), 'X', 20)
    shapes.lathe(bm, [(0.030, -0.09), (0.030, 0.05), (0.0, 0.05), (0.0, -0.09)], (X(3.06), -0.085, 0.215), 'X', 18)
    box(bm, (X(3.13), -0.060, 0.262), (0.05, 0.10, 0.10))
    tube(bm, (X(3.00), -0.105, 0.335), (X(2.70), -0.150, 0.345), 0.009, 8)      # gear linkage
    detail = new_object("Gearbox_Details", bm, M['mag'])
    detail.data.set_sharp_from_angle(angle=math.radians(35))

    # Slotted jacking bracket behind the gearbox: two black plates with hooked ends
    bm = bmesh.new()
    prof = [(3.06, 0.400), (3.295, 0.400), (3.340, 0.345), (3.425, 0.262), (3.440, 0.232), (3.415, 0.222), (3.372, 0.246),
            (3.402, 0.158), (3.380, 0.150), (3.340, 0.232), (3.328, 0.158), (3.304, 0.152), (3.286, 0.225), (3.10, 0.205)]
    for s in (1, -1):
        loft(bm, [[(X(u), (0.038 + k) * s, z) for (u, z) in prof] for k in (0.0, 0.006)])
    for (u, z) in ((3.405, 0.243), (3.30, 0.375), (3.31, 0.262), (3.16, 0.235)):
        tube(bm, (X(u), -0.052, z), (X(u), 0.052, z), 0.007, 10)
    new_object("Gearbox_Bracket", bm, M['black'], smooth=False)

    # Oil cooler across the tail, under the raised centre of the deck
    bm = bmesh.new()
    box(bm, (X(2.955), 0, 0.424), (0.05, 0.232, 0.044))
    for k in range(6):
        box(bm, (X(2.984), 0, 0.406 + 0.0072 * k), (0.012, 0.228, 0.0025))
    new_object("Cooling_Oil_Cooler", bm, M['core'], smooth=False)

    # Round rain light on the back of the wing supports
    bm = bmesh.new()
    shapes.lathe(bm, [(0.034, -0.012), (0.034, 0.010), (0.026, 0.014), (0.0, 0.014), (0.0, -0.012)], (X(3.350), 0, 0.425), 'X', 24)
    for v in bm.verts:                                  # the lens faces backwards
        v.co.x = 2 * X(3.350) - v.co.x
    new_object("Gearbox_Rain_Light", bm, M['light'])
    bm = bmesh.new()
    shapes.lathe(bm, [(0.039, 0.0), (0.039, 0.022), (0.0, 0.022), (0.0, 0.0)], (X(3.340), 0, 0.425), 'X', 24)
    box(bm, (X(3.315), 0, 0.425), (0.05, 0.060, 0.030))
    new_object("Gearbox_Light_Mount", bm, M['black'], smooth=False)


def build_cockpit():
    bm = bmesh.new()
    # Reclined seat: a shell from under the thighs, low along the floor and up the back to the
    # fuel cell, with raised sides that hold the driver
    LINE = [(0.86, 0.150), (0.95, 0.128), (1.05, 0.118), (1.14, 0.130), (1.21, 0.180), (1.265, 0.265), (1.300, 0.360), (1.318, 0.450)]
    SIDE = [(0.86, 0.035), (1.05, 0.085), (1.21, 0.080), (1.318, 0.035)]
    rings = []
    for u in stations(0.86, 1.318, 0.02):
        z, up = curve(LINE, u), curve(SIDE, u)
        rings.append([(X(u - up * 0.35 * abs(t) ** 6), 0.195 * t, z + up * abs(t) ** 4) for t in [-1 + k / 10 for k in range(21)]])
    loft(bm, rings, closed=False)
    new_object("Cockpit_Seat", bm, M['seat'])
    # Harness: two shoulder straps down the back, two lap straps, meeting at a round buckle
    bm = bmesh.new()
    def strap(points, w):
        rows = []
        for i, p in enumerate(points):
            d = (Vector(points[min(i + 1, len(points) - 1)]) - Vector(points[max(i - 1, 0)])).normalized()
            flat = d.cross(Vector((0.55, 0, 0.83))).normalized() * w / 2
            rows.append([tuple(Vector(p) - flat), tuple(Vector(p) + flat)])
        loft(bm, rows, closed=False)
    for side in (1, -1):
        strap([(X(u), side * y, curve(LINE, u) + 0.012) for (u, y) in
               ((1.316, 0.085), (1.300, 0.082), (1.270, 0.075), (1.225, 0.062), (1.170, 0.040), (1.115, 0.018))], 0.045)
        strap([(X(u), side * y, z) for (u, y, z) in ((1.19, 0.185, 0.245), (1.15, 0.130, 0.165), (1.115, 0.030, 0.133))], 0.040)
    new_object("Cockpit_Harness", bm, M['strap'], smooth=False)
    bm = bmesh.new()
    shapes.lathe(bm, [(0.030, 0.0), (0.030, 0.012), (0.026, 0.016), (0.0, 0.016), (0.0, 0.0)], (X(1.110), 0, 0.131), 'Z', 24)
    new_object("Cockpit_Harness_Buckle", bm, M['nut'])
    # Steering wheel: rim, column, dash panel
    bm = bmesh.new()
    c = Vector((X(0.73), 0, 0.535))
    tilt = Matrix.Rotation(math.radians(-62), 3, 'Y')
    ring = []
    n, R, r = 32, 0.135, 0.017
    for i in range(n):
        a = 2 * math.pi * i / n
        ring.append(c + tilt @ Vector((0, R * math.cos(a), R * math.sin(a) * 0.82)))
    for i in range(n):
        tube(bm, ring[i], ring[(i + 1) % n], r, 8)
    # Three flat spokes: one to each side and one down (photo 23)
    ahead = tilt @ Vector((1, 0, 0))
    for a, w in ((8, 0.034), (172, 0.034), (270, 0.030)):
        a = math.radians(a)
        d = tilt @ Vector((0, math.cos(a), math.sin(a) * 0.82))
        across = d.normalized().cross(ahead).normalized() * w / 2
        thick = ahead * 0.003
        loft(bm, [[tuple(c + d * r + across * k * f + thick * t) for (k, t) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                  for (r, f) in ((0.0, 1.5), (0.045, 1.25), (0.132, 0.8))])
    new_object("Cockpit_Steering_Wheel", bm, M['suede'])
    bm = bmesh.new()
    tube(bm, c, (X(0.40), 0, 0.42), 0.015)
    # Dash panel, leaning forward, its upper edge just under the skin of the tub
    ys = [0.19 * (-1 + k / 8) for k in range(17)]
    panel = [(y, min(0.606, tub_top(0.645, abs(y)) - 0.018)) for y in ys] + [(0.19, 0.47), (-0.19, 0.47)]
    lean = lambda z: 0.675 - 0.25 * (z - 0.47)
    loft(bm, [[(X(lean(z) - t), y, z) for (y, z) in panel] for t in (0.0, 0.025)])
    tube(bm, (X(1.00), 0.19, 0.30), (X(0.95), 0.20, 0.47), 0.008)       # gear lever, right side
    new_object("Cockpit_Dash", bm, M['black'], smooth=False)


def build_numbers_marker_empties():
    """Empties used as hotspot markers and as pivots for the moving parts."""
    def empty(name, loc, parent=None):
        e = bpy.data.objects.new(name, None)
        e.location = loc
        e.empty_display_size = 0.1
        shapes.collection("Car").objects.link(e)
        if parent:
            e.parent = parent
        return e
    empty("Marker_Engine", (X(1.95), 0, 0.62))
    empty("Marker_Turbo", (X(1.78), -0.36, 0.22))
    empty("Marker_Intercooler", (X(1.42), -0.55, 0.45))
    empty("Marker_Cockpit", (X(1.05), 0, 0.50))
    empty("Marker_Front_Suspension", (X(-0.02), -0.50, 0.33))
    empty("Marker_Rear_Wing", (X(3.20), 0, 0.96))
    empty("Marker_Front_Wing", (X(-0.75), 0.45, 0.14))
    empty("Marker_Fuel", (X(1.50), 0, 0.66))
    empty("Marker_Gearbox", (X(2.95), 0, 0.50))


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    make_materials()
    build_tub()
    build_body_shell()
    build_roll_hoop()
    build_floor_and_diffuser()
    build_front_wing()
    build_rear_wing()
    build_mirrors_and_screen()
    for name, xc, track, t in (("Front_Left", XF, TRACK_F, TYRE_F), ("Front_Right", XF, TRACK_F, TYRE_F),
                               ("Rear_Left", XR, TRACK_R, TYRE_R), ("Rear_Right", XR, TRACK_R, TYRE_R)):
        side = 1 if name.endswith("Left") else -1
        build_wheel(name, (xc, side * track / 2, t['R']), t, side)
    build_suspension()
    build_engine()
    build_cooling()
    build_fuel_and_gearbox()
    build_cockpit()
    build_numbers_marker_empties()
    bpy.context.scene.unit_settings.system = 'METRIC'
    path = os.path.join(MODEL_DIR, "mclaren_mp4_4.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("saved", path, len(bpy.data.objects), "objects")


main()
