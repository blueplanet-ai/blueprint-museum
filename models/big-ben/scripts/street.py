"""The street corner beside the foot of the tower: railings on a low wall, pavement, lamps, the cycle track and Bridge
Street, with a few people for scale. Everything here is named Env_, so the site's ground button hides it.

Distances come from OpenStreetMap, turned to line up with the tower, and heights from photos (see README.md).
X runs north from the middle of the tower and Y runs west, as in the rest of the model.
A photo from the street, whose camera was solved from the tower, puts the pavement about 1.4 m above the tower's own
ground, and shows how the wall swings toward the road near the bridge. `e` is meters to the east (-Y).
"""

import math

import bpy
import numpy as np

from shapes import Mesh, arch, circle, make, spline
from tower import GROUND

EAST, WEST = 38.0, -31.0                                       # where the piece of ground ends
SOUTH, NORTH = -15.0, 41.5
KERB, TRACK, ISLAND, ROAD, FAR = 19.6, 19.9, 23.8, 24.6, 36.9  # edges of the pavement, cycle track and road
DROP = 0.14                                                    # the road lies this far below the pavement
WALL = 0.42                                                    # thickness of the low wall
RISE = 1.4                                                     # the street is higher than the yard the tower stands in
STREET = GROUND + RISE
PIERS = (-10.8, -5.0, 2.5)                                     # stone piers: a wall between the first two, then the gate


def bend(x, e):
    """West of the tower the street curves away toward Parliament Square. Toward the bridge it opens out a little."""
    west = -0.0034 * np.minimum(e, 0) ** 2 * np.interp(x, [SOUTH, 6, 12, 18, 23, NORTH], [0, 0, 0.35, 1, 1, 0.4])
    past = np.maximum(np.asarray(e, float) - 26, 0)
    return west + past ** 2 / (past + 3) * np.interp(x, [SOUTH, 9.4, 12, 14, 19.6, 24, NORTH], [0, 0, 0.33, 0.33, 0.12, 0.05, 0])


def wall_line(e):
    """The low wall before the street is bent: it comes a little closer to the road toward the bridge."""
    return 12.1 + 0.058 * np.maximum(np.asarray(e, float) - 3, 0)


def line(e):
    return wall_line(e) + bend(wall_line(e), e)


def bent(m):
    out = Mesh()
    return out.join(m, lambda v: np.c_[v[:, 0] + bend(v[:, 0], -v[:, 1]), v[:, 1], v[:, 2]])


def copy(first, name, at, turn=0.0):
    o = first.copy()
    o.name = name
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = at, (0, 0, turn)
    return o


# ---------------------------------------------------------------- what lies flat

