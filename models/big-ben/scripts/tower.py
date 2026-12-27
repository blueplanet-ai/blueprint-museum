"""The Elizabeth Tower from the ground to the tip, in meters.

Zero is 42 m up, near the clock, so z here is the real height minus 42. Heights were measured on three photos whose
cameras were solved from known points (dial centers 55 m, tip 96.3 m); the stonework follows photos taken since
the restoration. One face is modeled and used four times."""

import math
import os

import numpy as np

from shapes import Mesh, arch, circle, empty, make, spline, words

DIAL = 13.0
R = 3.43                                                       # dial radius: 22 ft 6 in across
FLOOR, BELFRY, ROOF = 10.41, 18.2, 23.1
GROUND = -42.0
FACE = 6.55                                                    # the dial's plane, from the middle of the tower
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "UnifrakturCook-Bold.ttf")
SIDES = ("East", "North", "West", "South")                       # East faces the river and the camera


def four(mesh, name, mats, parent):
    """One mesh on all four sides."""
    first = make(mesh, f"{name}_{SIDES[0]}", mats, parent)
    out = [first]
    import bpy
    for i in (1, 2, 3):
        o = first.copy()
        o.name = f"{name}_{SIDES[i]}"
        bpy.context.scene.collection.objects.link(o)
        o.rotation_euler = (0, 0, i * math.pi / 2)
        o.location = (0, 0, 0.0007 * i)                         # so level tops never coincide at the corners
        out.append(o)
    return out


def ogee(u0, u1, z, rise, n=8):
    c = (u0 + u1) / 2
    h = c - u0
    t = np.linspace(0, 1, n)
    left = np.c_[u0 + h * t, z + rise * (0.62 * np.sin(np.pi / 2 * np.minimum(t * 1.45, 1)) + 0.38 * np.clip((t - 0.55) / 0.45, 0, 1) ** 2)]
    return np.vstack([left, np.c_[2 * c - left[::-1, 0], left[::-1, 1]][1:]])


def quatrefoil(m, c, r, w, d0, d1, mat):
    for k in range(4):
        a = math.radians(90 * k)
        m.bar(circle(r * 0.5, 10, (c[0] + r * 0.5 * math.cos(a), c[1] + r * 0.5 * math.sin(a)), math.degrees(a) - 125, math.degrees(a) + 125), w, d0, d1, mat)


def diamond(m, c, w, h, d0, d1, mat, bar=0.05, flower="Stone"):
    m.bar([(c[0], c[1] - h), (c[0] + w, c[1]), (c[0], c[1] + h), (c[0] - w, c[1])], bar, d0, d1, mat, True)
    quatrefoil(m, c, min(w, h) * 0.42, bar * 0.7, d0, d1, mat)
    m.slab(circle(min(w, h) * 0.18, 8, c), d0, d1 + 0.02, flower)


def gable(m, c, w, h, d0, d1, mat):
    m.slab([(c - w / 2, h[0]), (c + w / 2, h[0]), (c, h[1])], d0, d1, mat)


def finial(m, x, y, z, s, mat="Gold", cross=True):
    """A gilded knob with a small cross."""
    m.lathe([(0.02 * s, 0), (0.06 * s, 0.05 * s), (0.12 * s, 0.16 * s), (0.06 * s, 0.28 * s), (0.02 * s, 0.34 * s), (0.02 * s, 0.62 * s), (0.001, 0.62 * s)][::1], mat, 10, (x, y, z), closed=False)
    if cross:
        m.box((x, y, z + 0.5 * s), (0.22 * s, 0.05 * s, 0.05 * s), mat)
        m.box((x, y, z + 0.5 * s), (0.05 * s, 0.22 * s, 0.05 * s), mat)


WIDER = 0.8                                                    # how far the clock stage stands out from where it was first drawn


class Walls(Mesh):
    """Bricks that reach a corner of the tower meet the next side without sharing a plane."""

    def widen(self):
        """The clock stage is nearly 13 m across. Push out what has been drawn so far, and let the corners stretch
        to meet the next side."""
        for i, v in enumerate(self.v):
            v = np.array(v, float)
            more = np.interp(v[:, 2], [4.93, 5.6], [0.2, WIDER])
            out = np.clip((-v[:, 1] - 4.95) / 0.3, 0, 1)
            side = np.clip((np.abs(v[:, 0]) - 4.6) / 1.0, 0, 1)
            v[:, 0] += np.sign(v[:, 0]) * side * more
            v[:, 1] -= out * more
            self.v[i] = v

    def brick(self, *a):
        return super().brick(*a, corner=True)


# ---------------------------------------------------------------- the shaft

COURSES = ((-3.7, -5.4), (-12.9, -14.6), (-21.9, -24.8), (-30.5, -32.5))       # the carved bands: top and bottom
BAY = 1.17                                                     # seven narrow bays between the corner piers
BLIND = (-3, 0, 3)                                             # the bays without a window


