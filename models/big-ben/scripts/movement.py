"""The Great Clock's movement, from Edmund Beckett Denison's own plan (1860), in inches.

The plan has a scale bar and the tooth counts, so every wheel is where he drew it and has its real number of
teeth. X runs right (north), Y into the clock (west) from the front of the frame, Z up from the bed. The depth
of each wheel, the front levers, the later parts and the colors come from photos.

Three trains share the frame: striking (left), going (middle), quarters (right). Each turning part hangs from
an empty called Turn_...; SPIN lists how far it turns for each unit of its train (see clockwork.json).
"""

import math

import numpy as np

from shapes import Mesh, arch, circle, empty, make, spline, words

IN = 0.0254
SPIN = []                                                      # [node, train, turns per unit, axis]
ANGLE = {}                                                     # where each wheel has a tooth, degrees


def P(px, py):
    """A point on the plan (at 2000 px wide, 10 px to the inch) in clock inches."""
    return np.array([(px - 1028) / 10, (435 - py) / 10])


# Centers on the plan
STRIKE, LOCK, SECOND, THIRD = P(478, 235), P(555, 274), P(692, 237), P(708, 343)
# The winding wheels stand higher and are smaller today than on the plan, as photos show
WIND_S, HAND_S = P(270, 204), P(236, 353)
# After the wreck of 1976 the quarters got a smaller counting wheel, placed beside the great wheel's axle
QUARTER, LOCK_Q, SECOND_Q, THIRD_Q = P(1580, 234), P(1527, 236), P(1373, 237), P(1360, 343)
WIND_Q, HAND_Q = P(1785, 201), P(1762, 352)
GOING, FIFTEEN, MIDDLE, SCAPE, HOUR, DAY = P(1033, 237), P(890, 237), P(808, 243), P(808, 200), P(1202, 237), P(1118, 310)
PIVOT = P(808, 66)                                             # the pendulum's suspension
BED = 18.2                                                     # height of the frame
DEEP = 55.0                                                    # front to back: 4 ft 7 in
SCAPE_Y = 58.0


def pair(a, b, na, nb):
    """Pitch radii of two meshing wheels from the distance between their centers."""
    d = float(np.hypot(*(b - a)))
    return d * na / (na + nb), d * nb / (na + nb)


def follow(a, b, na, nb, at_a):
    """Where wheel b must have a tooth so that it meshes with wheel a."""
    ra, rb = pair(a, b, na, nb)
    line = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    off = (line - at_a) % (360 / na)
    return line + 180 + off * ra / rb + 180 / nb


def pivot(root, name, c, y, train, turns, axis=(0, 0, 1)):
    o = empty(name, (0, 0, 0), None, 0.05)
    o.parent = root
    o.location = (c[0] * IN, y * IN, c[1] * IN)
    if train:
        SPIN.append([name, train, turns, list(axis)])
    return o


def put(mesh, name, mats, parent, smooth=35.0):
    return make(mesh, name, mats, parent, IN, smooth=smooth)


def arbor(m, y0, y1, r=1.0, mat="Steel"):
    m.drum(r, y0, y1, mat, 16)


def coil(m, r, y0, y1, pitch=0.62, mat="Rope"):
    """Wire rope wound on a barrel."""
    n = int((y1 - y0) / pitch)
    prof = [(r - 0.6, y0)]
    for i in range(n):
        y = y0 + (i + 0.5) * pitch
        prof += [(r + 0.02, y - pitch * 0.48), (r + 0.3, y - pitch * 0.2), (r + 0.3, y + pitch * 0.2)]
    prof += [(r, y1), (r - 0.6, y1)]
    m.lathe(prof[::-1], mat, 44, axis=(0, 1, 0))


def ratchet_ring(m, r, y0, y1, n, mat):
    a = np.radians(np.arange(n) * 360 / n)
    s = math.radians(360 / n)
    pts = [p for t in a for p in ((r * math.cos(t), r * math.sin(t)), (r * 0.9 * math.cos(t + s * 0.94), r * 0.9 * math.sin(t + s * 0.94)))]
    m.slab(pts, -y1, -y0, mat)


def spider(m, r, y, w, mat, arms=6, turn=0):
    for i in range(arms):
        t = math.radians(turn + 360 * i / arms)
        m.box((r * 0.52 * math.cos(t), y, r * 0.52 * math.sin(t)), (r * 0.95, w * 0.7, w), mat,
              axes=[(math.cos(t), 0, math.sin(t)), (0, 1, 0), (-math.sin(t), 0, math.cos(t))])


def bush(m, c, y, r=2.0, wide=2.6):
    """A bronze bush in its block on the frame."""
    m.drum(r, y - wide / 2, y + wide / 2, "Bronze_Bush", 20, c)
    m.box((c[0], y, c[1] - r * 0.9), (r * 2.9, wide, r * 0.9), "Bronze_Bush")
    for s in (-1, 1):
        m.lathe([(0.45, 0), (0.45, r * 1.5), (0.001, r * 1.5), (0.001, 0)][::-1], "Steel", 6, (c[0] + s * r * 1.15, y, c[1] - r * 1.2))


# ---------------------------------------------------------------- the frame