def ground(mats, root):
    m = Mesh()
    steps = np.linspace(WEST, EAST, 33)

    def strip(x0, x1, z, mat, e0=WEST, e1=EAST, up=True):
        """A flat strip along the street. x0 and x1 are numbers, or functions of e."""
        es = np.r_[e0, steps[(steps > e0 + 0.01) & (steps < e1 - 0.01)], e1]
        a = [x0(e) if callable(x0) else x0 for e in es]
        b = [x1(e) if callable(x1) else x1 for e in es]
        v = [(x, -e, z) for xs in (a, b) for x, e in zip(xs, es)]
        n = len(es)
        m.add(v, [[i, i + 1, n + i + 1, n + i][::1 if up else -1] for i in range(n - 1)], mat)

    def kerb(x0, x1, z0, z1, mat="Kerb"):
        for a, b in zip(steps, steps[1:]):
            m.box(((x0 + x1) / 2, -(a + b) / 2, (z0 + z1) / 2), (x1 - x0, b - a - 0.012, z1 - z0), mat)

    G, T, R = GROUND, STREET, STREET - DROP                    # the yard, the pavement and the road
    wall = wall_line
    # behind the railings: the cobbled yard to the west, lawns, and a stone path around the tower
    lawn_w, lawn_e = -11.6, 12.4
    strip(SOUTH, 2.0, G, "Cobbles", WEST, lawn_w)
    strip(2.0, 10.6, G + 0.05, "Grass", WEST, lawn_w - 0.3)
    strip(2.0, 10.6, G + 0.001, "Kerb", lawn_w - 0.3, lawn_w)
    strip(10.6, wall, G, "Paving_Old", WEST, lawn_w)
    strip(SOUTH, wall, G, "Paving_Old", lawn_w, lawn_e)
    strip(SOUTH, 9.4, G + 0.05, "Grass", lawn_e + 0.2, EAST)
    strip(SOUTH, 9.4, G + 0.001, "Kerb", lawn_e, lawn_e + 0.2)
    strip(9.4, wall, G, "Paving_Old", lawn_e, EAST)
    # where the palace joins the tower
    for x0, x1, a, b in ((SOUTH, -7.1, -6.2, -5.9), (SOUTH, -7.1, 5.9, 6.2)):
        strip(x0, x1, G + 0.012, "Kerb", a, b)
    # the street
    strip(wall, KERB, T, "Paving")
    kerb(KERB, TRACK, R - 0.1, T + 0.004)
    strip(TRACK, ISLAND, R, "Asphalt_Track")
    kerb(ISLAND, ISLAND + 0.2, R - 0.1, T)
    strip(ISLAND + 0.2, ROAD - 0.2, T - 0.004, "Asphalt_Track")
    kerb(ROAD - 0.2, ROAD, R - 0.1, T)
    strip(ROAD, FAR, R, "Asphalt")
    kerb(FAR, FAR + 0.3, R - 0.1, T + 0.004)
    strip(FAR + 0.3, NORTH, T, "Paving")

    paint = R + 0.008
    for x in (28.7, 32.8):                                      # lanes
        for e in np.arange(WEST + 1.5, EAST - 3, 6.0):
            strip(x - 0.06, x + 0.06, paint, "Paint_White", e, e + 3.0)
    middle = (TRACK + ISLAND) / 2
    for e in np.arange(WEST + 1, EAST - 2, 3.4):                # the cycle track has two directions
        strip(middle - 0.05, middle + 0.05, paint, "Paint_White", e, e + 1.6)
    for x in (ROAD + 0.3, ROAD + 0.5, FAR - 0.5, FAR - 0.3):    # double red lines: no stopping
        strip(x - 0.05, x + 0.05, paint, "Paint_Red")

    # where people step down from the gate into the yard
    e0, e1 = PIERS[1] + 0.6, PIERS[2] - 0.6
    m.box((10.95, -(e0 + e1) / 2, (G + T) / 2), (2.1, e1 - e0, RISE), "Kerb")
    for i in range(7):
        top = T - (i + 1) * RISE / 8
        m.box((9.9 - (i + 0.5) * 0.32, -(e0 + e1) / 2, (G + top) / 2), (0.32, e1 - e0, top - G), "Kerb")

    # the cut edge of the piece of ground
    low = GROUND - 0.2
    for e, flip in ((WEST, -1), (EAST, 1)):
        w = float(wall(e))
        xs = [SOUTH, 6, 9.4, w, 16, KERB, TRACK, ISLAND, ROAD, 30, FAR, NORTH]
        for a, b in zip(xs, xs[1:]):
            top = R if a in (TRACK, ROAD, 30) else T if a >= w else G
            m.add([(a, -e, low), (b, -e, low), (b, -e, top), (a, -e, top)], [[0, 1, 2, 3][::flip]], "Edge")
    for x, top, flip in ((SOUTH, G, 1), (NORTH, T, -1)):
        n = len(steps)
        m.add([(x, -e, z) for z in (low, top) for e in steps], [[i, i + 1, n + i + 1, n + i][::flip] for i in range(n - 1)], "Edge")
    strip(SOUTH, NORTH, low, "Edge", up=False)
    make(bent(m), "Env_Street", mats, root)


# ---------------------------------------------------------------- wall, railings and piers