def lower(mats, root):
    """The plain-looking part below the clock: seven bays on each side, five stages tall, between corner piers."""
    s, dark = Walls(), Walls()
    S = "Stone"
    wall, rib = 5.3, 5.52                                       # the bays stand back between the piers
    foot = -40.5                                                # the shafts run down to 1.5 m above the ground
    s.brick(-4.4, 4.4, foot, 5.2, wall - 0.5, wall, S)

    def pier(z0, z1, inner, d):
        for sx in (-1, 1):
            a, b = sorted((sx * inner, sx * d))
            s.brick(a, b, z0, z1, wall - 0.6, d, S)
            s.box((sx * (inner - 0.09), -(wall + d) / 2 - 0.02, (z0 + z1) / 2), (0.18, d - wall - 0.12, z1 - z0), S)
            us = np.linspace(inner + 0.06, d - 0.05, 4)
            for u in us:
                s.brick(sx * u - 0.045, sx * u + 0.045, z0, z1, d - 0.02, d + 0.075, S)
            for u0, u1 in zip(us, us[1:]):
                yield sx * (u0 + u1) / 2, (u1 - u0) / 2 - 0.045

    def panels(z0, z1, inner, d):
        """Pier faces: three tall panels a side, crossed by rows of tiny arches."""
        rows = [z1 - 0.95 - k * 1.95 for k in range(9) if z1 - 0.95 - k * 1.95 > z0 + 0.9]
        for c, h in pier(z0, z1, inner, d):
            for z in rows:
                s.bar(arch(c - h + 0.02, c + h - 0.02, z - 0.05, z, 0.2, 4)[1:-1], 0.055, d - 0.01, d + 0.055, S)
                s.brick(c - h, c + h, z + 0.21, z + 0.27, d - 0.01, d + 0.05, S)
            z = z1 - 0.12
            for e in (-1, 1):
                s.bar(circle(h * 0.42, 6, (c + e * h * 0.45, z - 0.12), 0, 180), 0.04, d - 0.01, d + 0.05, S)

    def string(z, inner, d, deep=0.2):
        """A molding that steps around the piers."""
        for k, (dz, out) in enumerate(((0.0, deep), (0.1, deep * 0.55), (-0.1, deep * 0.5))):
            s.brick(-inner, inner, z + dz - 0.055, z + dz + 0.055, wall - 0.1, rib + out, S)
            for sx in (-1, 1):
                a, b = sorted((sx * (inner - 0.2), sx * (d + out)))
                s.brick(a, b, z + dz - 0.05, z + dz + 0.06, wall - 0.1, d + out, S)

    def tracery(c, z0, z1, w):
        """The carved head of a bay, like lace: rings between two small arches."""
        s.bar(arch(c - w, c + w, z0, z0 + 0.12, 0.3, 5), 0.06, wall - 0.02, wall + 0.13, S)
        n = max(1, int((z1 - z0 - 0.45) / 0.34))
        for k in range(n):
            z = z0 + 0.55 + (k + 0.5) * (z1 - z0 - 0.6) / n
            s.bar(circle(0.13, 7, (c, z)), 0.055, wall - 0.02, wall + 0.11, S, True)
            for e in (-1, 1):
                s.bar([(c + e * 0.13, z), (c + e * w, z + 0.17)], 0.05, wall - 0.02, wall + 0.09, S)

    tops = [5.2] + [q[1] for q in COURSES]
    ends = [q[0] for q in COURSES] + [foot]
    for k, (top, end) in enumerate(zip(tops, ends)):
        low = k >= 3
        inner, d = (4.12, 6.16) if low else (4.3, 5.94)
        panels(end, top, inner, d)
        head = 1.55 if k == 0 else 1.25
        sill = end + 0.18
        mid = (top - head + sill) / 2
        for j in range(8):                                      # three thin shafts between neighboring bays
            u = (j - 3.5) * BAY
            for e, w, out in ((-0.27, 0.025, 0.07), (-0.16, 0.035, 0.12), (0, 0.05, 0.22), (0.16, 0.035, 0.12), (0.27, 0.025, 0.07)):
                if abs(u + e) < inner - 0.1:
                    s.brick(u + e - w, u + e + w, end, top - (0.6 if k == 0 else 0), wall - 0.02, wall + out, S)
            for z in np.arange(sill + 0.9, top - head, 1.55):   # little carved bosses up the shafts
                for e in (-0.085, 0.085):
                    if abs(u) < inner - 0.2:
                        s.box((u + e, -wall - 0.05, z), (0.075, 0.1, 0.075), S)
        for j in range(7):
            i = j - 3
            c = i * BAY
            w = 0.3
            tracery(c, top - head, top - (0.65 if k == 0 else 0.08), w)
            if i in BLIND:                                      # a blind panel with a small carved cross at half height
                s.brick(c - 0.03, c + 0.03, end, top - head + 0.1, wall - 0.02, wall + 0.08, S)
                for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    s.box((c + x * 0.15, -wall - 0.05, mid + z * 0.14), (0.17, 0.13, 0.17), S)
            else:                                               # a tall slit in two halves
                for z0, z1 in ((sill, mid - 0.1), (mid + 0.1, top - head)):
                    dark.slab(arch(c - 0.14, c + 0.14, z0, z1 - 0.12, 0.16, 4), wall - 0.05, wall + 0.012, "Dark_Opening")
                    for e in (-1, 1):
                        s.brick(c + e * 0.19 - 0.05, c + e * 0.19 + 0.05, z0, z1, wall - 0.02, wall + 0.15, S)
                    s.bar(arch(c - 0.16, c + 0.16, z1 - 0.14, z1 - 0.12, 0.17, 4), 0.07, wall - 0.02, wall + 0.13, S)
                s.brick(c - 0.2, c + 0.2, mid - 0.1, mid + 0.1, wall - 0.02, wall + 0.15, S)
                s.hull_strip([[(c + x * 0.24, -y, z) for x, y in ((-1, wall - 0.02), (1, wall - 0.02), (1, dd), (-1, dd))] for z, dd in ((end, wall + 0.24), (sill + 0.06, wall + 0.02))], S)

    for k, (z1, z0) in enumerate(COURSES):                      # the bands: every bay carries a pair of slanting leaves
        inner, d = (4.12, 6.16) if k == 3 else (4.3, 5.94)
        string(z1, inner, d)
        string(z0, inner, 6.16 if k == 2 else d)
        s.brick(-4.4, 4.4, z0, z1, wall - 0.1, wall + 0.05, S)
        for j in range(8):
            u = (j - 3.5) * BAY
            if abs(u) < inner:
                s.brick(u - 0.055, u + 0.055, z0, z1, wall, rib + 0.05, S)
        for j in range(7):
            c = (j - 3) * BAY
            n = max(3, round((z1 - z0 - 0.3) / 0.48))
            for q in range(n):
                z = z0 + 0.2 + (q + 0.5) * (z1 - z0 - 0.4) / n
                h = (z1 - z0 - 0.4) / n / 2
                e = 1 if q % 2 else -1
                s.bar(spline([(c - 0.42 * e, z - h), (c - 0.1 * e, z - h * 0.2), (c + 0.1 * e, z + h * 0.2), (c + 0.42 * e, z + h)], 4), 0.07, wall + 0.03, wall + 0.14, S)
                for x, y in ((-0.24 * e, 0.45), (0.24 * e, -0.45)):
                    s.bar(circle(0.1, 6, (c + x, z + y * h)), 0.05, wall + 0.03, wall + 0.12, S, True)
        for c, h in pier(z0, z1, inner, d):                     # the piers have their own small arches here
            z = z1 - 0.62
            s.bar(arch(c - h + 0.02, c + h - 0.02, z0 + 0.15, z, 0.34, 5), 0.07, d - 0.01, d + 0.08, S)
            quatrefoil(s, (c, z - 0.12), h * 0.55, 0.05, d - 0.01, d + 0.06, S)
            s.brick(c - 0.03, c + 0.03, z0 + 0.1, z - 0.45, d - 0.01, d + 0.05, S)

    # where the piers grow wider, 17 m up, each corner carries small gables
    for sx in (-1, 1):
        a, b = sorted((sx * 4.12, sx * 6.16))
        s.hull_strip([[(sx * x, -y, z) for x, y in ((u0, 5.7), (d, 5.7), (d, d), (u0, d))] for z, d, u0 in ((-24.8, 6.16, 4.12), (-24.1, 5.95, 4.3))], S)
        for c, w in ((sx * 4.45, 0.36), (sx * 5.85, 0.3)):
            s.slab([(c - w, -24.75), (c + w, -24.75), (c + w, -24.2), (c, -23.1), (c - w, -24.2)], 5.85, 6.3, S)
            s.bar([(c - w - 0.05, -24.25), (c, -23.05), (c + w + 0.05, -24.25)], 0.1, 5.85, 6.38, S)
            s.bar(arch(c - w * 0.6, c + w * 0.6, -24.7, -24.4, 0.4, 5), 0.06, 6.28, 6.35, S)
            for z in (-22.98, -22.75):
                s.box((c, -6.1, z), (0.16, 0.16, 0.16), S)

    # the deep pointed heads that lean out under the clock stage
    for j in range(8):
        u = (j - 3.5) * BAY
        if abs(u) < 4.2:
            s.hull_strip([[(u + e * w, -y, z) for e, y in ((-1, wall - 0.02), (1, wall - 0.02), (1, dd), (-1, dd))] for z, w, dd in ((3.75, 0.05, wall + 0.12), (4.15, 0.13, wall + 0.3), (4.95, 0.2, wall + 0.62))], S)
            s.box((u, -wall - 0.3, 3.95), (0.2, 0.18, 0.2), S)
    for j in range(7):
        a, b = (j - 3.5) * BAY + 0.14, (j - 2.5) * BAY - 0.14
        c = (a + b) / 2
        top = arch(a, b, 4.25, 4.25, 0.6, 6)[1:-1]
        n = len(top) // 2
        s.slab(np.vstack([top[:n + 1], [(c, 5.02), (a, 5.02)]]), wall + 0.1, wall + 0.55, S)
        s.slab(np.vstack([top[n:], [(b, 5.02), (c, 5.02)]]), wall + 0.1, wall + 0.55, S)
        s.bar(top, 0.07, wall + 0.35, wall + 0.62, S)

    # the foot: a carved band, a sloping ledge and a plain plinth, all stepping out around the corner piers
    inner, d = 4.0, 6.34
    string(foot, 4.12, 6.16, 0.24)
    steps = ((foot - 0.85, foot - 0.1, 0.0), (foot - 0.98, foot - 0.85, 0.1), (GROUND + 0.2, foot - 0.98, 0.22), (GROUND, GROUND + 0.2, 0.32))
    for z0, z1, out in steps:
        s.brick(-inner, inner, z0, z1, 4.6, 5.62 + out, S)
        for sx in (-1, 1):
            a, b = sorted((sx * inner, sx * (d + out)))
            s.brick(a, b, z0, z1, 4.6, d + out, S)
    mid = foot - 0.47
    for j in range(8):
        u = (j - 3.5) * BAY
        if abs(u) < inner:
            s.brick(u - 0.06, u + 0.06, foot - 0.85, foot - 0.1, 5.6, 5.76, S)
    for j in range(7):
        quatrefoil(s, ((j - 3) * BAY, mid), 0.25, 0.06, 5.6, 5.72, S)
    for sx in (-1, 1):
        for u in np.linspace(inner + 0.02, d - 0.02, 4):
            s.brick(sx * u - 0.05, sx * u + 0.05, foot - 0.85, foot - 0.1, d - 0.02, d + 0.09, S)
        for q in range(3):
            quatrefoil(s, (sx * (inner + (q + 0.5) * (d - inner) / 3), mid), 0.25, 0.055, d - 0.02, d + 0.08, S)
    four(s, "Tower_Shaft", mats, root)
    four(dark, "Tower_Slits", mats, root)


# ---------------------------------------------------------------- stone face