def frame(root, mats):
    m = Mesh()
    x0, x1 = P(90, 0)[0], P(1965, 0)[0]
    top, bot = P(0, 253)[1], 0.0
    rails = [((510, 290), (347, 403)), ((345, 290), (510, 403)), ((795, 388), (970, 290)), ((830, 403), (1032, 290)), ((1032, 290), (1245, 403)),
             ((1095, 290), (1275, 388)), ((1545, 290), (1740, 403)), ((1655, 290), (1815, 400))]
    for y in (0.0, DEEP - 2.2):
        d0, d1 = -y - 2.2, -y                                  # slabs measure toward the viewer
        for z0, z1 in ((top - 3.4, top), (bot, bot + 3.0)):
            m.brick(x0, x1, z0, z1, d0, d1, "Frame_Gray")
        m.brick(x0, x1, top - 0.8, top, d0 - 1.2, d1 + 0.9, "Frame_Gray")
        m.brick(x0, x1, bot, bot + 0.9, d0 - 1.6, d1 + 1.6, "Frame_Gray")
        for u0, u1 in ((x0, x0 + 3.4), (P(760, 0)[0], P(800, 0)[0]), (P(1275, 0)[0], P(1318, 0)[0]), (x1 - 3.4, x1)):
            m.brick(u0, u1, bot + 2.9, top - 3.3, d0, d1, "Frame_Gray")
        for a, b in rails:
            m.bar([P(*a), P(*b)], 2.6, d0 + 0.3, d1 - 0.3, "Frame_Gray")
        # the deeper middle of the front and back girders, like a fish's belly
        t = np.linspace(0, 1, 15)
        u = P(385, 0)[0] + t * (P(1655, 0)[0] - P(385, 0)[0])
        z = -6.6 * np.sin(np.pi * t) - 0.4
        m.slab(np.vstack([np.c_[u, z], [(u[-1], 0.2), (u[0], 0.2)]]), d0 + 0.6, d1 - 0.6, "Frame_Gray")
        m.bar(np.c_[u, z], 0.7, d0 - 1.0, d1 + 1.0, "Frame_Gray")
    for px in (782, 1296):                                     # cross bars
        x = P(px, 0)[0]
        m.box((x, DEEP / 2, top - 1.6), (3.2, DEEP - 3, 3.2), "Frame_Gray")
        m.box((x, DEEP / 2, 1.8), (3.2, DEEP - 3, 3.0), "Frame_Gray")
    for x in (x0 + 1.7, x1 - 1.7):
        m.box((x, DEEP / 2, top - 1.6), (3.0, DEEP - 3, 3.0), "Frame_Gray")
        m.box((x, DEEP / 2, 1.8), (3.0, DEEP - 3, 3.0), "Frame_Gray")
    # the inner bar that carries the front ends of the going part
    m.box((P(1039, 0)[0], 30, top - 1.2), (P(1318, 0)[0] - P(760, 0)[0], 2.2, 3.0), "Frame_Gray")
    m.box((P(1039, 0)[0], 30, 5), (P(1318, 0)[0] - P(760, 0)[0], 2.2, 2.6), "Frame_Gray")
    for y in (0.4, DEEP - 2.4):                                # bolts
        for px in (106, 1950):
            for z in (2, 6.5, 11, 15.8):
                m.lathe([(0.75, 0), (0.75, 0.9), (0.001, 0.9), (0.001, 0)][::-1], "Steel_Dark", 6, (P(px, 0)[0], y if y < 9 else DEEP, z), (0, -1 if y < 9 else 1, 0))
    for px in (208, 340, 1722, 1852):                          # holding-down bolts
        for y in (-0.8, DEEP + 0.8):
            m.lathe([(1.0, 0.0), (1.0, 1.05), (0.001, 1.05), (0.001, 0.0)][::-1], "Steel", 6, (P(px, 0)[0], y, 0))
    # added after the 1976 breakdown: a post under the front girder
    x = P(1290, 0)[0]
    m.box((x, 1.1, -19.4), (6.6, 6.6, 27), "Frame_Gray")
    m.box((x, 1.1, -32.6), (11, 10, 1.0), "Frame_Gray")
    put(m, "Clock_Frame", mats, root)

    m = Mesh()
    v, f = words("THIS CLOCK WAS MADE IN THE YEAR OF OUR LORD 1854 BY FREDERICK DENT, OF THE STRAND AND THE ROYAL EXCHANGE, "
                 "CLOCKMAKER TO THE QUEEN, FROM THE DESIGNS OF EDMUND BECKETT DENISON Q.C.", None, 2.0, 0.14)
    v[:, 0] *= (P(1840, 0)[0] - P(150, 0)[0]) / np.ptp(v[:, 0])
    v[:, 0] += P(995, 0)[0] - (v[:, 0].max() + v[:, 0].min()) / 2
    m.add(v + [0, -0.05, 1.2], f, "Lettering")
    xo = P(1010, 0)[0]
    m.slab(circle(1, 32) * [7.6, 3.6] + [xo, -5.2], -0.6, 0.35, "Frame_Gray")
    m.bar(circle(1, 32) * [7.3, 3.3] + [xo, -5.2], 0.25, 0.3, 0.5, "Frame_Gray", True)
    v, f = words("1859", None, 2.0, 0.14)
    m.add(v + [xo, -0.4, -7.1], f, "Lettering")
    v, f = words("FIXED HERE", None, 1.55, 0.14, 1.1)
    bend = 11.0                                                # an arch over the year
    q, rr = v[:, 0] / bend, bend + v[:, 2]
    m.add(np.c_[xo + rr * np.sin(q), v[:, 1] - 0.4, rr * np.cos(q) - bend - 4.35], f, "Lettering")
    put(m, "Clock_Lettering", mats, root)


def shaft(root, mats):
    """The tops of the walls of the weight shaft, which carry the clock."""
    m = Mesh()
    for a, b in ((180, 366), (1690, 1878)):
        x0, x1 = P(a, 0)[0], P(b, 0)[0]
        m.box(((x0 + x1) / 2, DEEP / 2 + 2, -1.0), (x1 - x0 + 2, DEEP + 16, 1.9), "Frame_Gray")
        m.box(((x0 + x1) / 2, DEEP / 2 + 2, -100), (x1 - x0, DEEP + 14, 196), "Pier")
    put(m, "Clock_Piers", mats, root)


# ---------------------------------------------------------------- the two striking trains

def cams(m, r0, r1, y0, y1, n, way, mat, tip, a0=0.0, solid=1.0):
    """Curved lifting cams around a wheel. way: +1 when the wheel turns counter-clockwise."""
    for i in range(n):
        a = a0 + 360 * i / n
        t = np.linspace(0, 1, 7)
        span = 360 / n * solid
        ang = np.radians(a - way * span * (1 - t))
        rr = r0 + (r1 - r0) * np.sin(t * math.pi / 2) ** 1.3
        pts = np.c_[rr * np.cos(ang), rr * np.sin(ang)]
        back = np.array([[r0 * math.cos(ang[-1]), r0 * math.sin(ang[-1])]])
        base = np.array([[r0 * 0.97 * math.cos(q), r0 * 0.97 * math.sin(q)] for q in ang[::-1][1:]])
        m.slab(np.vstack([pts, back, base]), -y1, -y0, mat)
        e = math.radians(a)
        m.bar([pts[-3] * 1.004, pts[-2] * 1.004, pts[-1] * 1.004], 0.35, -y1 - 0.1, -y0 + 0.1, tip)
        assert e is not None


