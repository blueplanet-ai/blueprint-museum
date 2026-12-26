"""Big Ben, the four quarter bells, their hammers and the iron frame that holds them, in meters.

Big Ben's hammer follows the foundry's drawing of 1859 and figure 44 in Beckett's book."""

import math

import numpy as np

from shapes import Mesh, circle, empty, make, spline

# Big Ben's outline, measured on the foundry's drawing of 1859, for a mouth radius of 1: (radius, height)
OUTSIDE = [(0.955, 0.0), (1.0, 0.01), (0.99, 0.08), (0.966, 0.162), (0.915, 0.243), (0.83, 0.31), (0.738, 0.39), (0.662, 0.486), (0.61, 0.595), (0.573, 0.73),
           (0.555, 0.865), (0.547, 1.068), (0.545, 1.297), (0.53, 1.345), (0.445, 1.40), (0.32, 1.453), (0.12, 1.475), (0.001, 1.476)]
INSIDE = [(0.001, 1.36), (0.36, 1.33), (0.44, 1.28), (0.47, 1.15), (0.49, 0.90), (0.52, 0.70), (0.565, 0.55), (0.64, 0.42), (0.73, 0.28), (0.82, 0.14), (0.955, 0.0)]
BANDS = (0.075, 0.135, 0.315, 0.345, 0.388, 1.06, 1.085, 1.185, 1.22, 1.25)

# name, bell number, mouth radius, crown height, x, y, which way its hammers stand (degrees)
QUARTERS = [("1", 0.55, 3.15, 2.05, -2.05, 180), ("2", 0.60, 3.2, 2.05, 2.05, 180), ("3", 0.70, 3.3, -2.05, 2.05, 0), ("4", 0.90, 3.5, -2.0, -2.0, 0)]
BIG_R, BIG_LIP = 1.37, 0.868                                   # 9 ft across the mouth; its lip above the belfry floor
PX = 1.37 / 740                                                # the drawing's scale


def bell(r):
    m = Mesh()
    p = spline([(a, b) for a, b in OUTSIDE], 110)
    prof = []
    for a, b in p:
        for h in BANDS:
            if abs(b - h) < 0.011:
                a += 0.006
        prof.append((max(a, 0.001) * r, b * r))
    m.lathe(prof, "Bell_Bronze", 72, closed=False)
    m.lathe([(a * r, b * r) for a, b in INSIDE], "Bell_Rim", 72, closed=False)
    return m


def crack(m, r):
    """The crack of 1859 and the small square cut out of the lip to stop it, a quarter turn from the hammer.
    Its place around the bell is known only from that turn; its length here is a guess."""
    p = spline(OUTSIDE, 60)

    def at(deg, h):
        a = np.interp(h, [q[1] for q in p[8:]], [q[0] for q in p[8:]]) * r + 0.015
        t = math.radians(deg - 90)
        return [a * math.cos(t), a * math.sin(t), h * r]

    for lo, hi, half in ((0.065, 0.115, 1.5),):
        m.add(np.array([at(-half, lo), at(half, lo), at(half, hi), at(-half, hi)]), [(0, 1, 2, 3)], "Black")
    hs = np.linspace(0.115, 0.34, 10)
    wander = [0, 0.35, 0.1, 0.55, 0.4, 0.9, 0.75, 1.15, 1.0, 1.3]
    v, f = [], []
    for k, (h, d) in enumerate(zip(hs, wander)):
        w = 0.17 * (1 - k / 10)
        v += [at(d - w, h), at(d + w, h)]
        if k:
            f.append((2 * k - 2, 2 * k - 1, 2 * k + 1, 2 * k))
    m.add(np.array(v), f, "Black")
    return m


def hammer(r, size, back):
    """Hangs from a pin over the crown; the head rests just off the sound bow at +X. Origin on the pin.
    Turning it counter-clockwise (seen from the front) lifts the head away from the bell."""
    top = 1.60 * r
    m = Mesh()
    p = spline([(-back, 0.0), (-back * 0.4, 0.02), (0.0, 0.02), (0.42 * r, -0.03 * r), (0.80 * r, -0.32 * r), (0.92 * r, -0.80 * r), (1.10 * r, -1.25 * r), (1.19 * r, -1.44 * r)], 48)
    w = 0.055 * size
    for s in (-1, 1):
        m.bar(p, w * 1.6, s * w - w * 0.35, s * w + w * 0.35, "Bell_Frame")
    m.drum(w * 1.3, -w * 2.2, w * 2.2, "Steel_Dark", 20)
    e, n = p[-1], np.array([math.cos(0.25), math.sin(0.25)])
    hit = np.array([1.012 * r, -top + 0.12 * r])
    c = hit + n * 0.21 * size
    m.lathe([(0.15 * size, -0.205 * size), (0.165 * size, -0.17 * size), (0.165 * size, 0.17 * size), (0.15 * size, 0.205 * size), (0.001, 0.205 * size), (0.001, -0.205 * size)][::-1],
            "Steel_Dark", 28, (c[0], 0, c[1]), (n[0], 0, n[1]))
    m.bar([e, c], w * 1.6, -w * 1.35, w * 1.35, "Bell_Frame")
    return m