def face(mats, root):
    s, g, dark = Walls(), Walls(), Walls()
    S, G = "Stone", "Gold"

    # --- the corbels that carry the clock stage, 5.0 to 5.6
    for k, (z0, z1, d) in enumerate(((4.95, 5.15, 5.7), (5.15, 5.42, 5.86), (5.42, 5.62, 6.02))):
        s.brick(-d, d, z0, z1, 4.6, d, S)
    for u in np.linspace(-5.6, 5.6, 29):
        s.box((u, -5.9, 5.28), (0.2, 0.16, 0.16), S)

    # --- the arcade below the dial, 5.6 to 8.2
    s.brick(-5.75, 5.75, 5.6, 8.25, 4.4, 5.55, S)
    n = 9
    lines = np.linspace(-3.85, 3.85, n + 1)
    for u in lines:
        s.brick(u - 0.13, u + 0.13, 5.9, 7.75, 5.5, 5.8, S)
        s.brick(u - 0.17, u + 0.17, 5.62, 5.95, 5.5, 5.9, S)
        s.brick(u - 0.19, u + 0.19, 7.3, 7.5, 5.5, 5.92, S)
        s.hull_strip([[(u + e * w, -d, z) for e, d in ((-1, 5.5), (1, 5.5), (1, dd), (-1, dd))] for z, w, dd in ((5.35, 0.02, 5.75), (5.65, 0.15, 5.95))], S)
    for i in range(n):
        a, b = lines[i] + 0.13, lines[i + 1] - 0.13
        c = (a + b) / 2
        z = 7.35
        top = arch(a, b, z, z, 0.52, 7)
        s.slab(np.vstack([top[1:-1][:7], [(c, 8.1), (a, 8.1)]]), 5.5, 5.72, S)
        s.slab(np.vstack([top[1:-1][6:], [(b, 8.1), (c, 8.1)]]), 5.5, 5.72, S)
        s.bar(top[1:-1], 0.08, 5.6, 5.8, S)
        s.brick(c - 0.03, c + 0.03, 6.3, 7.8, 5.5, 5.62, S)
        for q0, q1 in ((a, c), (c, b)):
            s.bar(arch(q0 + 0.02, q1 - 0.02, 7.1, 7.25, 0.24, 5), 0.04, 5.53, 5.62, S)
        if i % 2 == 1:
            dark.brick(a + 0.02, b - 0.02, 6.3, 7.75, 5.5, 5.56, "Dark_Opening")
        s.brick(a, b, 6.2, 6.3, 5.5, 5.72, S)
        s.bar([(a + 0.06, 5.72), (b - 0.06, 5.72), (b - 0.06, 6.14), (a + 0.06, 6.14)], 0.05, 5.5, 5.62, S, True)
        quatrefoil(s, (c, 5.93), 0.15, 0.045, 5.5, 5.62, S)

    for sx in (-1, 1):
        us = np.linspace(4.0, 5.6, 4)
        for u0, u1 in zip(us, us[1:]):
            a, b = sorted((sx * u0, sx * u1))
            for z0, z1, rise in ((7.2, 7.4, 0.4), (6.1, 6.95, 0.0)):
                if rise:
                    s.bar(arch(a + 0.06, b - 0.06, 6.3, z1, rise, 6), 0.06, 5.5, 5.66, S, True)
            s.bar([(a + 0.08, 5.72), (b - 0.08, 5.72), (b - 0.08, 6.14), (a + 0.08, 6.14)], 0.05, 5.5, 5.62, S, True)
            s.brick(b - 0.05, b + 0.05, 5.65, 8.1, 5.5, 5.72, S)

    # --- string courses and the inscription, 8.2 to 8.9
    s.brick(-6.02, 6.02, 8.1, 8.28, 4.4, 5.96, S)
    s.brick(-5.75, 5.75, 8.28, 8.72, 4.4, 5.78, S)
    s.brick(-5.98, 5.98, 8.72, 8.9, 4.4, 5.92, S)
    v, f = words("Domine Saluam fac Reginam nostram Victoriam primam", FONT, 0.47, 0.05)
    v[:, 0] *= 8.1 / np.ptp(v[:, 0])
    v[:, 0] -= (v[:, 0].max() + v[:, 0].min()) / 2
    g.add(v + [0, -5.79, 8.36], f, G)
    for sx in (-1, 1):
        v, f = words("Laus Deo", FONT, 0.36, 0.05)
        s.add(v + [sx * 5.25, -5.79, 8.42], f, S)

    # --- the clock stage, 8.9 to 17.2
    w0, w1, z0, z1 = -4.12, 4.12, 8.9, 17.1
    ring = circle(R + 0.12, 64, (0, DIAL), 0, 360)
    for q in range(4):                                          # a square wall with a round hole
        i0 = q * 16
        arcpts = np.vstack([ring[i0:i0 + 16], ring[(i0 + 16) % 64][None]])
        sx, sz = ((1, 1), (-1, 1), (-1, -1), (1, -1))[q]
        cx, cz = (w1 if sx > 0 else w0), (z1 if sz > 0 else z0)
        first, last = arcpts[0], arcpts[-1]
        corner = [(0, cz), (cx, cz), (cx, DIAL)] if q in (0, 2) else [(cx, DIAL), (cx, cz), (0, cz)]
        s.slab(np.vstack([arcpts, corner]), 4.9, 5.72, S)
        assert first is not None and last is not None
    for r, wide, d, mat, mesh in ((R + 0.13, 0.12, 5.74, S, s), (R + 0.30, 0.2, 5.8, S, s), (R + 0.455, 0.045, 5.86, G, g)):
        mesh.bar(circle(r, 96, (0, DIAL)), wide, 5.6, d, mat, True)
    k = 3.98
    g.bar([(-k, DIAL - k), (k, DIAL - k), (k, DIAL + k), (-k, DIAL + k)], 0.05, 5.7, 5.8, G, True)
    g.bar([(-k + 0.16, DIAL - k + 0.16), (k - 0.16, DIAL - k + 0.16), (k - 0.16, DIAL + k - 0.16), (-k + 0.16, DIAL + k - 0.16)], 0.03, 5.7, 5.78, G, True)
    for sx in (-1, 1):                                          # gilded beasts and scrolls in the corners
        for sz in (-1, 1):
            c = np.array([sx * 3.2, DIAL + sz * 3.2])
            g.bar(circle(0.56, 32, c), 0.045, 5.7, 5.82, G, True)
            for q in range(4):
                a = math.radians(45 + 90 * q)
                dark.slab(circle(0.075, 10, c + np.array([math.cos(a), math.sin(a)]) * 0.36), 5.7, 5.74, "Panel_Blue")
            quatrefoil(g, c, 0.5, 0.035, 5.7, 5.8, G)
            beast(g, c, 0.30, G)
            for a, b in (((2.3, 3.55), 0), ((3.55, 2.3), 90)):
                p = np.array([sx * a[0], DIAL + sz * a[1]]) if isinstance(a, tuple) else None
                g.bar(circle(1, 24) * ([0.36, 0.2] if b == 0 else [0.2, 0.36]) + p, 0.03, 5.7, 5.79, G, True)
                dark.slab(circle(0.05, 8, p + np.array([0.0, 0.0])), 5.7, 5.74, "Panel_Blue")
                e = np.array([sx * 0.62, 0]) if b == 0 else np.array([0, sz * 0.62])
                g.bar([p - e * 0.6, p - e * 1.25, p - e * 1.9], 0.03, 5.7, 5.78, G)
                t = np.linspace(0, 1, 14)
                wave = np.c_[0.27 * (2 * t - 1), 0.1 * np.sin(2 * np.pi * t)]
                g.bar((wave if b == 0 else wave[:, ::-1]) + p, 0.05, 5.7, 5.8, G)

    # gilded shafts on each side of the dial
    for sx in (-1, 1):
        u = sx * 4.32
        s.brick(u - 0.2, u + 0.2, 8.5, 18.75, 5.0, 5.98, S)
        s.brick(u - 0.27, u + 0.27, 13.0, 13.25, 5.5, 6.06, S)
        for z in (8.55, 8.95, 17.3, 18.7):
            s.brick(u - 0.26, u + 0.26, z - 0.06, z + 0.06, 5.5, 6.04, S)
            g.brick(u - 0.265, u + 0.265, z + 0.06, z + 0.1, 5.5, 6.045, G)
        for i, z in enumerate(np.arange(9.15, 18.6, 0.2)):
            if abs(z - 13.1) < 0.2 or abs(z - 17.3) < 0.15:
                continue
            c = u + (0.085 if i % 2 else -0.085)
            g.box((c, -5.98, z), (0.19, 0.05, 0.08), G)
            g.box((c, -5.98, z), (0.08, 0.06, 0.19), G)
        for z, r in ((18.75, 0.2), (18.95, 0.24), (19.3, 0.33)):   # crowned top
            g.lathe([(r * 0.8, z - 0.08), (r, z), (r * 0.8, z + 0.08), (0.001, z + 0.08), (0.001, z - 0.08)][::-1], G, 8, (u, -5.78, 0))
        s.lathe([(0.2, 18.7), (0.2, 19.2), (0.3, 19.3), (0.001, 19.4), (0.001, 18.7)][::-1], S, 8, (u, -5.78, 0))
        for i in range(8):
            a = math.radians(45 * i)
            g.box((u + 0.3 * math.cos(a), -5.78 + 0.3 * math.sin(a), 19.45), (0.08, 0.08, 0.26), G)
        g.lathe([(0.3, 19.35), (0.24, 19.62), (0.08, 19.8), (0.001, 19.82)], G, 12, (u, -5.78, 0), closed=False)
        finial(g, u, -5.78, 19.75, 0.9)

    # corner panels beside the dial, set back from it
    for sx in (-1, 1):
        a, b = sorted((sx * 4.55, sx * 5.66))
        s.brick(a, b, 8.85, 17.2, 4.9, 5.52, S)
        for u in np.linspace(a, b, 3):
            s.brick(u - 0.07, u + 0.07, 8.9, 17.1, 5.5, 5.64, S)
        us = np.linspace(a, b, 3)
        for i in range(2):
            c, h = (us[i] + us[i + 1]) / 2, (us[i + 1] - us[i]) / 2 - 0.07
            for z in (11.4, 14.6):
                s.bar([(c - h, z - 0.55), (c + h, z - 0.55), (c + h, z + 0.55), (c - h, z + 0.55)], 0.05, 5.5, 5.62, S, True)
                diamond(s, (c, z), h * 0.95, 0.5, 5.5, 5.62, S)
            for z in (10.7, 13.95, 16.9):
                s.bar(arch(c - h, c + h, z - 0.4, z - 0.25, 0.3, 5), 0.05, 5.5, 5.62, S)
            s.brick(c - 0.03, c + 0.03, 8.95, 16.6, 5.5, 5.58, S)
            for z in (9.05, 9.2):
                s.brick(c - h, c + h, z, z + 0.08, 5.5, 5.62 - (z - 9.05) * 0.4, S)

    # --- cornice with the shields, 17.1 to 18.2
    s.brick(-5.95, 5.95, 17.1, 17.32, 4.4, 5.9, S)
    s.brick(-5.75, 5.75, 17.3, 18.0, 4.4, 5.7, S)
    s.brick(-6.0, 6.0, 18.0, 18.22, 4.4, 5.96, S)
    g.bar([(-4.05, 17.31), (4.05, 17.31)], 0.05, 5.7, 5.93, G)
    g.bar([(-4.05, 18.02), (4.05, 18.02)], 0.05, 5.7, 5.99, G)
    for i in range(6):
        u = -3.33 + i * 1.332
        shield(dark, (u, 17.68), 0.24, 5.7, 5.86, "Shield_White")
        dark.brick(u - 0.045, u + 0.045, 17.38, 17.93, 5.8, 5.875, "Shield_Red")
        dark.brick(u - 0.235, u + 0.235, 17.72, 17.81, 5.8, 5.88, "Shield_Red")
    for i in range(7):
        u = -4.0 + i * 1.332
        if abs(u) < 3.9 or True:
            c = np.clip(u, -3.85, 3.85)
            g.bar([(c, 17.52), (c + 0.13, 17.66), (c, 17.8), (c - 0.13, 17.66)], 0.035, 5.7, 5.78, G, True)
            for e in (-0.33, 0.33):
                s.slab(circle(0.13, 8, (np.clip(c + e, -4.0, 4.0), 17.66)), 5.7, 5.8, S)
    for sx in (-1, 1):
        for i in range(3):
            s.slab(circle(0.15, 8, (sx * (4.8 + 0.36 * i), 17.66)), 5.7, 5.8, S)

    # --- parapet with six small gables, 18.2 to 19.5
    n = 6
    step = 8.0 / n
    pts = []
    for i in range(n):
        c = -4.0 + step * (i + 0.5)
        pts += [(c - step / 2, 19.02), (c - step * 0.24, 19.12), (c, 19.5), (c + step * 0.24, 19.12)]
    pts.append((4.0, 19.02))
    s.bar(pts, 0.14, 5.62, 5.9, S)
    g.bar(np.array(pts) + [0, 0.09], 0.045, 5.6, 5.94, G)
    s.bar([(-4.05, 18.3), (4.05, 18.3)], 0.14, 5.62, 5.9, S)
    for i in range(n):
        c = -4.0 + step * (i + 0.5)
        s.brick(c - step / 2 - 0.05, c - step / 2 + 0.05, 18.3, 19.0, 5.66, 5.88, S)
        s.bar([(c, 18.36), (c + 0.44, 18.8), (c, 19.32), (c - 0.44, 18.8)], 0.06, 5.68, 5.84, S, True)
        g.bar([(c, 18.42), (c + 0.39, 18.8), (c, 19.25), (c - 0.39, 18.8)], 0.016, 5.7, 5.86, G, True)
        quatrefoil(s, (c, 18.8), 0.22, 0.05, 5.68, 5.84, S)
        g.slab(circle(0.09, 8, (c, 18.8)), 5.7, 5.9, G)
        for e in (-0.54, -0.36, 0.36, 0.54):
            s.brick(c + e - 0.02, c + e + 0.02, 18.36, 18.98, 5.72, 5.82, S)
        s.lathe([(0.1, 19.5), (0.13, 19.62), (0.07, 19.8), (0.001, 19.86), (0.001, 19.5)][::-1], S, 8, (c, -5.76, 0))
        finial(g, c, -5.76, 19.74, 0.8)
    for sx in (-1, 1):                                          # plain pierced parapet at the corners
        a, b = sorted((sx * 4.5, sx * 5.8))
        s.brick(a, b, 19.0, 19.16, 5.6, 5.9, S)
        s.brick(a, b, 18.2, 18.34, 5.6, 5.9, S)
        for u in np.linspace(a, b, 8):
            s.brick(u - 0.045, u + 0.045, 18.3, 19.02, 5.68, 5.84, S)

    for m in (s, g, dark):
        m.widen()

    # --- the belfry, 18.2 to 22.6
    h = 5.46
    s.brick(-h, h, 18.2, 18.8, h - 0.75, h, S)
    n = 7
    lines = np.linspace(-3.95, 3.95, n + 1)
    for sx in (-1, 1):
        a, b = sorted((sx * 3.95, sx * h))
        s.brick(a, b, 18.2, 22.6, h - 0.75, h, S)
        for u in (a + 0.1, (a + b) / 2, b - 0.1):
            s.brick(u - 0.06, u + 0.06, 18.3, 22.4, h, h + 0.1, S)
        for c in ((a + 0.1 + (a + b) / 2) / 2, (b - 0.1 + (a + b) / 2) / 2):
            diamond(s, (c, 21.4), 0.2, 0.5, h, h + 0.07, S)
            s.bar(arch(c - 0.21, c + 0.21, 19.8, 20.0, 0.3, 5), 0.05, h, h + 0.08, S)
    for u in lines:
        s.brick(u - 0.15, u + 0.15, 18.7, 22.0, h - 0.7, h - 0.05, S)
        s.brick(u - 0.07, u + 0.07, 18.7, 22.4, h - 0.1, h + 0.14, S)
    for i in range(n):
        a, b = lines[i] + 0.15, lines[i + 1] - 0.15
        c = (a + b) / 2
        top = arch(a, b, 21.0, 21.0, 0.72, 7)[1:-1]
        s.slab(np.vstack([top[:7], [(c, 22.6), (a - 0.1, 22.6), (a - 0.1, 21.0)]]), h - 0.7, h - 0.05, S)
        s.slab(np.vstack([top[6:], [(b + 0.1, 21.0), (b + 0.1, 22.6), (c, 22.6)]]), h - 0.7, h - 0.05, S)
        s.bar(top, 0.09, h - 0.2, h + 0.08, S)
        s.bar(ogee(a - 0.05, b + 0.05, 21.45, 0.75), 0.07, h - 0.1, h + 0.1, S)
        for e in (-1, 1):                                       # cusps
            s.bar(circle(0.17, 10, (c + e * 0.23, 21.02), 90 - e * 90 - 20, 90 - e * 90 + 200) if e > 0 else circle(0.17, 10, (c - 0.23, 21.02), -20, 200), 0.06, h - 0.45, h - 0.2, S)
        dark.brick(a, b, 18.8, 21.75, h - 0.52, h - 0.5, "Mesh_Dark") if False else None
        louvre(dark, a, b, 18.8, 21.7, h - 0.5)

    # --- iron cornice with leaves and shields, 22.6 to 23.2
    for z0, z1, d, mat in ((22.5, 22.66, 5.62, "Roof_Rib"), (22.66, 22.98, 5.7, "Roof_Rib"), (22.98, 23.16, 5.86, "Iron_Green")):
        dark.brick(-d, d, z0, z1, 4.4, d, mat)
    for i, u in enumerate(np.linspace(-5.4, 5.4, 55)):
        g.slab(circle(0.12, 5, (u, 22.82 + 0.06 * (-1) ** i), 90 * (-1) ** i, 90 * (-1) ** i + 360), 5.68, 5.8, G)
    for i, (color, badge) in enumerate((("Shield_Green", 0), ("Shield_Green", 1), ("Shield_Green", 0), ("Shield_Red", 1), ("Lettering", 0), ("Lettering", 1), ("Shield_Green", 0), ("Shield_Green", 1))):
        u = -4.55 + i * 1.3
        shield(dark, (u, 22.8), 0.24, 5.7, 5.88, "Roof_Rib")
        dark.slab(circle(0.15, 8 if badge else 5, (u, 22.82), 90, 450), 5.8, 5.92, color)
        if color == "Shield_Red":
            dark.slab(circle(0.08, 6, (u, 22.82)), 5.8, 5.94, "Shield_White")
    four(s, "Tower_Stone", mats, root)
    four(g, "Tower_Gilding", mats, root)
    four(dark, "Tower_Trim", mats, root)