def striking(root, mats):
    """The hour train: ten cams on the great wheel, one blow of the hammer for each."""
    turn = 1 / 10                                              # of the great wheel, counter-clockwise, for each blow
    great = pivot(root, "Turn_Strike_Great", STRIKE, 0, "strike", turn)
    a0 = 0.0
    r140, r21 = pair(STRIKE, SECOND, 140, 21)
    r144, r12 = pair(STRIKE, WIND_S, 144, 12)
    m = Mesh()
    m.gear(144, r144, 6.6, 9.4, "Oxblood", "Steel", 6, 4.2, 1.8, a0, 1.7, face="Steel")
    m.gear(140, r140, 43.6, 47.6, "Oxblood", "Steel_Dark", 6, 4.0, 2.4, a0, 2.4)
    r = 9.7
    coil(m, r, 13.5, 41.5)
    m.lathe([(r + 0.9, 11.6), (r + 0.9, 13.5), (r - 1.6, 13.5), (r - 1.6, 11.6)][::-1], "Oxblood", 44, axis=(0, 1, 0))
    m.lathe([(r + 1.9, 41.5), (r + 1.9, 43.4), (3, 43.4), (3, 41.5)][::-1], "Oxblood", 44, axis=(0, 1, 0))
    spider(m, r, 12.4, 2.4, "Oxblood", 6, 30)
    cams(m, 11.6, 17.6, 48.0, 50.6, 10, 1, "Oxblood", "Steel", 11, 0.92)      # a tip leaves the lever at each blow
    m.lathe([(12.2, 47.5), (12.2, 50.6), (10.2, 50.6), (10.2, 47.5)][::-1], "Oxblood", 44, axis=(0, 1, 0))
    arbor(m, -3.4, DEEP + 2.0, 1.9)
    m.gear(15, pair(STRIKE, LOCK, 15, 117)[0], -4.9, -3.3, "Bronze_Bush", "Bronze_Bush", 0, at=a0)
    put(m, "Clock_Strike_Great", mats, great)

    at = follow(STRIKE, SECOND, 140, 21, a0)
    s = -turn * 140 / 21
    second = pivot(root, "Turn_Strike_Second", SECOND, 0, "strike", s)
    m = Mesh().gear(21, r21, 43.0, 48.2, "Steel", "Steel", 0, at=at)
    r90, r15 = pair(SECOND, THIRD, 90, 15)
    m.gear(90, r90, 37.4, 39.4, "Oxblood", "Steel_Dark", 5, 1.7, 1.0, at)
    arbor(m, 31, DEEP + 1.6, 1.0)
    put(m, "Clock_Strike_Second", mats, second)

    at3 = follow(SECOND, THIRD, 90, 15, at)
    t3 = -s * 6
    third = pivot(root, "Turn_Strike_Third", THIRD, 0, "strike", t3)
    m = Mesh().gear(15, r15, 36.8, 40.0, "Steel", "Steel", 0, at=at3)
    crown(m, 5.0, 33.2, 80, "Oxblood", "Steel")
    arbor(m, 28, DEEP + 1.4, 0.8)
    stop_arm(m, DEEP - 5, 6.4)
    put(m, "Clock_Strike_Third", mats, third)
    fly(root, mats, "Strike", THIRD, 33.2, t3 * 4, 28, 36, 0.0)

    r15b, r117 = pair(STRIKE, LOCK, 15, 117)
    at = follow(STRIKE, LOCK, 15, 117, a0)
    locking = pivot(root, "Turn_Strike_Locking", LOCK, 0, "strike", -turn * 15 / 117)
    m = Mesh().gear(117, r117, -4.8, -3.6, "Oxblood", "Oxblood", 6, 1.4, 1.3, at, 0.8)
    gaps, n = [], 0
    for h in range(1, 13):
        n += h
        gaps.append(n / 78 * 360)
    notched(m, 7.2, 8.9, -6.4, -5.0, gaps, "Oxblood")
    for h, g in zip(range(1, 13), gaps):                       # each hour's number stands just before its gap
        a = math.radians(g - 7)
        v, f = words(str(h), None, 1.0, 0.1)
        ca, sa = math.cos(a - math.pi / 2), math.sin(a - math.pi / 2)
        c = 7.75
        v = np.c_[v[:, 0] * ca - v[:, 2] * sa + c * math.cos(a), v[:, 1] - 6.45, v[:, 0] * sa + v[:, 2] * ca + c * math.sin(a)]
        m.add(v, f, "Lettering")
    m.drum(1.7, -7.2, -3.0, "Bronze_Bush", 24)
    m.drum(0.7, -8.0, 2.0, "Steel", 16)
    put(m, "Clock_Strike_Locking", mats, locking)

    winding(root, mats, "Strike", STRIKE, WIND_S, HAND_S, 144, 160, 12, a0, -1)

    m = Mesh()
    for y in (2.2, DEEP - 1.1):
        bush(m, STRIKE, y, 3.0, 3.2)
    for c in (SECOND,):
        for y in (31, DEEP - 1.1):
            bush(m, c, y, 1.7, 2.4)
    for y in (29.5, DEEP - 1.1):
        bush(m, THIRD, y, 1.5, 2.2)
    m.box((SECOND[0], 31, BED - 1.2), (12, 2.4, 2.4), "Frame_Gray")
    m.box((THIRD[0], 29.5, 6.6), (7, 2.4, 3), "Frame_Gray")
    put(m, "Clock_Strike_Bushes", mats, root)

    # The lever each cam presses down, which pulls the hammer's rope
    c = P(133, 272)
    lever = pivot(root, "Lift_Strike_Lever", c, 0, None, 0)
    m = Mesh()
    a, b = np.zeros(2), P(420, 240) - c
    m.slab([a + [-1.9, -1.4], [10, -2.0], b + [0, -1.6], b + [1.6, 0], b + [0, 1.4], [10, 2.0], a + [-1.9, 1.6]], -53.4, -51.4, "Oxblood")
    m.slab([[14.8, -1.6], [17.4, -1.6], [17.4, 1.9], [14.8, 1.9]], -51.6, -48.2, "Steel")
    m.drum(1.9, 50.6, 54.2, "Oxblood", 24)
    arbor(m, 40, DEEP + 1.2, 1.1)
    put(m, "Clock_Strike_Lever", mats, lever)


def notched(m, r0, r1, y0, y1, gaps, mat, wide=5.0):
    """A locking plate: a ring with a notch after each set of blows."""
    edges = sorted(g % 360 for g in gaps)
    for i, g in enumerate(edges):
        e = edges[(i + 1) % len(edges)] + (360 if i == len(edges) - 1 else 0)
        a = np.linspace(g + wide / 2, e - wide / 2, max(3, int((e - g) / 6)))
        t = np.radians(a)
        m.slab(np.vstack([np.c_[r1 * np.cos(t), r1 * np.sin(t)], np.c_[r0 * np.cos(t[::-1]), r0 * np.sin(t[::-1])]]), -y1, -y0, mat)
    m.lathe([(r0 + 0.05, y0), (r0 + 0.05, y1), (r0 - 0.7, y1), (r0 - 0.7, y0)][::-1], mat, 60, axis=(0, 1, 0))
    for i in range(6):
        t = math.radians(60 * i + 15)
        m.box((r0 * 0.5 * math.cos(t), (y0 + y1) / 2, r0 * 0.5 * math.sin(t)), (r0 - 0.4, (y1 - y0) * 0.6, 0.8), mat,
              axes=[(math.cos(t), 0, math.sin(t)), (0, 1, 0), (-math.sin(t), 0, math.cos(t))])


def crown(m, r, y, teeth, rim, tooth, spokes=5):
    """A bevel wheel facing the front: teeth on its cone."""
    m.lathe([(r - 0.1, y + 0.9), (r - 0.1, y + 1.7), (r - 1.1, y + 1.7), (r - 1.1, y + 0.9)][::-1], rim, 40, axis=(0, 1, 0))
    for i in range(teeth):
        a = math.radians(360 * i / teeth)
        e, s = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        w = math.pi * r / teeth * 0.5
        yy = np.array([0, 1, 0])
        rows = [[e * q + s * k * w * g + yy * (y + h) for k, h in ((-1, h0), (1, h0), (0.55, h1), (-0.55, h1))]
                for q, g, h0, h1 in ((r - 1.0, 0.85, 1.0, -0.05), (r, 1, 1.0, 0.1))]
        m.hull_strip(rows, tooth)
    spider(m, r - 0.8, y + 1.3, 0.9, rim, spokes)
    m.drum(1.2, y + 0.4, y + 2.2, rim)


def stop_arm(m, y, r):
    m.box((0, y, r / 2 - 1), (1.1, 0.9, r + 2), "Steel")


def fly(root, mats, name, c, y, turns, wide, reach, turn):
    """The air brake: two sheet-iron vanes on an upright shaft, near the ceiling of the clock room."""
    top = 124.0
    x, z = c[0], c[1] + 3.4
    o = pivot(root, f"Turn_{name}_Fly", (x, z), y, name.lower(), turns, (0, 1, 0))
    m = Mesh()
    m.lathe([(0.8, 0.4), (0.8, top - z), (0.001, top - z), (0.001, 0.4)][::-1], "Steel_Dark", 14)
    m.lathe([(1.35, -0.6), (1.0, 1.2), (0.001, 1.2), (0.001, -0.6)][::-1], "Steel", 20)
    hz = 101 - z
    for s in (-1, 1):
        a, b = sorted((s * (reach - wide), s * reach))
        m.box(((a + b) / 2, 0, hz), (wide, 0.25, 28), "Oxblood_Dark")
        for u in (a, (a + b) / 2, b):
            m.box((u, 0, hz), (0.9, 0.8, 28), "Oxblood_Dark")
        for dz in (-13.4, 0, 13.4):
            m.box(((a + b) / 2, 0, hz + dz), (wide, 0.8, 0.9), "Oxblood_Dark")
        for dz in (0, -13):
            m.rod((0, 0, hz + dz), (s * reach * 0.98, 0, hz + dz), 0.55, "Oxblood_Dark", 8)
    m.lathe([(2.0, hz - 2), (2.0, hz + 2), (0.001, hz + 2), (0.001, hz - 2)][::-1], "Bronze_Bush", 16)
    o2 = put(m, f"Clock_{name}_Fly", mats, o)
    o2.rotation_euler[2] = turn


