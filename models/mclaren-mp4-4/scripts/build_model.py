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
    M['glass'] = mat("Windscreen_Smoked", srgb('#2a2e33'), 0.05, alpha=0.45)
    M['mirror'] = mat("Mirror_Glass", srgb('#d8dde2'), 0.02, metal=1.0)
    M['bladder'] = mat("Fuel_Cell_Rubber", srgb('#2b2a28'), 0.8)
    M['suede'] = mat("Suede_Black", srgb('#141414'), 0.95)
    M['light'] = mat("Rain_Light", srgb('#c0201a'), 0.2)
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


def tub_ring(u, count=48):
    hw = curve([(s[0], s[1]) for s in TUB], u)
    zb = curve([(s[0], s[2]) for s in TUB], u)
    zt = curve([(s[0], s[3]) for s in TUB], u)
    n_top = 3.4 + 1.2 * min(1, max(0, (u + 0.6) / 1.2))   # flat-topped nose with crisp shoulders, squarer tub
    return superellipse(X(u), hw, zb, zt, n_top, 6.0, count)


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
    for u in stations(0.70, 1.34, 0.04):
        # Opening: rounded at the front, square to the seat back
        f = min(1, (u - 0.70) / 0.16)
        hw = 0.235 * math.sqrt(max(0.05, f))
        rings.append([(X(u), -hw, 0.30), (X(u), hw, 0.30), (X(u), hw, 1.2), (X(u), -hw, 1.2)])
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
    for u in stations(0.70, 1.34, 0.04):
        f = min(1, (u - 0.70) / 0.16)
        hw = 0.228 * math.sqrt(max(0.05, f))
        top = curve([(s[0], s[3]) for s in TUB], u) - 0.005
        rings.append([(X(u), -hw, top), (X(u), -hw, 0.10), (X(u), hw, 0.10), (X(u), hw, top)])
    loft(bm, rings, closed=False)
    new_object("Cockpit_Liner", bm, M['black'], smooth=False)
    return nose, tub


# Sidepods: (u, outer half-width, top z)
POD = [
    (0.88, 0.650, 0.430),
    (1.00, 0.690, 0.450),
    (1.40, 0.700, 0.452),
    (1.90, 0.690, 0.448),
    (2.10, 0.675, 0.440),
    (2.20, 0.630, 0.436),
    (2.30, 0.535, 0.430),
    (2.40, 0.440, 0.420),
    (2.62, 0.320, 0.400),
]
POD_IN, POD_BOT = 0.24, 0.070


POD_U0 = 0.88


# Side outlet recess on each flank: (u from, u to, z from, z to, depth)
GRILLE = (1.02, 1.24, 0.125, 0.370, 0.028)


def pod_half(u):
    """Half-section of a sidepod in (y, z), counter-clockwise from the inner bottom.

    The outer top edge rolls over with a large radius, and the top surface sweeps up
    in a concave curve into the side of the tub (or the engine cover further back).
    The point count never changes, so the flank recess for the outlet grille can open
    and close between stations.
    """
    w = curve([(s[0], s[1]) for s in POD], u)
    h = curve([(s[0], s[2]) for s in POD], u)
    t = min(1.0, max(0.0, (u - POD_U0) / 0.12))
    ease = 1 - (1 - t) ** 2
    w -= 0.075 * (1 - ease)
    h -= 0.030 * (1 - ease)
    ins = 0.285 if u < 1.40 else 0.255
    rise = curve([(0.88, 0.075), (1.00, 0.105), (1.32, 0.105), (1.55, 0.060), (2.05, 0.030), (2.62, 0.015)], u)
    rise *= 0.4 + 0.6 * ease
    R = 0.095 if u < 2.2 else 0.07
    ga, gb, za, zb, depth = GRILLE
    d = depth if ga <= u <= gb else 0.0
    pts = [(ins, POD_BOT), (w - 0.015, POD_BOT), (w, POD_BOT + 0.015),
           (w, za), (w - d, za + 0.004), (w - d, zb - 0.004), (w, zb)]
    for k in range(7):                       # outer roll-over
        a = math.pi * 0.5 * k / 6
        pts.append((w - R + R * math.cos(a), h - R + R * math.sin(a)))
    fy = ins + 0.03                          # concave fillet up into the tub side
    fx0 = max(fy + 0.02, w - R - 0.02)
    rf = min(fx0 - fy, rise * 1.4)
    pts.append((fy + rf, h))
    for k in range(1, 7):
        a = math.pi * 0.5 * k / 6
        pts.append((fy + rf - rf * math.sin(a), h + rise * (1 - math.cos(a))))
    pts.append((ins, h + rise))
    return pts, w, h