def big_hammer():
    """The hour hammer, traced from the 1859 drawing: a double arm with a cast-iron drum for a head. Origin on the pin."""
    m = Mesh()
    p = spline([(0, -3), (100, -12), (212, -32), (310, -75), (362, -157), (404, -307), (452, -427), (512, -557), (552, -627), (637, -777), (767, -967)], 60) * PX
    for s in (-1, 1):
        y = s * 0.235
        m.bar(p[p[:, 1] > -640 * PX], 0.085, y - 0.03, y + 0.03, "Bell_Frame")
        m.slab(np.array([(-878, 18), (-878, -20), (0, -50), (0, 45)]) * PX, y - 0.03, y + 0.03, "Bell_Frame")
        m.drum(0.105, y - 0.05, y + 0.05, "Steel_Dark", 28)
    m.bar(p[p[:, 1] < -560 * PX], 0.075, -0.05, 0.05, "Bell_Frame")            # the two arms meet in one shank
    m.box((590 * PX, 0, -700 * PX), (0.16, 0.53, 0.10), "Bell_Frame")
    m.drum(0.045, -0.33, 0.33, "Steel", 20)
    c, n = np.array([712, -867]) * PX, np.array([0.87, 0.49])
    prof = [(0.001, -0.31), (0.09, -0.30), (0.158, -0.262), (0.158, 0.262), (0.09, 0.30), (0.001, 0.31)]
    m.lathe(prof, "Steel_Dark", 36, (c[0], 0, c[1]), (n[0], 0, n[1]))
    m.lathe([(0.166, -0.07), (0.166, 0.07)], "Bell_Frame", 36, (c[0], 0, c[1]), (n[0], 0, n[1]))
    return m


def buffer(m, x, z):
    """The rubber-lined carriage that catches the hour hammer just before it would rest on the bell."""
    n, u = np.array([0.875, 0.485]), np.array([-0.485, 0.875])
    at = lambda a, b: np.array([x, z]) + (np.array([604, -646]) + n * a + u * b) * PX
    for s in (-1, 1):
        y = s * 0.31
        m.slab([at(-185, -44), at(185, -44), at(185, 44), at(-185, 44)], y - 0.025, y + 0.025, "Bell_Frame")
        for a in (60, 110, 160):
            for b in (-22, 22):
                q = at(a, b)
                m.drum(0.018, y + s * 0.0 - 0.045, y + 0.045, "Steel_Dark", 8, q)
        a, b = at(185, 0), np.array([2.95, z + 0.05])
        m.rod((a[0], y, a[1]), (b[0], y, b[1]), 0.03, "Bell_Frame")
    for a, col in ((-175, "Black"), (175, "Bell_Frame")):
        q = at(a, 0)
        m.box((q[0], 0, q[1]), (0.05, 0.64, 0.14), col, axes=[(n[0], 0, n[1]), (0, 1, 0), (u[0], 0, u[1])])
    m.box((2.95, 0, (z + 3.8) / 2), (0.10, 0.74, 3.8 - z), "Bell_Frame")