def winding(root, mats, name, great, c, hand, big, wheel, pinion, a0, side):
    """The wheels that a crank turns to wind the weight. They stand still while the clock runs."""
    rb, rp = pair(great, c, big, pinion)
    at = follow(great, c, big, pinion, a0)
    dist = float(np.hypot(*(hand - c)))
    rw = dist * wheel / (wheel + 10)
    m = Mesh()
    t = Mesh().gear(wheel, rw, 2.6, 4.8, "Oxblood", "Steel", 5, 2.2, 1.3, at, 1.3, face="Steel")
    t.gear(pinion, rp * 0.93, 6.4 + 4.4, 9.6 + 4.4, "Steel", "Steel", 0, at=at)     # slid out of gear
    arbor(t, -1.2, DEEP * 0.62, 1.2)
    m.join(t, lambda v: v + [c[0], 0, c[1]])
    t = Mesh().gear(10, dist - rw, 2.2, 5.2, "Steel", "Steel", 0, at=0)
    arbor(t, -6.5, DEEP * 0.62, 0.8)
    t.box((0, -5.2, 0), (1.25, 4, 1.25), "Steel")
    m.join(t, lambda v: v + [hand[0], 0, hand[1]])
    bush(m, c, 0.8, 1.9, 2.4)
    bush(m, hand, 0.2, 1.4, 1.8)
    for y in (0.8, DEEP * 0.6):                                # the pedestals that lift the wheel above the frame
        m.slab([(c[0] - 6, BED - 0.4), (c[0] + 6, BED - 0.4), (c[0] + 2.6, c[1] - 1.7), (c[0] - 2.6, c[1] - 1.7)], -y - 1.1, -y + 1.1, "Frame_Gray")
    bush(m, c, DEEP * 0.6, 1.8, 2.4)
    m.box((c[0], DEEP * 0.6, BED - 2.4), (7, 2.4, 4.6), "Frame_Gray")
    m.box((hand[0], DEEP * 0.6, hand[1]), (5, 2.0, 5), "Frame_Gray")
    put(m, f"Clock_{name}_Winding", mats, root)


CHANGES = ("1236", "3126", "3213", "1326", "6213")              # Beckett's table: 1 is the smallest bell, 6 the largest


def notes():
    """The chime barrel's three sets of five changes: (bell 0-3, hammer 0 or 1, place 0-75)."""
    out, seen = [], [0] * 4
    for c in range(15):
        for k, ch in enumerate(CHANGES[c % 5]):
            b = "1236".index(ch)
            out.append((b, seen[b] % 2, c * 5 + k))
            seen[b] += 1
    return out


def quarters(root, mats):
    """The chiming train. One turn of the great wheel plays 15 changes, an hour and a half of chimes."""
    turn = -1 / 75                                              # clockwise, for each step of the chime (5 steps to a change)
    great = pivot(root, "Turn_Quarter_Great", QUARTER, 0, "quarter", turn)
    a0 = 0.0
    r150, r20 = pair(QUARTER, SECOND_Q, 150, 20)
    r180, _ = pair(QUARTER, WIND_Q, 180, 12)
    m = Mesh()
    m.gear(180, r180, 6.6, 9.2, "Oxblood", "Steel", 6, 4.2, 1.7, a0, 1.7, face="Steel")
    m.gear(150, r150, 32.4, 35.4, "Oxblood", "Steel_Dark", 6, 4.0, 2.2, a0, 2.2)
    r = 9.4
    coil(m, r, 13.0, 30.6)
    m.lathe([(r + 0.9, 11.2), (r + 0.9, 13), (r - 1.6, 13), (r - 1.6, 11.2)][::-1], "Oxblood", 44, axis=(0, 1, 0))
    m.lathe([(r + 1.9, 30.6), (r + 1.9, 32.2), (3, 32.2), (3, 30.6)][::-1], "Oxblood", 44, axis=(0, 1, 0))
    spider(m, r, 12.0, 2.4, "Oxblood", 6, 30)
    m.lathe([(13.4, 35.4), (13.4, 51.6), (12.2, 51.6), (12.2, 35.4)][::-1], "Oxblood", 60, axis=(0, 1, 0))
    spider(m, 13, 50.6, 2.4, "Oxblood", 6)
    way = QUARTER - np.array([P(1924, 0)[0], P(0, 262)[1]])
    meet = math.degrees(math.atan2(-way[1], -way[0]))           # where a cam lets go of its lever: toward the levers' pin
    for b, h, place in notes():
        y = 36.6 + (b * 2 + h) * 1.85
        t = Mesh()
        cams(t, 13.3, 15.6, y, y + 1.3, 1, -1, "Steel_Dark", "Steel", 0, 0.05)
        ang = math.radians(meet + place * 360 / 75 + 0)          # the wheel turns clockwise, so later notes sit counter-clockwise
        c, s = math.cos(ang), math.sin(ang)
        m.join(t, lambda v: np.c_[v[:, 0] * c - v[:, 2] * s, v[:, 1], v[:, 0] * s + v[:, 2] * c])
    arbor(m, -3.4, DEEP + 2.0, 1.9)
    m.gear(30, pair(QUARTER, LOCK_Q, 30, 40)[0], -4.9, -3.3, "Bronze_Bush", "Bronze_Bush", 0, at=a0)
    put(m, "Clock_Quarter_Great", mats, great)

    at = follow(QUARTER, SECOND_Q, 150, 20, a0)
    s = -turn * 150 / 20
    o = pivot(root, "Turn_Quarter_Second", SECOND_Q, 0, "quarter", s)
    m = Mesh().gear(20, r20, 31.6, 36.2, "Steel", "Steel", 0, at=at)
    r90, r15 = pair(SECOND_Q, THIRD_Q, 90, 15)
    m.gear(90, r90, 27.6, 29.6, "Oxblood", "Steel_Dark", 5, 1.7, 1.0, at)
    arbor(m, 24, DEEP + 1.6, 1.0)
    put(m, "Clock_Quarter_Second", mats, o)

    at3 = follow(SECOND_Q, THIRD_Q, 90, 15, at)
    t3 = -s * 6
    o = pivot(root, "Turn_Quarter_Third", THIRD_Q, 0, "quarter", t3)
    m = Mesh().gear(15, r15, 27.0, 30.2, "Steel", "Steel", 0, at=at3)
    crown(m, 5.0, 33.2, 80, "Oxblood", "Steel")
    arbor(m, 25, DEEP + 1.4, 0.8)
    stop_arm(m, DEEP - 5, 6.4)
    put(m, "Clock_Quarter_Third", mats, o)
    fly(root, mats, "Quarter", THIRD_Q, 33.2, t3 * 4, 30, 38, 1.1)

    r30, r40 = pair(QUARTER, LOCK_Q, 30, 40)
    at = follow(QUARTER, LOCK_Q, 30, 40, a0)
    o = pivot(root, "Turn_Quarter_Locking", LOCK_Q, 0, "quarter", -turn * 30 / 40)
    m = Mesh().gear(40, r40, -4.8, -3.6, "Oxblood", "Oxblood", 6, 0.8, 0.8, at, 0.8)
    gaps, n = [], 0
    for h in range(2):                                         # one turn in two hours
        for q in (1, 2, 3, 4):
            n += q
            gaps.append(n / 20 * 360)
    notched(m, 3.6, 5.0, -6.4, -5.0, gaps, "Oxblood", 7.0)
    m.drum(1.3, -7.2, -3.0, "Bronze_Bush", 24)
    m.drum(0.7, -8.0, 2.0, "Steel", 16)
    put(m, "Clock_Quarter_Locking", mats, o)

    winding(root, mats, "Quarter", QUARTER, WIND_Q, HAND_Q, 180, 150, 12, a0, 1)

    m = Mesh()
    for y in (2.2, DEEP - 1.1):
        bush(m, QUARTER, y, 3.0, 3.2)
    for c, ys, r in ((SECOND_Q, (24, DEEP - 1.1), 1.7), (THIRD_Q, (26, DEEP - 1.1), 1.5)):
        for y in ys:
            bush(m, c, y, r, 2.3)
    m.box((SECOND_Q[0], 24, BED - 1.2), (12, 2.4, 2.4), "Frame_Gray")
    m.box((THIRD_Q[0], 26, 6.6), (7, 2.4, 3), "Frame_Gray")
    c = P(1924, 262)
    m.drum(1.0, 34, DEEP + 1, "Steel", 16, c)
    for y in (34.6, DEEP - 1):
        m.box((c[0], y, c[1] - 1.4), (5, 1.6, 5), "Frame_Gray")
    put(m, "Clock_Quarter_Bushes", mats, root)

    # Eight levers, two for each bell
    for b in range(4):
        for h in range(2):
            y = 37.2 + (b * 2 + h) * 1.85
            o = pivot(root, f"Lift_Quarter_Lever_{b + 1}{'AB'[h]}", c, 0, None, 0)
            m = Mesh()
            e = P(1722, 246) - c
            m.slab([[1.4, -1.1], [1.4, 1.1], [-8, 1.2], e + [0, 0.9], e + [-1.3, 0.2], e + [0, -0.8], [-8, -1.2]], -y - 0.45, -y + 0.45, "Oxblood")
            m.slab([e + [-1.4, -0.9], e + [1.6, -0.9], e + [1.6, 0.9], e + [-1.4, 0.9]], -y - 0.6, -y + 0.6, "Steel")
            m.drum(1.7, y - 0.6, y + 0.6, "Oxblood", 20)
            put(m, f"Clock_Quarter_Lever_{b + 1}{'AB'[h]}", mats, o)