def low_wall(mats, root):
    m = Mesh()

    def run(e0, e1, height):
        es = np.linspace(e0, e1, max(2, round((e1 - e0) / 1.9)) + 1)
        for a, b in zip(es, es[1:]):
            p, q = np.array([line(a), -a]), np.array([line(b), -b])
            d = (q - p) / np.linalg.norm(q - p)
            axes = [[*d, 0], [d[1] * -1, d[0], 0], [0, 0, 1]]
            c, w = (p + q) / 2, np.linalg.norm(q - p)
            m.box((*c, (GROUND + STREET) / 2), (w, WALL + 0.06, RISE), "Wall_Granite", axes)      # it holds up the street
            m.box((*c, STREET + 0.1), (w, WALL + 0.12, 0.2), "Wall_Granite", axes)
            m.box((*c, STREET + 0.2 + (height - 0.34) / 2), (w - 0.012, WALL, height - 0.34), "Wall_Granite", axes)
            m.box((*c, STREET + height - 0.09), (w - 0.006, WALL + 0.1, 0.1), "Wall_Granite", axes)
            m.box((*c, STREET + height - 0.02), (w - 0.006, WALL + 0.02, 0.04), "Wall_Granite", axes, 0.9)

    run(PIERS[2] + 0.5, EAST, EAST_WALL)
    run(PIERS[0] + 0.5, PIERS[1] - 0.5, 2.5)
    run(WEST, PIERS[0] - 0.5, WEST_WALL)
    make(m, "Env_Low_Wall", mats, root)


EAST_WALL, WEST_WALL = 1.1, 0.75
SPAN = 2.4                                                     # length of one stretch of railing


def post(m, z0, z1, r=0.045):
    m.box((0, 0, (z0 + z1) / 2), (r * 2, r * 2, z1 - z0), "Rail_Iron")
    for z in (z0 + 0.03, z1 - 0.08):
        m.box((0, 0, z), (r * 3, r * 3, 0.05), "Rail_Iron")
    m.lathe([(0.03, z1), (0.075, z1 + 0.05), (0.03, z1 + 0.1), (0.06, z1 + 0.17), (0.055, z1 + 0.25), (0.012, z1 + 0.3), (0.001, z1 + 0.42)], "Rail_Iron", 8, closed=False)


def spike(m, u, z, h, flower=False):
    """The top of one bar: a point, with a cross or three leaves."""
    m.box((u, 0, z + h / 2), (0.022, 0.022, h), "Rail_Iron", None, 0.15)
    if flower:
        m.box((u, 0, z + h * 0.5), (0.13, 0.024, 0.03), "Rail_Iron")
        m.box((u, 0, z + h * 0.5), (0.05, 0.05, 0.07), "Rail_Iron")
    else:
        for s in (-1, 1):
            m.tube([(u, 0, z + 0.02), (u + s * 0.035, 0, z + h * 0.35), (u + s * 0.05, 0, z + h * 0.62)], [0.011, 0.009, 0.003], "Rail_Iron", 4)


def plain_panel():
    """Beside the tower: upright bars between two rails, with a cross on every third one."""
    m, h = Mesh(), 1.32
    post(m, 0, h + 0.05)
    for z in (0.12, 0.62, h - 0.12, h):
        m.box((SPAN / 2, 0, z), (SPAN, 0.045, 0.035), "Rail_Iron")
    n = 18
    for i in range(1, n):
        u = i * SPAN / n
        m.box((u, 0, h / 2 + 0.02), (0.022, 0.022, h - 0.04), "Rail_Iron")
        spike(m, u, h, 0.24 if i % 3 == 0 else 0.14, i % 3 == 0)
        m.bar(circle(0.045, 6, (u - SPAN / n / 2, h - 0.06)), 0.012, -0.012, 0.012, "Rail_Iron", True)
    m.tube([(SPAN / 2, 0.02, 0.6), (SPAN / 2, 0.3, 0.3), (SPAN / 2, 0.36, 0.0)], 0.016, "Rail_Iron", 5)   # a stay behind
    return m