def louvre(m, a, b, z0, z1, d):
    """The dark mesh that keeps birds out of the belfry."""
    for u in np.linspace(a, b, 9)[1:-1]:
        m.brick(u - 0.008, u + 0.008, z0, z1 - abs(u - (a + b) / 2) * 1.2, d, d + 0.012, "Mesh_Dark")
    for z in np.arange(z0 + 0.12, z1 - 0.35, 0.12):
        m.brick(a, b, z - 0.008, z + 0.008, d, d + 0.012, "Mesh_Dark")


def shield(m, c, w, d0, d1, mat):
    p = [(-w, 0.27), (w, 0.27), (w, -0.02), (w * 0.72, -0.2), (0, -0.34), (-w * 0.72, -0.2), (-w, -0.02)]
    m.slab(np.array(p) * [1, 0.9] + c, d0, d1, mat)


def beast(m, c, s, mat):
    """A gilded lion or unicorn on a cushion, only suggested at this size."""
    for x, z, rx, rz in ((0, 0.0, 0.7, 0.42), (0.55, 0.5, 0.36, 0.36), (-0.62, 0.35, 0.16, 0.5), (0.35, -0.5, 0.2, 0.42), (-0.4, -0.5, 0.2, 0.42), (0, -0.92, 0.95, 0.14)):
        m.lathe([(0.001, 0.12), (0.6, 0.1), (1, 0.0)], mat, 14, (0, 0, 0), (0, -1, 0), closed=False)
        v = m.v.pop()
        m.n -= len(v)
        m.v.append(np.c_[v[:, 0] * rx * s + c[0] + x * s, v[:, 1] * 0.9 - 5.8, v[:, 2] * rz * s + c[1] + z * s])
        m.n += len(v)