# ---------------------------------------------------------------- the going train

def going(root, mats):
    """The timekeeper. Its unit is one hour; the great wheel turns clockwise once in 225 minutes."""
    per = -60 / 225
    great = pivot(root, "Turn_Going_Great", GOING, 0, "going", per)
    a0 = 0.0
    r180, r12 = pair(GOING, FIFTEEN, 180, 12)
    m = Mesh().gear(180, r180, 47.0, 49.6, "Oxblood", "Steel_Dark", 6, 3.4, 1.7, a0, 2.0)
    ratchet_ring(m, 10.8, 45.4, 46.8, 60, "Steel_Dark")
    r = 11.3
    coil(m, r, 34.6, 44.6, 0.5)
    m.lathe([(r + 0.9, 33.2), (r + 0.9, 34.6), (r - 1.4, 34.6), (r - 1.4, 33.2)][::-1], "Oxblood", 44, axis=(0, 1, 0))
    m.lathe([(r + 0.9, 44.6), (r + 0.9, 45.4), (3, 45.4), (3, 44.6)][::-1], "Oxblood", 44, axis=(0, 1, 0))
    spider(m, r, 34, 2.2, "Oxblood", 6, 30)
    arbor(m, 2, DEEP + 1.4, 1.4)
    m.gear(20, pair(GOING, DAY, 20, 128)[0], 4.4, 6.8, "Steel", "Steel", 0, at=a0)
    put(m, "Clock_Going_Great", mats, great)

    at = follow(GOING, FIFTEEN, 180, 12, a0)
    s = -per * 180 / 12                                        # 4 turns an hour
    o = pivot(root, "Turn_Going_Fifteen", FIFTEEN, 0, "going", s)
    m = Mesh().gear(12, r12, 46.4, 50.2, "Steel", "Steel", 0, at=at)
    r120, p1 = pair(FIFTEEN, MIDDLE, 120, 12)
    m.gear(120, r120, 51.0, 52.2, "Brass", "Brass", 5, 1.2, 0.7, at, 0.6)
    m.slab(snail(1.5, 2.6), -43.8, -42.6, "Steel")
    arbor(m, 31, DEEP + 0.8, 0.7)
    put(m, "Clock_Going_Fifteen", mats, o)

    at = follow(FIFTEEN, MIDDLE, 120, 12, at)
    s = -s * 10
    o = pivot(root, "Turn_Going_Middle", MIDDLE, 0, "going", s)
    m = Mesh().gear(12, p1, 50.6, 52.6, "Steel", "Steel", 0, at=at)
    r90, p2 = pair(MIDDLE, SCAPE, 90, 12)
    m.gear(90, r90, 53.2, 54.2, "Brass", "Brass", 5, 0.8, 0.5, at, 0.45)
    arbor(m, 31, DEEP + 0.6, 0.45)
    put(m, "Clock_Going_Middle", mats, o)

    at = follow(MIDDLE, SCAPE, 90, 12, at)
    s = -s * 90 / 12                                           # 300 turns an hour: one every 12 seconds
    assert abs(s - 300) < 1e-6, s
    o = pivot(root, "Turn_Going_Escape", SCAPE, 0, "going", s)
    m = Mesh().gear(12, p2, 52.8, 54.6, "Steel", "Steel", 0, at=at)
    escape_wheel(m)
    arbor(m, 31, SCAPE_Y + 2.2, 0.35)
    m.lathe([(3.6, 30.0), (3.6, 30.3), (2.3, 30.3), (2.3, 30.0)][::-1], "Brass", 40, axis=(0, 1, 0))
    spider(m, 2.5, 30.2, 0.4, "Brass", 4)
    for i in range(12):
        t = math.radians(30 * i)
        m.box((3.1 * math.cos(t), 29.95, 3.1 * math.sin(t)), (0.5, 0.06, 0.1), "Black", axes=[(math.cos(t), 0, math.sin(t)), (0, 1, 0), (-math.sin(t), 0, math.cos(t))])
    # the escapement's own fan, which softens each step
    m.box((0, 49.2, 0), (24, 0.08, 1.9), "Steel_Dark", axes=[(math.cos(1.2), 0, math.sin(1.2)), (0, 1, 0), (-math.sin(1.2), 0, math.cos(1.2))])
    m.drum(0.9, 48.4, 50.0, "Brass", 20)
    put(m, "Clock_Going_Escape", mats, o)

    at = follow(GOING, HOUR, 180, 48, a0)
    r48 = pair(GOING, HOUR, 180, 48)[1]
    o = pivot(root, "Turn_Going_Hour", HOUR, 0, "going", 1.0)
    m = Mesh().gear(48, r48, 46.4, 50.2, "Steel", "Steel", 5, 1.3, 0.6, at)
    crown(m, 10.4, 12.8, 120, "Oxblood", "Steel", 6)
    for k in (0, 1, 2, 3):                                     # snail that lets off the quarters
        m.slab(snail(1.8, 2.9, 90 * k, 90), -4.2, -3.0, "Oxblood")
    arbor(m, -4.4, DEEP + 1.0, 1.2)
    put(m, "Clock_Going_Hour", mats, o)

    at = follow(GOING, DAY, 20, 128, a0)
    r128 = pair(GOING, DAY, 20, 128)[1]
    o = pivot(root, "Turn_Going_Day", DAY, 0, "going", -per * 20 / 128)
    m = Mesh().gear(128, r128, 5.0, 6.4, "Brass", "Brass", 5, 1.2, 0.8, at, 0.7)
    dial_plate(m, 5.6, 3.7, -3.4, 24, "XII I II III IV V VI VII VIII IX X XI".split() * 2, 24)
    arbor(m, -4.6, 31, 0.7)
    put(m, "Clock_Going_Day_Dial", mats, o)

    # A small dial showing the minutes, geared to turn once an hour
    o = pivot(root, "Turn_Going_Minute_Dial", P(885, 310), 0, "going", 1.0)
    m = Mesh()
    dial_plate(m, 5.6, 4.0, -3.4, 60, [str(5 * i) if i else "60" for i in range(12)], 12, 0)
    spider(m, 4.2, -2.9, 1.1, "Oxblood", 5)
    m.lathe([(4.15, -3.3), (4.15, -2.6), (2.7, -2.6), (2.7, -3.3)][::-1], "Oxblood", 40, axis=(0, 1, 0))
    m.drum(1.3, -4.2, -2, "Bronze_Bush", 20)
    arbor(m, -5, 31, 0.6)
    put(m, "Clock_Going_Minute_Dial", mats, o)

    m = Mesh()
    for c, r, ys in ((GOING, 2.2, (31, DEEP - 1.1)), (FIFTEEN, 1.3, (31, DEEP - 1.1)), (HOUR, 1.9, (4, DEEP - 1.1)), (MIDDLE, 0.9, (31, DEEP - 0.6))):
        for y in ys:
            bush(m, c, y, r, 2.0)
    for c in (P(885, 310), DAY):
        m.drum(1.5, -1.6, 0.6, "Bronze_Bush", 20, c)
    m.box((HOUR[0], 4, BED - 1.4), (9, 2.0, 3.0), "Frame_Gray")
    m.box((SCAPE[0], 31, SCAPE[1] - 1.7), (2.0, 1.4, 5.2), "Frame_Gray")
    m.box((SCAPE[0], DEEP - 0.6, SCAPE[1] - 1.7), (2.0, 1.2, 5.2), "Frame_Gray")
    m.rod((GOING[0], 3, GOING[1]), (GOING[0], 3, 8), 0.7, "Frame_Gray")
    put(m, "Clock_Going_Bushes", mats, root)