def rich_panel():
    """Around New Palace Yard: a lattice below, flowers in rings above, leaves and crowns on top."""
    m, h = Mesh(), 1.8
    post(m, 0, h + 0.1, 0.055)
    for z, t in ((0.08, 0.035), (0.52, 0.03), (0.62, 0.03), (h - 0.12, 0.03), (h, 0.045)):
        m.box((SPAN / 2, 0, z), (SPAN, 0.055, t), "Rail_Iron")
    n = 10
    for i in range(n):
        u, c = i * SPAN / n, (i + 0.5) * SPAN / n
        if i:
            m.box((u, 0, h / 2), (0.032, 0.032, h - 0.02), "Rail_Iron")
            spike(m, u, h, 0.34 if i % 2 else 0.24, i % 2 == 1)
        m.box((c, 0, 0.3), (0.02, 0.02, 0.44), "Rail_Iron")
        for z in (0.19, 0.3, 0.41):
            m.box((c, 0, z), (SPAN / n, 0.02, 0.018), "Rail_Iron")
        m.box((c, 0, 0.57), (0.09, 0.05, 0.07), "Rail_Iron")
        m.box((c, 0, h - 0.06), (0.1, 0.05, 0.07), "Rail_Iron")
        m.bar(circle(0.068, 8, (c, h - 0.23)), 0.018, -0.014, 0.014, "Rail_Iron", True)
        m.box((c, 0, h - 0.23), (0.06, 0.05, 0.06), "Rail_Iron")
        m.bar(arch(u + 0.02, u + SPAN / n - 0.02, h - 0.62, h - 0.52, 0.2, 4), 0.02, -0.012, 0.012, "Rail_Iron")
        spike(m, c, 0.63, 0.2)
    return m


def railings(mats, root):
    """The panels share two meshes. Each is turned to follow the wall."""
    for label, panel, e0, e1, z in (("East", plain_panel(), PIERS[2] + 0.55, EAST - 0.1, EAST_WALL), ("West", rich_panel(), WEST + 0.1, PIERS[0] - 0.55, WEST_WALL)):
        first = make(panel, f"Env_Railing_{label}_01", mats, root)
        count = round((e1 - e0) / SPAN)
        es = np.linspace(e0, e1, count + 1)
        for i, (a, b) in enumerate(zip(es, es[1:])):
            p, q = np.array([line(b), -b]), np.array([line(a), -a])
            o = first if i == 0 else copy(first, f"Env_Railing_{label}_{i + 1:02d}", (0, 0, 0))
            d = q - p
            o.location, o.rotation_euler = (*p, STREET + z), (0, 0, math.atan2(d[1], d[0]))
            o.scale = (np.linalg.norm(d) / SPAN, 1, 1)
    end = Mesh()
    post(end, 0, 1.37)
    o = make(end, "Env_Railing_End", mats, root)
    o.location = (line(e0 := PIERS[2] + 0.55), -e0, STREET + EAST_WALL)


def pier(tall):
    """A stone gate pier with a small gable on each side and a pointed cap."""
    m, S, w = Mesh(), "Pier_Stone", 0.44
    m.box((0, 0, 0.35), (1.16, 1.16, 0.7), S)
    m.box((0, 0, 0.76), (1.16, 1.16, 0.12), S, None, 0.86)
    top = tall - 1.25
    m.box((0, 0, (0.8 + top) / 2), (2 * w, 2 * w, top - 0.8), S)
    for k in range(4):
        t = Mesh()
        for s in (-1, 1):
            t.brick(s * w - 0.05, s * w + 0.05, 0.82, top - 0.1, w - 0.05, w + 0.05, S)
        t.brick(-0.025, 0.025, 0.95, top - 0.45, w - 0.02, w + 0.05, S)
        for s in (-1, 1):
            t.bar(arch(s * 0.17 - 0.12, s * 0.17 + 0.12, 0.95, top - 0.5, 0.2, 4), 0.045, w - 0.02, w + 0.055, S)
        t.bar(circle(0.09, 8, (0, top - 0.17)), 0.04, w - 0.02, w + 0.055, S, True)
        t.slab([(-w - 0.07, top - 0.05), (w + 0.07, top - 0.05), (0, top + 0.62)], w - 0.2, w + 0.07, S)
        t.bar([(-w - 0.1, top - 0.08), (0, top + 0.66), (w + 0.1, top - 0.08)], 0.08, w - 0.2, w + 0.13, S)
        a = k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        m.join(t, lambda v: np.c_[v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c, v[:, 2]])
    m.lathe([(0.52, top), (0.5, top + 0.25), (0.3, top + 0.72), (0.05, tall - 0.12)], S, 8, closed=False)
    m.ball((0, 0, tall - 0.08), 0.1, S, 8, 1.2)
    return m