# ---------------------------------------------------------------- the dials

def dial(mats, root):
    """Cast-iron tracery over opal glass, laid out from a straight-on photo (R = 1 is the outer ring)."""
    m = Mesh()
    B, G = "Dial_Blue", "Gold"
    d = FACE - 0.14
    k = R / 440                                                 # the photo's pixels
    pt = lambda r, a: np.array([r * k * math.sin(math.radians(a)), r * k * math.cos(math.radians(a)) + DIAL])
    ring = lambda r, w, d1, mat=B, n=120: m.bar(circle(r * k, n, (0, DIAL)), w * k, d - 0.02, d + d1, mat, True)
    ring(436, 6, 0.07)
    ring(412, 6, 0.045)
    ring(375, 6, 0.045)
    ring(341, 8, 0.055)
    ring(249, 5, 0.045)
    ring(235, 8, 0.055)
    ring(227, 3, 0.05, G)
    for i in range(60):                                         # the minutes: squares a foot across
        a = 6 * i
        if i % 5:
            m.bar([pt(371, a), pt(416, a)], 5.5 * k, d - 0.02, d + 0.05, B)
            m.slab(circle(4.8 * k, 8, pt(420, a)), d - 0.02, d + 0.05, B)
            m.slab(circle(3.8 * k, 8, pt(368, a)), d - 0.02, d + 0.05, B)
        else:
            cross(m, pt, a, d, B)
            m.bar([pt(235, a), pt(249, a)], 7 * k, d, d + 0.08, B)
            m.slab(np.array([pt(256, a), pt(249, a - 1.8), pt(242, a), pt(249, a + 1.8)]), d, d + 0.09, B)
        for a2 in (a + 3,) if i % 5 in (2,) else ():
            m.bar([pt(236, a2), pt(248, a2)], 3 * k, d, d + 0.05, B)
    for i in range(60):                                         # fine glazing bars
        m.bar([pt(254, 6 * i + 3), pt(337, 6 * i + 3)], 1.4 * k, d - 0.02, d + 0.02, "Shield_White")
        m.bar([pt(416, 6 * i + 3), pt(432, 6 * i + 3)], 1.4 * k, d - 0.02, d + 0.02, "Shield_White")
    for i, n in enumerate("XII I II III IV V VI VII VIII IX X XI".split()):
        numeral(m, n, 30 * i, k, d, B)
    # the gilded net in the middle: rows of pointed petals growing outward
    line = lambda pts, w=1.7: m.bar(pts, w * k, d - 0.02, d + 0.03, G)
    ring(28, 3, 0.05, G, 32)
    rows = (68, 98, 134, 176)
    for i in range(12):
        a = 30 * i
        m.bar(circle(12.5 * k, 14, pt(54, a)), 1.9 * k, d - 0.02, d + 0.05, G, True)
        for j, (r0, r1) in enumerate(zip(rows, rows[1:])):      # each petal's sides spring from the tips of the row below
            b = a + 15 * (j % 2)
            for s in (-1, 1):
                line(spline([pt(r0, b), pt(r0 + 0.3 * (r1 - r0), b + s * 7.5), pt(r0 + 0.66 * (r1 - r0), b + s * 12.6), pt(r1, b + s * 15)], 9))
        b = a + 15
        for s in (-1, 1):                                       # straight bars out to the ring
            line([pt(176, b), pt(202, b + s * 9), pt(226, b + s * 15)])
            line([pt(202, b + s * 9), pt(226, b + s * 5)])
        line([pt(176, b), pt(204, b)], 1.7)
    g = Mesh()
    g.slab(circle(R, 96, (0, DIAL)), d - 0.05, d - 0.02, "Dial_Glass")
    four(m, "Dial_Tracery", mats, root)
    four(g, "Dial_Glass", mats, root)


def cross(m, pt, a, d, B):
    """The mark at each hour: a cross with split ends across the minute ring."""
    k = R / 440
    u = pt(1, a) - pt(0, a)
    v = np.array([u[1], -u[0]])
    c = pt(393, a)
    P = lambda x, y: c + (v * x + u * y)
    out = [(-4, -52), (4, -52), (4, -34), (13, -27), (13, -20), (4, -14), (5, -5), (18, -4), (25, -12), (31, -9), (28, 0), (31, 9), (25, 12), (18, 4), (5, 5), (4, 20), (12, 26), (12, 32), (4, 38), (0, 46)]
    pts = [P(*q) for q in out] + [P(-x, y) for x, y in out[::-1] if x > 0 and (x, y) != (4, -52)]
    m.slab(pts, d, d + 0.065, B)
    assert k > 0


def numeral(m, text, a, k, d, B):
    """Gothic numerals two feet tall: upright strokes with diamond ends. An X is a crossed stroke."""
    wide = {"I": 17, "V": 34, "X": 34}
    total = sum(wide[c] for c in text)
    c0 = np.array([0.0, DIAL])
    t = math.radians(a)
    e, n = np.array([math.cos(t), -math.sin(t)]), np.array([math.sin(t), math.cos(t)])
    P = lambda x, y: c0 + (e * x + n * y) * k
    lo, hi = 259, 331
    stroke = lambda x, w=9: m.slab([P(x - w / 2, lo + 9), P(x - w * 0.95, lo + 5), P(x, lo - 1), P(x + w * 0.95, lo + 5), P(x + w / 2, lo + 9),
                                    P(x + w / 2, hi - 9), P(x + w * 0.95, hi - 5), P(x, hi + 1), P(x - w * 0.95, hi - 5), P(x - w / 2, hi - 9)], d, d + 0.09, B)
    x = -total / 2
    for ch in text:
        w = wide[ch]
        if ch == "I":
            stroke(x + w / 2)
        elif ch == "V":
            stroke(x + 9)
            stroke(x + 25)
            m.bar([P(x + 9, lo + 3), P(x + 25, lo + 3)], 6 * k, d, d + 0.085, B)
        else:                                                   # the X that Pugin drew: a bold stroke with a crossbar and a hook
            stroke(x + 20, 11)
            m.bar([P(x + 3, (lo + hi) / 2 + 2), P(x + 34, (lo + hi) / 2 - 2)], 7 * k, d, d + 0.085, B)
            m.bar([P(x + 20, hi - 4), P(x + 8, hi - 10), P(x + 6, hi - 18)], 6 * k, d, d + 0.085, B)
            m.bar([P(x + 20, lo + 4), P(x + 6, lo + 8), P(x + 5, lo + 15)], 6 * k, d, d + 0.085, B)
        x += w


def hands(mats, root):
    import bpy
    spin = []
    minute, hour = Mesh(), Mesh()
    B = "Dial_Blue"
    k = R / 440
    sc = lambda pts: np.array(pts, float) * k
    # 14 ft of copper sheet, 9.5 in wide near the center and 5.5 at the end, with a gunmetal tail
    minute.slab(sc([(-14, 10), (-15.5, 60), (-9, 396), (-5, 416), (5, 416), (9, 396), (15.5, 60), (14, 10)]), 0.20, 0.29, B)
    minute.slab(sc([(-14, 10), (14, 10), (13, -52), (29, -96), (14, -104), (0, -116), (-14, -104), (-29, -96), (-13, -52)]), 0.18, 0.31, B)
    minute.lathe([(27 * k, 0.17), (27 * k, 0.33), (20 * k, 0.38), (9 * k, 0.42), (0.001, 0.43), (0.001, 0.17)][::-1], B, 32, axis=(0, -1, 0))
    leaf = [(9, 20), (11, 92), (20, 104), (11, 112), (11, 122), (17, 130), (30, 138), (40, 154), (36, 172), (22, 180), (12, 194), (0, 226)]
    hour.slab(sc(leaf + [(-x, y) for x, y in leaf[:-1]][::-1]), 0.08, 0.15, B)
    tail = [(10, -20), (12, -50), (26, -66), (30, -84), (20, -98), (0, -106)]
    hour.slab(sc(tail + [(-x, y) for x, y in tail[:-1]][::-1]), 0.08, 0.15, B)
    hour.lathe([(32 * k, 0.05), (32 * k, 0.17), (0.001, 0.17), (0.001, 0.05)][::-1], B, 32, axis=(0, -1, 0))
    a = make(minute, "Hand_Minute_East", mats)
    b = make(hour, "Hand_Hour_East", mats)
    for i, side in enumerate(SIDES):
        for first, kind, per in ((a, "Minute", -1.0), (b, "Hour", -1 / 12)):
            o = first if i == 0 else first.copy()
            if i:
                bpy.context.scene.collection.objects.link(o)
            o.name = f"Hand_{kind}_{side}"
            e = empty(f"Turn_{kind}_Hand_{side}", (0, 0, 0), None, 0.3)
            e.parent = root
            t = i * math.pi / 2
            e.location = ((FACE - 0.14) * math.sin(t), -(FACE - 0.14) * math.cos(t), DIAL)
            e.rotation_euler = (0, 0, t)
            o.parent = e
            spin.append([e.name, "going", per, [0, 0, 1]])
    return spin