def dial_plate(m, r1, r0, y, marks, labels, count, arms=4):
    m.lathe([(r1, y), (r1, y + 0.35), (r0, y + 0.35), (r0, y)][::-1], "Brass", 60, axis=(0, 1, 0))
    for i in range(marks):
        t = math.radians(90 - 360 * i / marks)
        q = r1 - 0.28
        m.box((q * math.cos(t), y - 0.02, q * math.sin(t)), (0.4, 0.08, 0.09), "Black", axes=[(math.cos(t), 0, math.sin(t)), (0, 1, 0), (-math.sin(t), 0, math.cos(t))])
    for i, s in enumerate(labels):
        t = -math.radians(360 * i / count)
        v, f = words(s, None, 0.95 if count == 12 else 0.8, 0.06, 0.85)
        x, z = v[:, 0], v[:, 2] + r1 - 1.35
        m.add(np.c_[x * math.cos(t) - z * math.sin(t), v[:, 1] + y - 0.03, x * math.sin(t) + z * math.cos(t)], f, "Black")
    for i in range(arms):
        t = math.radians(45 + 90 * i)
        m.box((r0 / 2 * math.cos(t), y + 0.2, r0 / 2 * math.sin(t)), (r0 + 0.2, 0.3, 0.7), "Brass", axes=[(math.cos(t), 0, math.sin(t)), (0, 1, 0), (-math.sin(t), 0, math.cos(t))])


def snail(r0, r1, a=0, span=360):
    t = np.linspace(0, 1, max(6, int(span / 12)))
    q = np.radians(a + span * t)
    rr = r0 + (r1 - r0) * t
    pts = np.c_[rr * np.cos(q), rr * np.sin(q)]
    return pts if span == 360 else np.vstack([[(0, 0)], pts])


# Beckett's figure 24, measured from the middle of the escape wheel, scaled so that the pallets' pins
# stand as far above it as on his plan.
FIG = (PIVOT[1] - SCAPE[1]) / (480 - 206)


def fig(x, y):
    return np.array([(x - 318) * FIG, (480 - y) * FIG])


LEG = 6.0                                                      # inches: "equidistant and 6 inches long"
STOP_RIGHT, STOP_LEFT = 25.0, 145.0                            # where a leg rests, degrees
FRONT, BACK = SCAPE_Y - 0.9, SCAPE_Y + 0.9                     # the two three-legged wheels


def escape_wheel(m):
    """The double three-legged escape wheel: two sets of legs, with three lifting pins between them."""
    for y, a in ((FRONT, STOP_RIGHT), (BACK, STOP_RIGHT + 60)):
        for i in range(3):
            t = math.radians(a + 120 * i)
            c, s = math.cos(t), math.sin(t)
            leg = np.array([[0.2, -0.75], [LEG * 0.55, -0.42], [LEG, -0.28], [LEG, 0.02], [LEG * 0.5, 0.12], [0.2, 0.65]])
            m.slab(leg @ np.array([[c, s], [-s, c]]), -y - 0.17, -y + 0.17, "Steel")
        m.drum(0.85, y - 0.17, y + 0.17, "Steel", 24)
    for i in range(3):
        t = math.radians(STOP_RIGHT + 5 + 120 * i)
        m.drum(0.17, FRONT, BACK, "Steel", 10, (0.55 * math.cos(t), 0.55 * math.sin(t)))