def gate(mats, root):
    """The stone piers. The pair beside the tower holds an iron gate."""
    big = make(pier(3.9), "Env_Pier_1", mats, root)
    big.location = (line(PIERS[0]), -PIERS[0], STREET)
    for i, e in enumerate(PIERS[1:]):
        copy(big, f"Env_Pier_{i + 2}", (line(e), -e, STREET))
    copy(big, "Env_Pier_4", (line(e := -21.0), -e, STREET)).scale = (0.8, 0.8, 0.84)
    m = Mesh()
    wide = PIERS[2] - PIERS[1] - 1.1
    for z in (0.16, 0.8, 1.05, 2.5):
        m.box((0, 0, z), (wide, 0.05, 0.05), "Rail_Iron")
    for u in np.linspace(-wide / 2, wide / 2, 37):
        m.box((u, 0, 1.33), (0.028, 0.028, 2.42), "Rail_Iron")
        spike(m, u, 2.52, 0.22)
    for u in np.linspace(-wide / 2, wide / 2, 19)[:-1] + wide / 36:
        m.bar(circle(0.1, 8, (u, 0.925)), 0.02, -0.014, 0.014, "Rail_Iron", True)
    for u in (-wide / 2, -0.04, 0.04, wide / 2):
        m.box((u, 0, 1.4), (0.07, 0.07, 2.7), "Rail_Iron")
    a, b = np.array([line(PIERS[2]), -PIERS[2]]), np.array([line(PIERS[1]), -PIERS[1]])
    o = make(m, "Env_Gate", mats, root)
    d = b - a
    o.location, o.rotation_euler = (*((a + b) / 2), STREET), (0, 0, math.atan2(d[1], d[0]))


# ---------------------------------------------------------------- lamps and small things

def lantern(m, x, y, z, s=1.0, iron="Lamp_Green", gilt=True):
    """A six-sided lantern, wider at the top, under a small dome."""
    c = (x, y, z)
    gold = "Gold" if gilt else iron
    m.lathe([(0.02 * s, -0.12 * s), (0.1 * s, -0.06 * s), (0.12 * s, 0)], iron, 6, c, closed=False)
    m.lathe([(0.115 * s, 0.01), (0.19 * s, 0.46 * s)], "Lantern_Glass", 6, c, closed=False)
    for a in range(6):
        t = math.radians(-180 + a * 60)
        p = lambda r, h: (x + r * math.sin(t), y - r * math.cos(t), z + h)
        m.rod(p(0.12 * s, 0), p(0.198 * s, 0.47 * s), 0.013 * s, iron, 4)
    m.lathe([(0.23 * s, 0.45 * s), (0.235 * s, 0.5 * s), (0.2 * s, 0.53 * s)], gold, 12, c, closed=False)
    m.lathe([(0.21 * s, 0.52 * s), (0.17 * s, 0.6 * s), (0.08 * s, 0.67 * s), (0.05 * s, 0.75 * s), (0.02 * s, 0.77 * s)], iron, 12, c, closed=False)
    m.lathe([(0.02 * s, 0.76 * s), (0.045 * s, 0.81 * s), (0.015 * s, 0.86 * s), (0.001, 0.97 * s)], gold, 8, c, closed=False)
    if gilt:
        m.box((x, y, z + 0.9 * s), (0.1 * s, 0.025 * s, 0.025 * s), gold)