def densify(pts, per=(2, 6, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 3, 1, 1, 1, 1, 1, 1, 1, 3, 4)):
    """Split every edge of the closed outline into a fixed number of pieces."""
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        k = per[i] if i < len(per) else 1
        for j in range(k):
            f = j / k
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    return out


def pod_ring(u, side):
    pts, _, _ = pod_half(u)
    ring = [(X(u), y * side, z) for (y, z) in densify(pts)]
    return ring if side > 0 else list(reversed(ring))


def rake(x, z):
    """The sidepod's front face leans back at the top."""
    return x - 0.06 * (z - POD_BOT) / 0.45


def inlet_rect(n):
    """The radiator opening in the front face, as n points matching the pod outline's order."""
    _, w, h = pod_half(POD_U0)
    y0, y1, z0, z1 = 0.345, w - 0.04, POD_BOT + 0.04, h - 0.04
    corners = [(y0, z0), (y1, z0), (y1, z1), (y0, z1)]
    per = [n // 4] * 4
    per[0] += n - sum(per)
    out = []
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        for j in range(per[i]):
            f = j / per[i]
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    return out, (y0, y1, z0, z1)


def build_sidepods():
    objs = []
    ga, gb, za, zb, depth = GRILLE
    for side, tag in ((1, "Left"), (-1, "Right")):
        bm = bmesh.new()
        us = stations(POD_U0, 2.62, 0.03)
        # extra stations so the flank recess opens with crisp edges
        us = sorted(set([round(u, 4) for u in us] + [ga - 0.003, ga, gb, gb + 0.003]))
        rings = []
        for u in us:
            fade = max(0.0, 1 - (u - POD_U0) / 0.15)
            ring = pod_ring(u, side)
            ring = [(x - fade * 0.06 * (z - POD_BOT) / 0.45, y, z) for (x, y, z) in ring]
            rings.append(ring)
        caps, vs = loft(bm, rings, cap_start=False)
        # Front face: a white lip around a recessed radiator opening
        n = len(vs[0])
        rect, (y0, y1, z0, z1) = inlet_rect(n)
        x0 = X(POD_U0)
        lip = [bm.verts.new((rake(x0, z), y * side, z)) for (y, z) in rect]
        deep = [bm.verts.new((rake(x0, z) - 0.13, y * side, z)) for (y, z) in rect]
        if side < 0:
            lip.reverse(); deep.reverse()
        # line the rectangle up with the outline (start at the point nearest the outline's start)
        p0 = vs[0][0].co
        off = min(range(n), key=lambda i: (lip[i].co - p0).length)
        lip = lip[off:] + lip[:off]
        deep = deep[off:] + deep[:off]
        dark = []
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((vs[0][k], vs[0][j], lip[j], lip[k]))
            dark.append(bm.faces.new((lip[k], lip[j], deep[j], deep[k])))
        dark.append(bm.faces.new(deep))
        for f in dark:
            f.material_index = 1
        # the recess on the flank is dark inside
        for f in bm.faces:
            c = f.calc_center_median()
            uu = XF - c.x
            if ga - 0.004 <= uu <= gb + 0.004 and za - 0.002 <= c.z <= zb + 0.002:
                w = curve([(s[0], s[1]) for s in POD], uu)
                if abs(c.y) < w - 0.004:
                    f.material_index = 1
        objs.append(new_object(f"Body_Cover_Sidepod_{tag}", bm, [M['livery'], M['inlet']]))

        # Radiator fins seen deep in the opening, and louvres in the flank recess
        bm = bmesh.new()
        for k in range(18):
            yy = y0 + (y1 - y0) * (k + 0.5) / 18
            zc = (z0 + z1) / 2
            shapes.box(bm, (rake(x0, zc) - 0.12, yy * side, zc), (0.012, 0.004, z1 - z0 - 0.01))
        wy = curve([(s[0], s[1]) for s in POD], (ga + gb) / 2) - depth
        for k in range(16):
            xx = X(ga + (gb - ga) * (k + 0.5) / 16)
            shapes.box(bm, (xx, (wy + 0.010) * side, (za + zb) / 2), (0.004, 0.020, zb - za - 0.014), Matrix.Rotation(math.radians(35 * side), 3, 'Z'))
        objs.append(new_object(f"Body_Cover_Sidepod_Grille_{tag}", bm, M['black'], smooth=False))
    return objs


# Engine cover: (u, top z, half-width at z = 0.45)
COVER = [
    (1.34, 0.590, 0.235),
    (1.41, 0.705, 0.255),
    (1.49, 0.770, 0.270),
    (1.66, 0.770, 0.275),
    (1.93, 0.705, 0.265),
    (2.23, 0.640, 0.240),
    (2.42, 0.600, 0.205),
    (2.56, 0.545, 0.170),
    (2.66, 0.490, 0.140),
]


def cover_ring(u, count=56):
    """Engine cover section: a narrow flat top with steep flanks dropping to the sidepods."""
    top = curve([(s[0], s[1]) for s in COVER], u)
    bw = curve([(s[0], s[2]) for s in COVER], u)
    tw = min(0.16, bw * 0.62)
    z0 = 0.20
    zf = min(0.50, top - 0.12)
    half = [(0.0, top), (tw * 0.55, top - 0.005), (tw, top - 0.03), (bw, zf), (bw, z0), (0.0, z0)]
    pts = half + [(-y, z) for (y, z) in reversed(half[1:-1])]
    # Chaikin smoothing rounds the corners without moving the outline much
    for _ in range(3):
        sm = []
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            sm += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        pts = sm
    pts = shapes.resample(pts, count)
    return [(X(u), y, z) for (y, z) in pts]


def build_engine_cover():
    bm = bmesh.new()
    rings = [cover_ring(u) for u in stations(1.34, 2.66, 0.03)]
    loft(bm, rings)
    return new_object("Body_Cover_Engine", bm, M['livery'])


def build_roll_hoop():
    """The inverted-U roll hoop with its hole, standing on the cover behind the driver's head."""
    bm = bmesh.new()
    outer = []
    inner = []
    n = 16
    for i in range(n + 1):
        a = math.pi * i / n
        outer.append((0.068 * math.cos(a), 0.835 + 0.067 * math.sin(a)))
        inner.append((0.036 * math.cos(a), 0.835 + 0.036 * math.sin(a)))
    outer = [(0.068, 0.74)] + outer + [(-0.068, 0.74)]
    inner = [(0.036, 0.79)] + inner + [(-0.036, 0.79)]
    prof = outer + list(reversed(inner))   # closed band, U-shaped
    # Thickness along X, leaning back slightly
    rings = []
    for (u, lean) in ((1.45, 0.0), (1.53, 0.02)):
        rings.append([(X(u) - lean * (z - 0.74) / 0.16, y, z) for (y, z) in prof])
    loft(bm, rings)
    return new_object("Body_Cover_Roll_Hoop", bm, M['livery'])


def build_floor_and_diffuser():
    bm = bmesh.new()
    outline = [(0.05, 0.19), (0.86, 0.22), (0.88, 0.650), (1.40, 0.700), (2.10, 0.690), (2.52, 0.690), (2.58, 0.45), (2.62, 0.43)]
    top = [(X(u), w, 0.068) for (u, w) in outline] + [(X(u), -w, 0.068) for (u, w) in reversed(outline)]
    bot = [(x, y, 0.045) for (x, y, _) in top]
    loft(bm, [list(reversed(bot)), list(reversed(top))])
    new_object("Body_Floor", bm, M['carbon'], smooth=False)

    # Diffuser: a ramp from the floor up to the gearbox, with fences and strakes
    bm = bmesh.new()
    u0, u1, hw = 2.62, 3.28, 0.45
    for (ua, ub, za, zb) in ((u0, u1, 0.045, 0.27),):
        v = [bm.verts.new(p) for p in ((X(ua), -hw, za), (X(ua), hw, za), (X(ub), hw, zb), (X(ub), -hw, zb),
                                         (X(ua), -hw, za + 0.02), (X(ua), hw, za + 0.02), (X(ub), hw, zb + 0.02), (X(ub), -hw, zb + 0.02))]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            bm.faces.new([v[i] for i in f])
    for y in (-0.45, -0.22, 0.0, 0.22, 0.45):
        prof = [(X(u0), 0.065), (X(u1), 0.27), (X(u1), 0.20), (X(u0 + 0.25), 0.11)]
        rings = [[(x, y - 0.005, z) for (x, z) in prof], [(x, y + 0.005, z) for (x, z) in prof]]
        loft(bm, rings)
    new_object("Body_Diffuser", bm, M['carbon'], smooth=False)

    # Fences at the floor edge just ahead of the rear tyres
    bm = bmesh.new()
    for side in (1, -1):
        y = 0.655 * side
        prof = [(2.36, 0.068), (2.80, 0.068), (2.80, 0.235), (2.62, 0.20)]
        rings = [[(X(u), y - 0.004, z) for (u, z) in prof], [(X(u), y + 0.004, z) for (u, z) in prof]]
        loft(bm, rings)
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
    objs = []
    bm = bmesh.new()
    wing(bm, X(3.03), 0.755, 0.37, -0.495, 0.495, 13, 0.11, 0.05)
    objs.append(new_object("Wing_Rear_Main", bm, M['red']))
    bm = bmesh.new()
    wing(bm, X(3.27), 0.870, 0.21, -0.495, 0.495, 32, 0.10, 0.06)
    objs.append(new_object("Wing_Rear_Flap", bm, M['livery']))
    bm = bmesh.new()
    for side in (1, -1):
        y = 0.502 * side
        prof = [(2.92, 0.960), (3.48, 0.960), (3.48, 0.33), (3.30, 0.29), (3.02, 0.44), (2.92, 0.58)]
        rings = [[(X(u), y - 0.007, z) for (u, z) in prof], [(X(u), y + 0.007, z) for (u, z) in prof]]
        loft(bm, rings)
    objs.append(new_object("Wing_Rear_Endplates", bm, M['livery'], smooth=False))
    # One central support plate from the gearbox up to the main plane
    bm = bmesh.new()
    prof = [(3.00, 0.44), (3.30, 0.30), (3.36, 0.30), (3.36, 0.52), (3.24, 0.77), (3.06, 0.77), (3.00, 0.60)]
    rings = [[(X(u), -0.006, z) for (u, z) in prof], [(X(u), 0.006, z) for (u, z) in prof]]
    loft(bm, rings)
    objs.append(new_object("Wing_Rear_Pillars", bm, M['carbon'], smooth=False))
    return objs


def build_mirrors_and_screen():
    bm = bmesh.new()
    glass = bmesh.new()
    for side in (1, -1):
        cx, cy, cz = X(0.62), 0.33 * side, 0.625
        box(bm, (cx, cy, cz), (0.05, 0.10, 0.055))
        box(glass, (cx - 0.026, cy, cz), (0.004, 0.088, 0.042))
        tube(bm, (cx + 0.01, 0.26 * side, 0.585), (cx, cy - 0.04 * side, cz - 0.015), 0.007)
    new_object("Body_Mirrors", bm, M['red'], smooth=False)
    new_object("Body_Mirror_Glass", glass, M['mirror'], smooth=False)
    # Small smoked windscreen following the cockpit front
    bm = bmesh.new()
    rings = []
    for k, (u, z) in enumerate(((0.60, 0.618), (0.665, 0.70), (0.70, 0.725))):
        hw = 0.17 - 0.02 * k
        ring = []
        for i in range(13):
            t = -1 + 2 * i / 12
            ring.append((X(u) + 0.03 * (1 - t * t), hw * t, z - 0.025 * t * t))
        rings.append(ring)
    loft(bm, rings, closed=False)
    new_object("Body_Windscreen", bm, M['glass'])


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
        tube(bm, (xr, y(0.66), 0.47), (xr + 0.28, y(0.14), 0.43), 0.024, 10, 0.32)
        tube(bm, (xr, y(0.66), 0.47), (xr - 0.18, y(0.14), 0.44), 0.024, 10, 0.32)
        tube(bm, (xr, y(0.68), 0.185), (xr + 0.36, y(0.15), 0.16), 0.024, 10, 0.32)
        tube(bm, (xr, y(0.68), 0.185), (xr - 0.16, y(0.14), 0.16), 0.024, 10, 0.32)
        tube(bm, (xr + 0.02, y(0.65), 0.20), (xr + 0.06, y(0.17), 0.46), 0.016, 10, 0.75)
        tube(bm, (xr - 0.10, y(0.66), 0.31), (xr - 0.12, y(0.14), 0.32), 0.012)
    new_object("Suspension_Links", bm, M['black'])
    bm = bmesh.new()
    for s in (1, -1):
        for (xc, yc, zc) in ((XF, 0.80, 0.3125), (XR, 0.70, 0.33)):
            box(bm, (xc, yc * s, zc), (0.08, 0.05, 0.24))   # tucked inside the rim barrel
    new_object("Suspension_Uprights", bm, M['black'], smooth=False)
    bm = bmesh.new()
    for s in (1, -1):
        tube(bm, (XR, 0.66 * s, 0.33), (XR, 0.16 * s, 0.30), 0.022, 10)
    new_object("Suspension_Driveshafts", bm, M['black'])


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
        tube(steel, tc + Vector((-0.12, 0, 0)), (X(2.80), 0.19 * s, 0.27), 0.034)          # tailpipe
        tube(steel, tc + Vector((0.05, 0.04 * s, 0.05)), (X(1.50), 0.40 * s, 0.30), 0.034)  # to the intercooler
        tube(steel, (X(1.45), 0.36 * s, 0.42), (xe0 - 0.05, 0.05 * s, 0.53), 0.034)          # intercooler to plenum
    new_object("Turbo_Housings", bm, M['alu'])
    new_object("Turbo_Pipes", steel, M['steel'])


def build_cooling():
    bm_ic, bm_rad = bmesh.new(), bmesh.new()
    for s in (1, -1):
        slatted_core(bm_ic, (X(1.42), 0.42 * s, 0.30), 0.48, 0.30, 0.08, 32, s, 0.010)   # intercooler
        slatted_core(bm_rad, (X(1.17), 0.565 * s, 0.27), 0.42, 0.30, 0.06, 18, s, 0.008)  # water radiator
    new_object("Cooling_Intercooler", bm_ic, M['alu'], smooth=False)
    new_object("Cooling_Radiator", bm_rad, M['mag'], smooth=False)


def build_fuel_and_gearbox():
    bm = bmesh.new()
    box(bm, (X(1.50), 0, 0.35), (0.20, 0.48, 0.48))
    new_object("Fuel_Cell", bm, M['bladder'])
    bm = bmesh.new()
    rings = []
    for (u, hw, z0, z1) in ((2.22, 0.16, 0.10, 0.40), (2.60, 0.15, 0.13, 0.44), (3.00, 0.13, 0.20, 0.46), (3.24, 0.11, 0.24, 0.46)):
        rings.append([(X(u), -hw, z0), (X(u), hw, z0), (X(u), hw, z1), (X(u), -hw, z1)])
    loft(bm, rings)
    box(bm, (X(2.40), 0, 0.30), (0.12, 0.40, 0.18))    # oil tank / bellhousing
    for u in (2.70, 2.82, 2.94, 3.06):                  # cast ribs on the casing
        hw = curve([(2.60, 0.15), (3.00, 0.13), (3.24, 0.11)], u) + 0.008
        box(bm, (X(u), 0, 0.33), (0.012, 2 * hw, 0.20))
    box(bm, (X(3.30), 0, 0.27), (0.10, 0.16, 0.06))     # rear jacking point
    new_object("Gearbox_Casing", bm, M['mag'], smooth=False)
    # round rain light on the back of the wing support
    bm = bmesh.new()
    seg = 20
    ring_f = [bm.verts.new((X(3.375), 0.045 * math.cos(2 * math.pi * i / seg), 0.43 + 0.045 * math.sin(2 * math.pi * i / seg))) for i in range(seg)]
    ring_b = [bm.verts.new((X(3.345), 0.045 * math.cos(2 * math.pi * i / seg), 0.43 + 0.045 * math.sin(2 * math.pi * i / seg))) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((ring_b[i], ring_b[j], ring_f[j], ring_f[i]))
    bm.faces.new(ring_f)
    bm.faces.new(list(reversed(ring_b)))
    new_object("Gearbox_Rain_Light", bm, M['light'], smooth=False)


def build_cockpit():
    bm = bmesh.new()
    # Reclined seat: a shallow tray from the seat base up the back to the fuel cell
    rings = []
    for (u, z) in ((0.95, 0.11), (1.15, 0.12), (1.27, 0.22), (1.33, 0.55)):
        rings.append([(X(u), -0.21, z + 0.08), (X(u), -0.17, z), (X(u), 0.17, z), (X(u), 0.21, z + 0.08)])
    loft(bm, rings, closed=False)
    new_object("Cockpit_Seat", bm, M['black'], smooth=False)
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
    new_object("Cockpit_Steering_Wheel", bm, M['suede'])
    bm = bmesh.new()
    tube(bm, c, (X(0.40), 0, 0.42), 0.015)
    box(bm, (X(0.66), 0, 0.55), (0.03, 0.40, 0.12), Matrix.Rotation(math.radians(-25), 3, 'Y'))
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
    build_sidepods()
    build_engine_cover()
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