def pendulum(root, mats):
    """The pendulum and its two gravity arms. Everything here swings from the suspension point."""
    # The bracket built into the west wall
    m = Mesh()
    x, z = PIVOT
    wall = DEEP + 29
    for s in (-1, 1):
        m.add([(x + s * 4.4 - 0.6, y, h) for y, h in ((wall, z + 5), (57, z + 5), (57, z + 1.5), (68, z - 1), (wall, z - 8))]
              + [(x + s * 4.4 + 0.6, y, h) for y, h in ((wall, z + 5), (57, z + 5), (57, z + 1.5), (68, z - 1), (wall, z - 8))],
              [[0, 1, 2, 3, 4], [9, 8, 7, 6, 5]] + [[(i + 1) % 5, i, 5 + i, 5 + (i + 1) % 5] for i in range(5)], "Frame_Gray")
    m.box((x, 60.5, z + 3.4), (8.4, 4.2, 3.2), "Frame_Gray")
    m.box((x, 60.5, z + 1.2), (3.6, 3.0, 1.6), "Steel")
    for s in (-1, 1):
        m.drum(0.42, 56, 63, "Steel", 14, (x + s * 0.8, z + 0.2))
    put(m, "Clock_Pendulum_Bracket", mats, root)

    o = pivot(root, "Swing_Pendulum", PIVOT, 0, None, 0)
    m = Mesh()
    y = SCAPE_Y + 3.4
    m.box((0, y, -2.4), (3.0, 1 / 30, 5.0), "Steel")           # the spring: 3 in wide, a 60th of an inch thick (drawn thicker)
    m.box((0, y, -5.6), (3.4, 1.4, 1.6), "Steel")
    long = 156.0                                               # 13 ft from spring to center of swing
    m.lathe([(0.85, -long - 6), (0.85, -6), (0.001, -6), (0.001, -long - 6)][::-1], "Steel_Dark", 18, (0, y, 0))
    tube = -56
    m.lathe([(1.75, -long + 6), (1.75, tube), (0.9, tube), (0.9, -long + 6)][::-1], "Zinc", 24, (0, y, 0))
    m.lathe([(4.6, tube), (4.6, tube + 0.7), (0.9, tube + 0.7), (0.9, tube)][::-1], "Bronze_Bush", 32, (0, y, 0))     # the shelf for the pennies
    for i, (a, b) in enumerate(((2.6, 0), (2.6, 0), (2.5, 95), (2.5, 95), (2.6, 190), (2.4, 280))):
        t = math.radians(b)
        m.lathe([(0.6, 0), (0.6, 0.075), (0.001, 0.075), (0.001, 0)][::-1], "Copper_Penny", 20, (a * math.cos(t) + 0.1 * (i % 2), y + a * math.sin(t), tube + 0.7 + 0.08 * (i % 2)))
    # the bob: a cast-iron cylinder with a domed top, about 4 cwt
    m.lathe([(6.0, -long - 9), (6.0, -long + 8), (5.2, -long + 9.6), (2.0, -long + 10.6), (0.9, -long + 10.6), (0.9, -long - 9)][::-1], "Frame_Gray", 40, (0, y, 0))
    m.lathe([(1.6, -long - 11), (1.6, -long - 9.0), (0.001, -long - 9.0), (0.001, -long - 11)][::-1], "Steel", 6, (0, y, 0))
    m.box((0, y - 1.7, -(PIVOT[1] - fig(0, 752)[1] - SCAPE[1])), (1.2, 1.8, 2.4), "Steel")       # where the arms touch
    put(m, "Clock_Pendulum_Rod", mats, o)

    base = PIVOT - SCAPE
    for name, sx, stop, y in (("Right", 1, FRONT, 0), ("Left", -1, BACK, 0)):
        o = pivot(root, f"Swing_Arm_{name}", PIVOT, 0, None, 0)
        m = Mesh()
        a = math.radians(STOP_RIGHT if sx > 0 else STOP_LEFT)
        block = np.array([(LEG + 0.25) * math.cos(a), (LEG + 0.25) * math.sin(a)]) - base
        top = np.array([sx * 0.8, 0.2])
        foot = np.array([sx * 1.71, fig(318, 752)[1]]) - base      # touched when the pendulum is 1.375 degrees out
        inner = np.array([sx * 0.72, -0.05]) - base
        yy = SCAPE_Y
        m.bar([top, block], 1.0, -yy - 0.3, -yy + 0.3, "Steel")
        m.bar([block, block * 0.6 + foot * 0.4, foot], 0.75, -yy - 0.28, -yy + 0.28, "Steel")
        m.bar([block, inner], 0.7, -yy - 0.25, -yy + 0.25, "Steel")
        m.drum(0.75, yy - 0.5, yy + 0.5, "Steel", 20, top)
        lo, hi = sorted((yy, stop + (0.3 if stop > yy else -0.3)))
        m.box((block[0], (lo + hi) / 2, block[1] - 0.15), (0.6, hi - lo, 1.1), "Bronze_Bush")
        m.drum(0.45, yy - 0.3, SCAPE_Y + 3.0, "Bronze_Bush", 14, foot)
        put(m, f"Clock_Arm_{name}", mats, o)


# ---------------------------------------------------------------- the levers in front, the ropes and the winder

def levers(root, mats):
    """The long levers across the front that let the two striking trains go, seen on every photo of the clock."""
    m = Mesh()
    F = lambda px, py: np.array([(px - 1055) / 11.55, 11.5 - (py - 552) / 11.55 + 1.0])       # from a straight-on photo
    red = "Oxblood"
    m.bar([F(497, 392), F(700, 418), F(935, 450), F(1310, 498)], 1.7, 1.2, 2.0, red)
    m.bar([F(940, 610), F(1145, 502), F(1270, 455)], 1.5, 2.2, 3.0, red)
    m.bar([F(1385, 436), F(1700, 428), F(2010, 430)], 1.7, 1.2, 2.0, red)
    for c, r in ((F(648, 456), 2.3), (F(1273, 470), 3.0), (F(1494, 478), 2.7)):
        m.drum(r, -2.6, -1.4, red, 28, c)
        m.drum(0.9, -4.0, 2, "Steel", 20, c)
    for px, dy in ((672, 0), (1465, 0)):                       # weighted tails hanging in front
        a, b = F(px, 420), F(px - 22 if px < 900 else px + 6, 706 if px < 900 else 752)
        w = np.array([1, 0])
        m.slab([a - w * 0.7, b - w * 1.5, b + w * 1.5, a + w * 0.7], 4.4, 5.1, red)
        m.drum(0.6, -5.6, -1, "Steel", 14, a + [0, -0.6])
    for c in (F(935, 450), F(1148, 502), F(350, 543), F(237, 603), F(658, 580), F(1455, 600)):
        m.drum(1.0, -4.0, -1, "Bronze_Bush", 20, c)
    m.bar([F(190, 545), F(420, 542)], 1.4, 1.4, 2.2, red)
    m.bar([F(218, 420), F(245, 560)], 1.3, 1.6, 2.4, red)
    for c in (F(765, 480), F(1360, 495)):                      # small curved hooks
        m.bar(spline([c + [-0.6, 1.4], c, c + [0.3, -4], c + [-0.2, -8.0]], 14), 0.55, 0.6, 1.1, red)
    put(m, "Clock_Levers", mats, root)


def ropes(root, mats):
    """The weights' ropes and pulleys below the clock, as on the plan."""
    m = Mesh()
    for x0, x1, c, r, y, bar, wide in ((384, 670, 525, 14.8, 27, 9.7, 15), (917, 1147, 1031, 11.9, 40, 11.3, 11), (1392, 1678, 1532, 14.8, 22, 9.4, 15)):
        cx, cz = P(c, 600 if r > 13 else 574)
        a, b = P(x0, 0)[0], P(x1, 0)[0]
        drop = 78                                              # hung lower than on the plan, which had to fit its page
        zc = cz - drop
        t = np.linspace(math.pi, 2 * math.pi, 22)
        path = np.vstack([[(a, y, 0.3 if r < 13 or a < -20 and False else 16)], np.c_[cx + r * np.cos(t), np.full(22, y), zc + r * np.sin(t)], [(b, y, 16)]])
        m.tube(path, 0.3, "Rope", 8)
        m.lathe([(r + 0.5, y - 1.4), (r - 0.3, y - 0.5), (r - 0.3, y + 0.5), (r + 0.5, y + 1.4), (r - 1.6, y + 1.4), (r - 1.6, y - 1.4)][::-1], "Oxblood", 44, (cx, 0, zc), (0, 1, 0))
        for i in range(5):
            q = math.radians(72 * i + 18)
            m.box((cx + r * 0.48 * math.cos(q), y, zc + r * 0.48 * math.sin(q)), (r * 0.92, 0.9, 1.5), "Oxblood", axes=[(math.cos(q), 0, math.sin(q)), (0, 1, 0), (-math.sin(q), 0, math.cos(q))])
        m.drum(1.4, y - 2.6, y + 2.6, "Steel", 18, (cx, zc))
        for s in (-1, 1):
            m.slab([(cx - 1.6, zc + 2), (cx + 1.6, zc + 2), (cx + 1.6, zc - r - 6), (cx - 1.6, zc - r - 6)], -y - s * 2.0 - 0.35, -y - s * 2.0 + 0.35, "Frame_Gray")
        # the weight: iron discs stacked on a rod
        for i in range(7 if r > 13 else 3):
            top = zc - r - 6 - i * 4.2
            m.lathe([(wide / 2, top - 4.0), (wide / 2, top - 0.2), (0.001, top - 0.2), (0.001, top - 4.0)][::-1], "Steel_Dark", 36, (cx, y, 0))
    put(m, "Clock_Weights", mats, root)