def bridge_lamp():
    """The green lamp with three lanterns, as on Westminster Bridge. It stands on a block in the low wall."""
    m, I = Mesh(), "Lamp_Green"
    m.box((0, 0, -EAST_WALL / 2 + 0.02), (0.95, 0.78, EAST_WALL + 0.04), "Wall_Granite")
    m.box((0, 0, 0.06), (1.04, 0.86, 0.1), "Wall_Granite", None, 0.94)
    z = 0.1
    m.lathe([(0.3, z), (0.3, z + 0.08), (0.24, z + 0.14), (0.24, z + 0.2)], I, 8, closed=False)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        c = (sx * 0.17, sy * 0.17, z + 0.12)
        m.lathe([(0.07, 0), (0.06, 0.05), (0.055, 0.55), (0.075, 0.6), (0.075, 0.64)], I, 8, c, closed=False)
        m.lathe([(0.08, 0.64), (0.08, 0.67)], "Gold", 8, c, closed=False)
        m.lathe([(0.075, 0.66), (0.045, 0.76), (0.01, 0.84)], I, 8, c, closed=False)
        m.ball((c[0], c[1], c[2] + 0.88), 0.025, "Gold", 6)
    m.lathe([(0.13, z), (0.125, 0.95), (0.105, 1.7), (0.17, 1.78), (0.19, 1.84)], I, 8, closed=False)
    m.lathe([(0.2, 1.82), (0.205, 1.9), (0.12, 1.92)], "Gold", 16, closed=False)
    for k in range(12):
        t = k * math.pi / 6
        m.ball((0.195 * math.cos(t), 0.195 * math.sin(t), 1.93), 0.022, "Gold", 6)
    m.lathe([(0.09, 1.9), (0.07, 2.3), (0.06, 2.85)], I, 8, closed=False)
    for s in (-1, 1):
        arm = [(0, s * 0.04, 1.95), (0, s * 0.14, 2.2), (0, s * 0.3, 2.4), (0, s * 0.43, 2.55)]
        m.tube(spline(arm, 12), 0.04, I, 6)
        m.tube(spline([(0, s * 0.02, 2.62), (0, s * 0.2, 2.5), (0, s * 0.4, 2.52)], 8), 0.025, I, 6)
        for q in spline(arm, 9)[1:-1]:                          # the gilded beads under each arm
            m.ball((q[0], q[1] + s * 0.035, q[2] - 0.035), 0.026, "Gold", 6)
        m.lathe([(0.03, -0.1), (0.09, -0.02), (0.1, 0.02)], I, 8, (0, s * 0.43, 2.62), closed=False)
        lantern(m, 0, s * 0.43, 2.7)
    for s in (-1, 1):                                            # a gilded badge on both faces
        m.torus((s * 0.075, 0, 2.3), 0.09, 0.016, "Gold", 16, 6, (1, 0, 0))
        m.box((s * 0.075, 0, 2.3), (0.02, 0.05, 0.1), "Gold")
    lantern(m, 0, 0, 2.98, 1.08)
    return m


def street_lamp():
    """The tall black lamps along the road."""
    m, I = Mesh(), "Rail_Iron"
    m.lathe([(0.2, 0), (0.2, 0.12), (0.15, 0.18), (0.14, 1.1), (0.17, 1.16), (0.1, 1.24), (0.085, 3.4), (0.11, 3.46), (0.07, 3.54), (0.055, 7.0), (0.09, 7.06), (0.03, 7.14)], I, 12, closed=False)
    m.rod((0, -0.45, 6.55), (0, 0.45, 6.55), 0.022, I, 6)
    lantern(m, 0, 0, 7.2, 1.5, I, False)
    return m


def signal():
    """A traffic light."""
    m, I = Mesh(), "Rail_Iron"
    m.rod((0, 0, 0), (0, 0, 3.35), 0.057, I, 10)
    for s in (-1, 1):
        m.box((0, s * 0.17, 2.82), (0.3, 0.2, 0.96), I)
        for k, c in enumerate(("Light_Red", "Dark_Opening", "Dark_Opening")):
            z = 3.12 - k * 0.3
            m.lathe([(0.001, 0), (0.095, 0)], c, 12, (0, s * 0.277, z), (0, s, 0), closed=False)
            m.lathe([(0.115, 0), (0.115, 0.16)], I, 12, (0, s * 0.27, z), (0, s, 0), closed=False, a0=-10, a1=190)
    return m


def furniture(mats, root):
    lamp = make(bridge_lamp(), "Env_Lamp", mats, root)
    lamp.location = (float(line(34.8)), -34.8, STREET + EAST_WALL)
    spot = lambda x, e: (x + float(bend(x, e)), -e, STREET)
    tall = make(street_lamp(), "Env_Street_Lamp_1", mats, root)
    tall.location = spot(38.1, 22.0)
    copy(tall, "Env_Street_Lamp_2", spot(38.1, -14.0))
    copy(tall, "Env_Street_Lamp_3", spot(18.9, -23.0))
    light = make(signal(), "Env_Signal_1", mats, root)
    light.location = spot((ISLAND + ROAD) / 2, 16.5)
    m = Mesh()
    ribs = [(0.105, 0), (0.105, 0.42)] + [(r, 0.44 + 0.055 * k + dz) for k in range(9) for r, dz in ((0.088, 0.0), (0.108, 0.012), (0.108, 0.035), (0.088, 0.047))] + [(0.1, 0.96), (0.001, 1.0)]
    for x, es in ((38.0, np.arange(WEST + 2, EAST, 3.2)), (18.9, np.arange(-14.5, 1.0, 1.7))):
        for e in es:
            if min(abs(e - 22), abs(e + 14)) > 0.5 or x < 30:
                m.lathe(ribs, "Rail_Iron", 8, spot(x, e), closed=False)
    make(m, "Env_Bollards", mats, root)