def build(mats, floor, rope):
    """rope: where the hour lever's rope comes up (x, y), and the quarter rods' (x, y) list."""
    root = empty("Bells", (0, 0, floor), None, 1)
    spots = []
    m = make(crack(bell(BIG_R), BIG_R), "Bell_Big_Ben", mats, root)
    m.location = (0, 0, BIG_LIP)
    pin, px = BIG_LIP + 1147 * PX, 138 * PX
    o = empty("Lift_Hammer_Hour", (0, 0, 0), None, 0.2)
    o.parent = root
    o.location = (px, 0, pin)
    make(big_hammer(), "Hammer_Hour", mats, o)     # the arm reaches 5 ft 4 in to the rope
    h = Mesh()                                                  # head stock and bolts
    h.box((0.07, 0, pin + 0.02), (0.73, 0.38, 0.22), "Bell_Frame")
    h.box((0.07, 0, pin + 0.45), (0.50, 0.30, 0.66), "Bell_Frame")
    buffer(h, px, pin)

    for name, r, crown, x, y, way in QUARTERS:
        z = crown - 1.52 * r
        b = make(bell(r), f"Bell_Quarter_{name}", mats, root)
        b.location = (x, y, z)
        top = crown + 0.08 * r
        for k, dy in enumerate((-0.30, 0.30)):
            o = empty(f"Lift_Hammer_{name}{'AB'[k]}", (0, 0, 0), None, 0.2)
            o.parent = root
            o.location = (x, y, top)
            o.rotation_euler = (0, 0, math.radians(way + dy * 80))
            make(hammer(r, 0.52 + 0.1 * r, 0.6), f"Hammer_{name}{'AB'[k]}", mats, o)
        h.lathe([(0.22, crown - 0.02), (0.2, crown + 0.35), (0.001, crown + 0.35), (0.001, crown - 0.02)][::-1], "Bell_Frame", 24, (x, y, 0))
        spots.append((x, y, crown + 0.3))
    make(h, "Belfry_Headstocks", mats, root)

    # The frame: four riveted iron legs that arch up to a square of girders, with a cross over Big Ben
    f = Mesh()
    top = 3.95
    for sx in (-1, 1):
        for sy in (-1, 1):
            pts = [(sx * 3.75, sy * 3.75, 0), (sx * 3.35, sy * 3.35, 1.5), (sx * 2.75, sy * 2.75, 2.7), (sx * 1.7, sy * 1.7, 3.6), (sx * 0.25, sy * 0.25, top)]
            p = spline(pts, 32)
            side = np.array([-sy, sx, 0]) / math.sqrt(2)
            for s in (-1, 1):
                beam(f, p + side * s * 0.15, side, 0.03, 0.44)
            for k in (-1, 1):                                    # flanges
                beam(f, p, side, 0.38, 0.035, k * 0.22)
            for q in p[1:-1]:
                for s in (-1, 1):
                    for k in (-0.17, 0.17):
                        f.box(q + side * s * 0.17 + np.array([0, 0, k]), (0.035, 0.035, 0.035), "Bell_Frame")
    for i, (a, b) in enumerate((((-3.4, -2.05), (3.4, -2.05)), ((-3.4, 2.05), (3.4, 2.05)), ((-2.05, -3.4), (-2.05, 3.4)), ((2.05, -3.4), (2.05, 3.4)), ((-3, 0), (3, 0)))):
        d = np.array([b[0] - a[0], b[1] - a[1]])
        L = np.hypot(*d)
        c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, top + 0.02 + 0.003 * i)
        size = (L, 0.03, 0.42) if d[0] else (0.03, L, 0.42)
        flange = (L, 0.3, 0.035) if d[0] else (0.3, L, 0.035)
        f.box(c, size, "Bell_Frame")
        for k in (-0.2, 0.2):
            f.box((c[0], c[1], c[2] + k), flange, "Bell_Frame")
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.box((sx * 3.75, sy * 3.75, 0.05), (0.9, 0.9, 0.1), "Bell_Frame")
    make(f, "Belfry_Frame", mats, root)

    w = Mesh()                                                   # wire ropes from the clock
    x, y = rope[0]
    low = rope[2] - floor
    w.tube([(x, y, low), (px - 1.626, 0.0, pin)], 0.012, "Rope", 8)
    for (name, r, crown, bx, by, way), (rx, ry) in zip(QUARTERS, rope[1]):
        a = math.radians(way)
        tail = (bx - 0.6 * math.cos(a), by - 0.6 * math.sin(a), crown + 0.08 * r)
        w.tube([(rx, ry, low), (rx, ry, -1.5)], 0.007, "Rope", 6)
        w.tube([(rx, ry, -1.5), (tail[0], tail[1], -1.4)], 0.007, "Rope", 6)
        w.tube([(tail[0], tail[1], -1.4), tail], 0.007, "Rope", 6)
    make(w, "Wires_Hammers", mats, root)
    return pin


def beam(m, path, side, w, h, up=0.0):
    p = np.asarray(path, float)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    n = np.cross(side, t)
    n *= np.sign(n[:, 2])[:, None] + (n[:, 2] == 0)[:, None]
    c = p + n * up
    m.hull_strip([[q + side * a * w / 2 + v * b * h / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, v in zip(c, n)], "Bell_Frame")