def winder(root, mats):
    """The electric winder of 1913, painted green, standing under the clock. Simplified."""
    m = Mesh()
    g = "Winder_Green"
    F = lambda px: (px - 1055) / 11.55
    for px in (585, 1540):
        x = F(px)
        m.box((x, 26, -30.5), (5, 78, 2.6), g)
    for s in (-5.2, 5.2):
        m.box((F(1050) + s, 14, -30.5), (4, 40, 2.6), g)
    m.box((F(1050), 10, -28.4), (17, 18, 2.2), g)
    for i, r in enumerate((8.0, 9.6, 9.6, 10.6, 9.6, 9.6, 8.0)):
        x = F(1050) - 6 + i * 2
        m.lathe([(r, -0.5), (r, 0.5), (2, 0.5), (2, -0.5)][::-1], "Steel_Dark" if i % 2 else "Black", 36, (x, 10, -17), (1, 0, 0))
    t = Mesh().gear(64, 10.6, -0.9, 0.9, "Steel_Dark", "Steel", 0, 3)
    m.join(t, lambda v: np.c_[v[:, 1] + F(1050), v[:, 0] + 10, v[:, 2] - 17])
    m.rod((F(1050) - 12, 10, -17), (F(1050) + 12, 10, -17), 1.3, "Steel")
    for s in (-1, 1):
        m.box((F(1050) + s * 8.6, 10, -21), (1.6, 6, 14), g)
    m.lathe([(6.4, -8), (6.4, 8), (5.2, 9.4), (0.001, 9.4), (0.001, -9.4), (5.2, -9.4)][::-1], g, 32, (F(1050), 46, -21), (1, 0, 0))
    m.box((F(1050), 46, -28), (17, 13, 2.4), g)
    m.rod((F(1050), 20, -17), (F(1050), 40, -21), 1.0, "Steel")
    # wooden cover over the shaft, cut short here so the pendulum and weights show
    put(m, "Clock_Winder", mats, root)


def leading_off(root, mats, up, centers):
    """The rod from the clock to the four dials, and the beams and gears overhead. `up` is the height of the
    dials' centers in clock inches; centers lists each dial's rod end (x, y) in clock inches."""
    top = np.array([P(1165, 0)[0] - (up - HOUR[1]) * 0.297 + 0.6, 0.0, up])
    y = 4.5
    a = np.array([HOUR[0] - 1.6, y, HOUR[1] + 10.4])
    top[1] = y
    d = top - a
    n = float(np.linalg.norm(d))
    d /= n
    tilt = math.atan2(d[0], d[2])
    o = empty("Turn_Dial_Rod", (0, 0, 0), None, 0.05)
    o.parent = root
    o.location = a * IN
    o.rotation_euler = (0, tilt, 0)
    SPIN.append(["Turn_Dial_Rod", "going", 1.0, [0, 1, 0]])
    m = Mesh()
    m.lathe([(1.0, -3), (1.0, n + 7), (0.001, n + 7), (0.001, -3)][::-1], "Oxblood", 16)
    level_wheel(m, 10.4, 0.0, 120, "Oxblood", "Steel")
    level_wheel(m, 6.6, n + 6.6, 90, "Oxblood", "Steel_Dark")      # above the level rods, so they turn as the hands do
    put(m, "Motion_Dial_Rod", mats, o)

    g = "Frame_Gray"
    m = Mesh()                                                 # two beams across the room, east to west
    beams(m, top[0], up, -121, -6)
    put(m, "Motion_Front_Beams", mats, root)                   # the half that hides the clock from the front
    m = Mesh()
    beams(m, top[0], up, -6, 86)
    for yy in (y - 14, y + 14):
        m.box((top[0], yy, up - 15), (26, 4, 5), g)
        for s in (-1, 1):
            m.hull_strip([[(top[0] + s * (k + e), yy + f, z) for e, f in ((-1.1, -1.1), (1.1, -1.1), (1.1, 1.1), (-1.1, 1.1))] for k, z in ((11, up - 12), (2.6, up + 13))], g)
        m.box((top[0], yy, up + 13.4), (8, 3, 2.4), g)
        m.box((top[0], yy, up), (13, 2.4, 3.6), g)
    m.rod((top[0], y - 16, up + 13.4), (top[0], y + 16, up + 13.4), 0.9, "Steel")
    put(m, "Motion_Beams", mats, root)

    for (name, cx, cy, ax) in centers:                         # a level rod to each dial
        s = np.array([top[0], y, up])
        e = np.array([cx, cy, up])
        v = e - s
        L = float(np.linalg.norm(v))
        o = empty(f"Turn_Dial_Rod_{name}", (0, 0, 0), None, 0.05)
        o.parent = root
        o.location = s * IN
        o.rotation_euler = (0, 0, math.atan2(v[1], v[0]))
        SPIN.append([f"Turn_Dial_Rod_{name}", "going", -1.0, [1, 0, 0]])
        m = Mesh()
        m.lathe([(1.15, 8), (1.15, L), (0.001, L), (0.001, 8)][::-1], "Rail_Gray", 16, axis=(1, 0, 0))
        t = Mesh()
        t.gear(90, 6.6, -0.7, 0.7, "Oxblood", "Oxblood", 5, 1.4, 0.7)
        m.join(t, lambda q: np.c_[q[:, 1] + 9.0, q[:, 0], q[:, 2]])
        m.lathe([(1.7, 10.5), (1.7, 13), (0.001, 13), (0.001, 10.5)][::-1], "Bronze_Bush", 20, axis=(1, 0, 0))
        put(m, f"Motion_Rod_{name}", mats, o)


def beams(m, x0, up, y0, y1):
    for s in (-1, 1):
        x = x0 + s * 13
        m.box((x, (y0 + y1) / 2, up - 17), (0.9, y1 - y0, 11), "Frame_Gray")
        for z in (up - 22.3, up - 11.7):
            m.box((x, (y0 + y1) / 2, z), (6, y1 - y0, 0.9), "Frame_Gray")


def level_wheel(m, r, z, teeth, rim, tooth):
    """A bevel wheel lying level, on an upright rod, with its teeth facing down."""
    t = Mesh()
    crown(t, r, 0, teeth, rim, tooth, 6)
    m.join(t, lambda v: np.c_[v[:, 0], -v[:, 2], v[:, 1] + z])


def build(root, mats, up, centers):
    frame(root, mats)
    shaft(root, mats)
    striking(root, mats)
    quarters(root, mats)
    going(root, mats)
    pendulum(root, mats)
    levers(root, mats)
    ropes(root, mats)
    winder(root, mats)
    leading_off(root, mats, up, centers)