# ---------------------------------------------------------------- people

SKIN = ("Skin_1", "Skin_2", "Skin_3")
HAIR = ("Hair_Dark", "Hair_Brown", "Hair_Gray")


def person(h=1.72, stride=0.0, turn=0.0, top="Cloth_Navy", legs="Cloth_Denim", skin=0, hair=0, coat=False, arms="down", hat=None, long_hair=False, bag=False, look=0.0):
    """A simple figure, standing at the origin and facing -Y. stride: meters between the feet. look: degrees the
    head tips back. arms: down, phone or point."""
    m = Mesh()
    k = h / 1.72

    def ring(cx, cy, z, rx, ry, n=12):
        a = np.arange(n) * 2 * math.pi / n
        return np.c_[cx + rx * np.cos(a), cy + ry * np.sin(a), np.full(n, z)]

    def loft(rows, mat, n=12):
        v = np.concatenate([ring(*r, n) for r in rows])
        f = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(len(rows) - 1) for j in range(n)]
        m.add(v, f + [list(range(n))[::-1], [(len(rows) - 1) * n + j for j in range(n)]], mat)

    for s in (-1, 1):
        f = -s * stride / 2                                     # one foot forward (-Y), one back
        lift = 0.05 if f > 0.05 else 0.0
        hip, knee, foot = (s * 0.085, 0, 0.88), (s * 0.09, f * 0.45 - 0.03 - lift * 0.6, 0.48), (s * 0.095, f, 0.09 + lift)
        m.tube(spline([hip, knee, foot], 8), [0.088, 0.083, 0.078, 0.07, 0.064, 0.06, 0.056, 0.052, 0.05][:len(spline([hip, knee, foot], 8))], legs, 10)
        toe = f - 0.06
        m.box((s * 0.095, toe, 0.045 + lift * 0.7), (0.095, 0.27, 0.09), "Shoe", None, 0.8)
    if coat:
        loft([(0, 0, 0.58, 0.2, 0.15 + stride * 0.12), (0, 0, 0.8, 0.185, 0.14), (0, 0, 1.0, 0.165, 0.115), (0, 0, 1.2, 0.19, 0.12), (0, 0, 1.36, 0.2, 0.108), (0, 0, 1.43, 0.13, 0.08), (0, 0, 1.47, 0.06, 0.06)], top)
    else:
        loft([(0, 0, 0.84, 0.165, 0.115), (0, 0, 0.95, 0.165, 0.115), (0, 0, 1.06, 0.152, 0.105), (0, 0, 1.2, 0.18, 0.115), (0, 0, 1.36, 0.195, 0.105), (0, 0, 1.43, 0.13, 0.08), (0, 0, 1.47, 0.06, 0.06)], top)
    for s in (-1, 1):
        a = (s * 0.2, 0, 1.37)
        swing = s * stride * 0.32
        if arms == "phone":
            el, ha = (s * 0.23, -0.1, 1.12), (s * 0.05, -0.36, 1.33)
        elif arms == "point" and s > 0:
            el, ha = (0.24, -0.25, 1.45), (0.2, -0.5, 1.62)
        else:
            el, ha = (s * 0.245, swing * 0.4 + 0.02, 1.1), (s * 0.24, swing - 0.05, 0.86)
        m.tube(spline([a, el, ha], 6), np.linspace(0.058, 0.037, len(spline([a, el, ha], 6))), top, 8)
        m.ball(ha, 0.042, SKIN[skin], 8, 1.2)
    if arms == "phone":
        m.box((0, -0.385, 1.39), (0.075, 0.012, 0.15), "Shoe")
    t = math.radians(look)
    neck = np.array([0, 0.0, 1.5])
    tip = lambda y, z: neck + np.array([0, y * math.cos(t) + z * math.sin(t), z * math.cos(t) - y * math.sin(t)])
    m.tube([(0, 0, 1.44), tip(-0.01, 0.07)], 0.05, SKIN[skin], 8)
    m.ball(tip(-0.02, 0.125), 0.083, SKIN[skin], 12, 1.3)
    m.ball(tip(-0.105, 0.115), 0.016, SKIN[skin], 6)
    if hat:
        m.lathe([(0.094, -0.01), (0.097, 0.05), (0.06, 0.11), (0.001, 0.125)], hat, 12, tip(-0.012, 0.155), tip(0, 1) - neck, closed=False)
    else:
        m.ball(tip(0.0, 0.147), 0.09, HAIR[hair], 12, 1.12)
    if long_hair:
        m.ball(tip(0.045, 0.05), 0.075, HAIR[hair], 10, 1.7)
    if bag:
        m.box((0, 0.17, 1.2), (0.27, 0.15, 0.4), "Cloth_Black", None, 0.85)
    c, s = math.cos(turn), math.sin(turn)
    return m, lambda v: np.c_[(v[:, 0] * c - v[:, 1] * s), (v[:, 0] * s + v[:, 1] * c), v[:, 2]] * k