# ---------------------------------------------------------------- roofs and lantern

# Half width and height, read off a photo of the whole tower. Both roofs curve inward as they rise.
MAIN = [(5.72, 23.16), (5.42, 23.6), (4.93, 24.6), (4.5, 25.45), (4.1, 26.4), (3.75, 27.35), (3.4, 28.5), (3.06, 29.8), (2.98, 30.3)]
SPIRE = [(2.86, 35.9), (2.66, 36.4), (2.34, 37.2), (2.05, 38.0), (1.74, 39.0), (1.42, 40.1), (1.18, 41.2), (0.9, 42.6), (0.68, 44.0), (0.42, 45.8), (0.27, 47.6), (0.22, 48.35)]


def half(line, z):
    return float(np.interp(z, [q[1] for q in line], [q[0] for q in line]))


def roof(mats, root):
    s, g = Walls(), Walls()
    slope(s, MAIN, 0.6)
    crest(g, s, 5.72, 23.16, 0.95, 22)
    for z, n, w in ((24.35, 4, 2.0), (26.75, 3, 1.75)):
        for i in range(n):
            dormer(s, g, (i - (n - 1) / 2) * w, z, half(MAIN, z), 0.23)
    slope(s, SPIRE, 0.42)
    for z, n, w in ((38.5, 3, 1.1), (40.7, 2, 0.95), (42.9, 1, 1), (45.0, 1, 1)):
        for i in range(n):
            vent(s, g, (i - (n - 1) / 2) * w, z, half(SPIRE, z), 0.13)
    crest(g, s, 2.95, 35.9, 0.5, 13)
    four(s, "Roof_Iron", mats, root)
    four(g, "Roof_Gilding", mats, root)

    c = Mesh()                                                   # things that stand once, or at the corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            for line, step, size, r in ((MAIN, 0.42, 0.3, 0.07), (SPIRE, 0.4, 0.24, 0.05)):
                c.tube([(sx * (a + 0.02), sy * (a + 0.02), z) for a, z in line], r, "Roof_Rib", 6)
                run = np.r_[0, np.cumsum([math.hypot((p[0] - q[0]) * 1.414, p[1] - q[1]) for p, q in zip(line, line[1:])])]
                for at in np.arange(0.5, run[-1] - 0.3, step):    # small gilded leaves up every edge
                    z = float(np.interp(at, run, [q[1] for q in line]))
                    leaf(c, half(line, z) + 0.03, z, sx, sy, size)
            for at, z0, tall in ((5.72, 23.1, 4.1), (3.02, 35.7, 3.6)):
                x, y, k = sx * at, sy * at, tall / 4.1             # tall gilded crosses at the roofs' corners
                up = lambda z: z0 + z * k
                c.lathe([(0.09, up(0)), (0.06, up(1.5)), (0.035, up(1.6)), (0.03, up(4.1)), (0.001, up(4.1)), (0.001, up(0))][::-1], "Gold", 8, (x, y, 0))
                for z, r in ((1.6, 0.14), (2.9, 0.08)):
                    c.ball((x, y, up(z)), r * k, "Gold", 10)
                for q in range(4):
                    a = math.radians(90 * q)
                    c.box((x + 0.2 * k * math.cos(a), y + 0.2 * k * math.sin(a), up(3.25)), (0.3 * k if q % 2 == 0 else 0.05, 0.05 if q % 2 == 0 else 0.3 * k, 0.16 * k), "Gold")
                c.box((x, y, up(3.8)), (0.3 * k, 0.05, 0.06), "Gold")
            # pinnacle and flying buttress outside the belfry
            x, y = sx * 6.1, sy * 6.1
            c.lathe([(0.2, 18.2), (0.2, 20.6), (0.3, 20.7), (0.2, 20.85), (0.03, 22.4), (0.001, 22.4), (0.001, 18.2)][::-1], "Stone", 8, (x, y, 0))
            for z in (21.1, 21.5, 21.9):
                c.ball((x, y, z), 0.24 - (z - 21.1) * 0.13, "Stone", 8)
            c.ball((x, y, 22.45), 0.09, "Stone", 8)
            c.tube(spline([(x, y, 20.0), (sx * 5.8, sy * 5.8, 20.7), (sx * 5.45, sy * 5.45, 21.0)], 8), 0.12, "Stone", 6)
            # gargoyles below the parapet
            c.hull_strip([[(sx * q + e * w, sy * q - e * w * sx * sy, z + f * w) for e, f in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, z, w in ((6.5, 17.95, 0.19), (6.8, 18.02, 0.14), (6.92, 18.1, 0.18), (7.12, 18.04, 0.09))], "Stone")
    make(c, "Roof_Corners", mats, root)

    f = Mesh()                                                   # the finial: crown, orb and cross
    G = "Gold"
    z = 48.2
    f.lathe([(0.27, z), (0.3, z + 0.2), (0.22, z + 0.35), (0.19, z + 1.15), (0.3, z + 1.4), (0.46, z + 1.55), (0.46, z + 1.72), (0.22, z + 1.78), (0.14, z + 2.1), (0.24, z + 2.35), (0.13, z + 2.6), (0.1, z + 3.0), (0.09, 54.1), (0.001, 54.15)], G, 16, closed=False)
    for i in range(8):
        a = math.radians(45 * i)
        d = np.array([math.cos(a), math.sin(a), 0])
        lift = lambda pts: [d * r + [0, 0, h] for r, h in pts]
        f.tube(lift([(0.4, 49.95), (0.5, 50.15), (0.44, 50.35)]), [0.05, 0.05, 0.02], G, 5)
        if i % 2 == 0:
            f.tube(lift([(0.05, 51.5), (0.4, 51.35), (0.72, 51.6), (0.66, 51.95)]), [0.08, 0.075, 0.07, 0.05], G, 6)
            f.ball(d * 0.7 + [0, 0, 51.98], 0.15, G, 8)
            f.ball(d * 0.42 + [0, 0, 51.3], 0.13, G, 8)
        else:
            f.tube(lift([(0.05, 52.1), (0.3, 52.0), (0.44, 52.25)]), [0.07, 0.06, 0.05], G, 6)
            f.ball(d * 0.44 + [0, 0, 52.3], 0.12, G, 8)
    f.ball((0, 0, 52.8), 0.24, G, 14)
    f.box((0, 0, 53.5), (0.66, 0.11, 0.16), G)
    f.box((0, 0, 53.5), (0.11, 0.66, 0.16), G)
    for e in (-1, 1):
        f.ball((e * 0.33, 0, 53.5), 0.09, G, 8)
        f.ball((0, e * 0.33, 53.5), 0.09, G, 8)
    f.ball((0, 0, 54.1), 0.1, G, 8)
    make(f, "Roof_Finial", mats, root)


def leaf(m, a, z, sx, sy, s):
    """A crocket: a leaf that curls away from the corner of a roof. a: the roof's half width at that height."""
    out, side = np.array([sx, sy, 0]) / math.sqrt(2), np.array([-sy, sx, 0]) / math.sqrt(2)
    p = np.array([sx * a, sy * a, z])
    m.hull_strip([[p + out * r * s + side * e * w * s + np.array([0, 0, (h + f * k) * s]) for e, f in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                  for r, h, w, k in ((-0.1, 0, 0.16, 0.2), (0.55, 0.12, 0.12, 0.12), (0.95, 0.5, 0.3, 0.14), (0.85, 0.85, 0.1, 0.08))], "Gold")


def slope(m, line, col):
    """One side of a curved iron roof: cast plates about 60 cm wide, with a thin roll over every upright joint.
    The texture carries the staggered level joints: eight plates across and four up."""
    z = np.array([q[1] for q in line])
    a = np.array([q[0] for q in line])
    run = np.r_[0, np.cumsum(np.hypot(np.diff(a), np.diff(z)))]
    tall = 4 * col * 1.9
    for k in range(len(line) - 1):
        q = [(-a[k], -a[k], z[k]), (a[k], -a[k], z[k]), (a[k + 1], -a[k + 1], z[k + 1]), (-a[k + 1], -a[k + 1], z[k + 1])]
        uv = [(q[i][0] / col / 8, (run[k] if i < 2 else run[k + 1]) / tall) for i in range(4)]
        m.add(q, [[0, 1, 2, 3]], "Roof_Tiles", [uv])
    n = int(a[0] / col)
    for i in range(-n, n + 1):
        x = i * col
        top = z[-1] if abs(x) <= a[-1] else float(np.interp(-abs(x), -a, z))
        if top - z[0] < 0.3:
            continue
        hs = [h for h in z if h < top - 0.05] + [top]
        m.tube([(x, -half(line, h) - 0.015, h) for h in hs], 0.022, "Roof_Tiles_Rib", 4, caps=False)


def dormer(s, g, u, z, d, w):
    """A little window under a steep hood that leans out over the roof."""
    I = "Roof_Rib"
    s.slab([(u - w, z - 0.12), (u + w, z - 0.12), (u + w, z + 0.62), (u, z + 1.2), (u - w, z + 0.62)], d - 0.9, d + 0.12, "Roof_Tiles_Rib")
    s.slab(arch(u - w * 0.6, u + w * 0.6, z, z + 0.42, 0.34, 5), d + 0.08, d + 0.135, "Dark_Opening")
    for e in (-1, 1):                                            # the hood's two leaves, wider at the front
        s.hull_strip([[(u + e * (w + 0.13), -y, z + 0.46), (u + e * (w + 0.09), -y, z + 0.4), (u, -y, z + 1.22), (u, -y, z + 1.34)][::e] for y in (d - 0.9, d + 0.3)], "Roof_Tiles_Rib")
        s.brick(u + e * w - 0.035, u + e * w + 0.035, z - 0.12, z + 0.5, d + 0.05, d + 0.2, I)
        g.bar([(u + e * (w + 0.12), z + 0.47), (u + e * w * 0.45, z + 1.0), (u, z + 1.36)], 0.05, d + 0.27, d + 0.335, "Gold")
        for t in (0.2, 0.5, 0.8):
            g.box((u + e * (w + 0.12) * (1 - t), -d - 0.3, z + 0.52 + 0.88 * t), (0.07, 0.08, 0.1), "Gold")
    s.brick(u - w - 0.05, u + w + 0.05, z - 0.16, z - 0.08, d - 0.1, d + 0.24, I)
    finial(g, u, -d - 0.28, z + 1.3, 0.62, cross=False)


def vent(s, g, u, z, d, w):
    """The spire's openings are only small dark triangles with a gilded edge."""
    s.slab([(u - w, z), (u + w, z), (u, z + w * 2.3)], d - 0.5, d + 0.1, "Roof_Tiles_Rib")
    s.slab([(u - w * 0.6, z + 0.03), (u + w * 0.6, z + 0.03), (u, z + w * 1.6)], d + 0.09, d + 0.115, "Dark_Opening")
    g.bar([(u - w - 0.03, z), (u, z + w * 2.4), (u + w + 0.03, z)], 0.045, d - 0.05, d + 0.16, "Gold")


def crest(g, s, a, z, h, n):
    """The railing along the foot of a roof: iron stems with gilded flowers."""
    s.brick(-a - 0.1, a + 0.1, z + h * 0.32, z + h * 0.37, a + 0.03, a + 0.08, "Iron_Green")
    s.brick(-a - 0.1, a + 0.1, z, z + 0.05, a - 0.05, a + 0.12, "Iron_Green")
    for i in range(2 * n + 1):
        u = -a + a * i / n
        tall = 1.0 if i % 2 == 0 else 0.72
        s.brick(u - 0.014, u + 0.014, z, z + h * tall * 0.86, a + 0.04, a + 0.07, "Iron_Green")
        g.slab(np.array([(0, 0), (0.05, 0.07), (0.02, 0.09), (0, 0.17), (-0.02, 0.09), (-0.05, 0.07)]) * (h / 0.75) + [u, z + h * tall * 0.8], a + 0.035, a + 0.075, "Gold")
        if i < 2 * n:
            c = u + a / n / 2
            s.bar(arch(c - a / n / 2, c + a / n / 2, z + h * 0.32, z + h * 0.36, h * 0.2, 4), 0.02, a + 0.04, a + 0.065, "Iron_Green")


def lantern(mats, root):
    """The Ayrton Light's stage: slender gilded shafts in front of a dark room, above the first roof."""
    m = Walls()
    G, I, V = "Gold", "Roof_Rib", "Iron_Green"
    for z0, z1, d, mat in ((30.2, 30.34, 3.06, I), (30.34, 30.52, 3.12, I), (30.52, 30.66, 3.3, V), (30.66, 30.76, 3.38, V)):
        m.brick(-d, d, z0, z1, 2.2, d, mat)
    for i, u in enumerate(np.linspace(-3.0, 3.0, 21)):            # leaves hold up the walkway
        m.hull_strip([[(u + e * w, -y, z) for e, y in ((-1, 3.08), (1, 3.08), (1, dd), (-1, dd))] for z, w, dd in ((30.24, 0.04, 3.14), (30.4, 0.1, 3.2), (30.54, 0.06, 3.27))], G)
    for z in (31.0, 31.42):
        m.brick(-3.32, 3.32, z, z + 0.035, 3.27, 3.31, G)
    for i, u in enumerate(np.linspace(-3.28, 3.28, 41)):
        m.brick(u - 0.012, u + 0.012, 30.76, 31.62 if i % 4 == 0 else 31.44, 3.27, 3.31, G)
        if i % 4 == 0:
            m.slab(circle(0.05, 6, (u, 31.66)), 3.26, 3.32, G)
    h, n = 2.56, 7
    lines = np.linspace(-h + 0.12, h - 0.12, n + 1)
    for u in lines:                                               # a pair of thin shafts between the openings
        for e in (-0.055, 0.055):
            m.lathe([(0.032, 30.7), (0.032, 34.0), (0.001, 34.0), (0.001, 30.7)][::-1], G, 6, (u + e, -h - 0.02, 0))
        m.brick(u - 0.06, u + 0.06, 30.7, 34.9, h - 0.2, h - 0.05, I)
        for z in (31.9, 33.1, 33.95):
            m.brick(u - 0.11, u + 0.11, z - 0.045, z + 0.045, h - 0.06, h + 0.05, G)
        m.brick(u - 0.02, u + 0.02, 33.95, 34.75, h - 0.05, h + 0.08, G)
        finial(m, u, -h - 0.05, 34.6, 0.6, cross=False)
    for i in range(n):
        a, b = lines[i] + 0.06, lines[i + 1] - 0.06
        c = (a + b) / 2
        m.brick(a - 0.08, b + 0.08, 34.72, 34.95, h - 0.2, h - 0.08, I)
        top = arch(a, b, 34.05, 34.05, 0.62, 6)[1:-1]
        m.bar(top, 0.05, h - 0.16, h - 0.0, G)
        m.bar(arch(a, b, 33.35, 33.35, 0.42, 5)[1:-1], 0.04, h - 0.14, h - 0.03, G)
        m.brick(c - 0.014, c + 0.014, 33.75, 34.6, h - 0.13, h - 0.05, G)
        for e in (-1, 1):
            m.bar(circle(0.105, 7, (c + e * 0.13, 34.12)), 0.03, h - 0.13, h - 0.05, G, True)
        m.bar(circle(0.1, 7, (c, 34.42)), 0.03, h - 0.13, h - 0.05, G, True)
        m.slab([(c - 0.04, 33.78), (c, 33.6), (c + 0.04, 33.78), (c, 33.86)], h - 0.13, h - 0.03, G)
        m.brick(a, b, 30.9, 31.5, h - 0.16, h - 0.1, I)            # the low panels between the shafts
        quatrefoil(m, (c, 31.2), 0.2, 0.035, h - 0.11, h - 0.06, G)
    for z0, z1, d, mat in ((34.9, 35.12, 2.6, I), (35.12, 35.3, 2.68, I), (35.3, 35.52, 2.74, I), (35.52, 35.76, 2.84, V), (35.76, 35.9, 2.94, V)):
        m.brick(-d, d, z0, z1, 2.1, d, mat)
    for i, u in enumerate(np.linspace(-2.6, 2.6, 27)):
        if i % 6 == 3:
            shield(m, (u, 35.5), 0.15, 2.72, 2.9, "Shield_Green")
        else:
            m.slab(circle(0.095, 5, (u, 35.38 + 0.04 * (-1) ** i), 90, 450), 2.73, 2.81, G)
        m.box((u, -2.71, 35.02), (0.05, 0.1, 0.16), G)
    four(m, "Lantern_Arcade", mats, root)
    o = Mesh()
    o.box((0, 0, 30.6), (5.6, 5.6, 0.25), "Roof_Rib")
    o.box((0, 0, 35.3), (4.7, 4.7, 0.5), "Roof_Rib")
    for sx in (-1, 1):
        for sy in (-1, 1):
            o.box((sx * (h - 0.1), sy * (h - 0.1), 32.8), (0.24, 0.24, 4.2), "Roof_Rib")
            o.box((sx * (h + 0.02), sy * (h + 0.02), 32.8), (0.07, 0.07, 4.2), "Gold")
            x, y = sx * 3.28, sy * 3.28                           # thin standards at the corners, tied back to the arcade
            o.lathe([(0.1, 30.7), (0.075, 31.7), (0.045, 31.8), (0.03, 33.9), (0.001, 34.2), (0.001, 30.7)][::-1], "Gold", 8, (x, y, 0))
            for z, r in ((31.75, 0.12), (32.9, 0.08), (33.7, 0.1)):
                o.ball((x, y, z), r, "Gold", 8)
            o.tube(spline([(x, y, 32.3), (sx * 3.0, sy * 3.0, 32.75), (sx * 2.62, sy * 2.62, 32.9)], 6), 0.03, "Gold", 5)
    # the light that burns when either House sits after dark
    o.lathe([(0.55, 30.75), (0.55, 31.9), (0.001, 31.9), (0.001, 30.75)][::-1], "Roof_Rib", 24)
    o.lathe([(0.42, 31.9), (0.42, 33.0), (0.2, 33.25), (0.001, 33.25), (0.001, 31.9)][::-1], "Lamp_Glass", 24)
    for i in range(8):
        a = math.radians(45 * i)
        o.rod((0.46 * math.cos(a), 0.46 * math.sin(a), 31.9), (0.46 * math.cos(a), 0.46 * math.sin(a), 33.05), 0.025, "Gold", 6)
    o.lathe([(0.55, 33.0), (0.3, 33.35), (0.05, 33.7), (0.001, 33.7), (0.001, 33.0)][::-1], "Gold", 24)
    make(o, "Lantern_Light", mats, root)


# ---------------------------------------------------------------- inside

def rooms(mats, root, shaft):
    """The clock room, the gap behind the dials and the belfry floor. `shaft` is the hole for the weights (x0, x1, y0, y1)."""
    m = Mesh()
    W, D = 4.27, None                                            # 28 ft north to south
    e, w = -3.55, 1.72                                            # the room's east and west walls
    x0, x1, y0, y1 = shaft
    outer = 4.35
    top = 17.4
    t = 0.75                                                      # wall between the room and the dials
    # walls: solid slabs with tall slits left open so the dials' light comes in
    def wall(a0, a1, along, at, thick):
        slots = [(-2.6, 0.5), (2.6, 0.5)]
        cuts = [a0] + [c for u, k in slots if a0 < u - k and u + k < a1 for c in (u - k, u + k)] + [a1]
        for i in range(0, len(cuts), 2):
            block(cuts[i], cuts[i + 1], FLOOR - 0.3, top, along, at, thick)
        for i in range(1, len(cuts) - 1, 2):
            block(cuts[i], cuts[i + 1], FLOOR - 0.3, 12.0, along, at, thick)
            block(cuts[i], cuts[i + 1], 14.8, top, along, at, thick)

    def block(a, b, z0, z1, along, at, thick):
        c, s = ((a + b) / 2, at, (z0 + z1) / 2), (b - a, thick, z1 - z0)
        if along == "y":
            c, s = (c[1], c[0], c[2]), (s[1], s[0], s[2])
        m.box(c, s, "Wall_Ochre")
    wall(-W - t, W + t, "x", e - t / 2, t)
    wall(-W - t, W + t, "x", w + 0.2, 0.4)
    wall(e, w + 0.4, "y", -W - t / 2, t)
    wall(e, w + 0.4, "y", W + t / 2, t)
    m.box((0, 4.2, (FLOOR + top) / 2), (2 * W + 2 * t, 0.5, top - FLOOR), "Wall_White")        # far side of the air shaft
    f = Mesh()
    z = FLOOR - 0.15
    for a, b, c, d in ((-W, x0, e, w), (x1, W, e, w), (x0, x1, e, y0), (x0, x1, y1, w)):
        if b > a and d > c:
            f.box(((a + b) / 2, (c + d) / 2, z), (b - a, d - c, 0.3), "Floor_Stone")
    f.box((0, 0, BELFRY - 0.25), (2 * 4.45, 2 * 4.45, 0.5), "Floor_Stone")
    f.box((0, 0, top + 0.05), (2 * W, w - e, 0.1), "Ceiling_Cream")
    make(m, "Room_Walls", mats, root)
    make(f, "Room_Floors", mats, root)
    r = Mesh()                                                    # the visitors' rail
    y = y0 - 0.55
    for h in (1.0,):
        r.rod((-3.2, y, FLOOR + h), (3.2, y, FLOOR + h), 0.03, "Rail_Gray", 10)
        for x in (-3.2, 3.2):
            r.rod((x, y, FLOOR + h), (x, 1.2, FLOOR + h), 0.03, "Rail_Gray", 10)
    for x in np.linspace(-3.2, 3.2, 5):
        r.rod((x, y, FLOOR), (x, y, FLOOR + 1.0), 0.026, "Rail_Gray", 10)
    make(r, "Room_Rail", mats, root)


STAIR = (-2.95, 2.75, 1.42)                                   # middle and radius of the winding stair


def inside(mats, root, shaft):
    """What the tall lower part holds: eleven levels, the weight shaft in the middle, a winding stone stair in one
    corner and the air shaft, which now has a lift. Walls between them are left out so that they can be seen."""
    x0, x1, y0, y1 = shaft
    inner = 4.35
    sx, sy, sr = STAIR
    lift = (-1.35, 3.55, 2.05, 4.35)                             # the air shaft: 4.9 by 2.4 m
    levels = list(np.linspace(GROUND + 0.3, FLOOR, 11))
    m = Mesh()
    top = 5.6
    for k in range(4):                                           # the brick core behind the stone
        a = k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        m.box((-s * (inner + 0.24), c * (inner + 0.24), (GROUND + top) / 2 + 0.002 * k), (2 * inner + 0.96, 0.48, top - GROUND), "Brick", [[c, s, 0], [-s, c, 0], [0, 0, 1]])
    make(m, "Room_Brick", mats, root)

    f = Mesh()
    r = Mesh()
    for i, z in enumerate(levels[:-1]):
        holes = [(x0, x1, y0, y1), lift, (sx - sr, sx + sr, sy - sr, sy + sr)] if i else []
        xs = sorted({-inner, inner, *(v for h in holes for v in h[:2])})
        ys = sorted({-inner, inner, *(v for h in holes for v in h[2:])})
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(ys, ys[1:]):
                mx, my = (a + b) / 2, (c + d) / 2
                if not any(h[0] < mx < h[1] and h[2] < my < h[3] for h in holes):
                    f.box((mx, my, z - 0.14), (b - a, d - c, 0.28), "Floor_Stone")
        if i:                                                     # iron beams under each floor, and a rail by the shaft
            for x in (-3.6, x0 - 0.12, x1 + 0.12, 3.9):
                f.box((x, -2.3, z - 0.42), (0.12, 4.0, 0.26), "Rail_Gray")
            for x in np.linspace(x0, x1, 6):
                r.rod((x, y0 - 0.08, z), (x, y0 - 0.08, z + 1.05), 0.022, "Rail_Gray", 6)
            for h in (0.55, 1.05):
                r.rod((x0, y0 - 0.08, z + h), (x1, y0 - 0.08, z + h), 0.025, "Rail_Gray", 6)
    make(f, "Room_Levels", mats, root)

    w = Mesh()                                                    # the weight shaft: brick on three sides, open to the front
    for x in (x0 - 0.12, x1 + 0.12):
        w.box((x, (y0 + y1) / 2, (levels[0] + FLOOR - 0.3) / 2), (0.24, y1 - y0, FLOOR - 0.3 - levels[0]), "Brick_Dark")
    w.box(((x0 + x1) / 2, y1 + 0.1, (levels[0] + FLOOR - 0.3) / 2), (x1 - x0 + 0.48, 0.2, FLOOR - 0.3 - levels[0]), "Brick_Dark")
    w.box(((x0 + x1) / 2, (y0 + y1) / 2, levels[0] + 0.35), (x1 - x0 - 0.1, y1 - y0 - 0.1, 0.7), "Wood_Dark")
    make(w, "Room_Weight_Shaft", mats, root)

    n = 292                                                       # steps from the ground to the level of the dials
    s = Mesh()
    rise, turn = (FLOOR - levels[0]) / n, 360 / 17
    for k in range(n):
        z = levels[0] + rise * (k + 1)
        a0, a1 = math.radians(k * turn), math.radians((k + 1) * turn + 3)
        edge = [(0.12, a0), (sr, a0), (sr, (a0 + a1) / 2), (sr, a1), (0.12, a1)]
        s.plate([(sx + q * math.cos(a), sy + q * math.sin(a), z) for q, a in edge], rise + 0.05, "Stair_Stone")
    s.lathe([(0.15, levels[0]), (0.15, FLOOR + 0.9), (0.001, FLOOR + 0.9), (0.001, levels[0])][::-1], "Stair_Stone", 10, (sx, sy, 0))
    ks = np.arange(0, n + 1, 1.0)
    s.tube([(sx + (sr - 0.09) * math.cos(math.radians(k * turn)), sy + (sr - 0.09) * math.sin(math.radians(k * turn)), levels[0] + rise * k + 1.0) for k in ks], 0.025, "Rail_Gray", 5)
    make(s, "Room_Stairs", mats, root)

    c = Mesh()                                                    # the lift that has run in the air shaft since the restoration
    a, b, y, e = lift
    for x in (a + 0.15, b - 0.15):
        for q in (y + 0.2, e - 0.15):
            c.box((x, q, (levels[0] + FLOOR) / 2), (0.1, 0.1, FLOOR - levels[0]), "Rail_Gray")
    z = levels[4]
    c.box(((a + b) / 2, (y + e) / 2, z + 1.2), (3.6, 1.7, 2.4), "Lift_Car")
    c.box(((a + b) / 2, y + 0.33, z + 1.08), (1.5, 0.04, 2.1), "Rail_Gray")
    c.box(((a + b) / 2, y + 0.3, z + 1.08), (0.03, 0.03, 2.1), "Dark_Opening")
    for x in (-0.12, 0.0, 0.12):
        c.rod(((a + b) / 2 + x, (y + e) / 2, z + 2.4), ((a + b) / 2 + x, (y + e) / 2, FLOOR - 0.3), 0.015, "Steel_Dark", 5)
    make(c, "Room_Lift", mats, root)


def build(mats, shaft):
    root = empty("Tower", (0, 0, 0), None, 3)
    lower(mats, root)
    face(mats, root)
    dial(mats, root)
    spin = hands(mats, root)
    roof(mats, root)
    lantern(mats, root)
    rooms(mats, root, shaft)
    inside(mats, root, shaft)
    return spin