def people(mats, root):
    W, E, N, S = math.pi / 2 * 2, 0.0, math.pi / 2, -math.pi / 2     # which way they face
    crowd = [                                                   # x, e, facing, who
        (16.9, 19.5, W, dict(stride=0.62, top="Cloth_Olive", legs="Cloth_Tan", hair=1)),
        (15.2, 13.0, E, dict(h=1.66, stride=0.55, top="Cloth_Cream", legs="Cloth_Denim", long_hair=True, hair=1)),
        (15.8, 12.3, E + 0.1, dict(h=1.8, stride=0.6, top="Cloth_Navy", legs="Cloth_Black", skin=1)),
        (17.6, 5.2, S, dict(h=1.7, arms="phone", look=22, top="Cloth_Red", legs="Cloth_Denim", bag=True)),
        (18.3, 4.2, S - 0.25, dict(h=1.78, arms="point", look=20, top="Cloth_Gray", legs="Cloth_Tan", skin=2)),
        (18.2, 6.3, S + 0.3, dict(h=1.24, look=26, top="Cloth_Yellow", legs="Cloth_Denim", hair=1)),
        (14.3, -1.8, W, dict(h=1.74, stride=0.58, top="Cloth_Black", legs="Cloth_Gray", coat=True, hair=2)),
        (16.4, -9.0, E + 0.15, dict(h=1.63, stride=0.5, top="Cloth_Teal", legs="Cloth_Black", coat=True, long_hair=True, skin=1)),
        (15.0, -17.5, W, dict(h=1.82, stride=0.64, top="Cloth_Denim", legs="Cloth_Tan", hat="Cloth_Gray")),
        (18.2, 31.0, E, dict(h=1.69, stride=0.55, top="Cloth_Red", legs="Cloth_Black", coat=True, long_hair=True)),
        (39.6, 9.0, S, dict(h=1.75, arms="phone", look=14, top="Cloth_Navy", legs="Cloth_Tan", hair=1)),
        (39.3, 7.9, S + 0.2, dict(h=1.64, look=16, top="Cloth_Red", legs="Cloth_Black", long_hair=True, coat=True)),
        (40.2, -6.0, E, dict(h=1.77, stride=0.6, top="Cloth_Gray", legs="Cloth_Denim", bag=True, skin=2)),
    ]
    m = Mesh()
    for x, e, facing, who in crowd:
        body, pose = person(turn=facing, **who)
        spot = np.array([x + float(bend(x, e)), -e, STREET])
        m.join(body, lambda v: pose(v) + spot)
    make(m, "Env_People", mats, root, smooth=60.0)


def build(mats):
    from shapes import empty
    root = empty("Street", (0, 0, 0), None, 3)
    ground(mats, root)
    low_wall(mats, root)
    railings(mats, root)
    gate(mats, root)
    furniture(mats, root)
    people(mats, root)
