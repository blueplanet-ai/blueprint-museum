"""Builds the Saturn V for Apollo 11 (vehicle SA-506) on its launch platform. Used by build_model.py.

Lengths here are inches and heights are NASA's vehicle stations, so they can be checked against the
flight manual: station 100 is the F-1 engines' gimbal plane and the first and second stages meet at
1541. make() converts to meters, with the launch platform's deck at station 10.
"""

import math

import numpy as np

from shapes import Mesh, corrugated, dome, empty, make, polar, spline, world

IN = 0.0254
DECK = 14.3                      # platform deck above the pad, meters
DECK_STATION = 10
R1, R3, RS = 198.0, 130.0, 77.0  # stage radii: first and second, third, spacecraft
FIN = [-22.5, 67.5, 157.5, -112.5]
SHEETS = {"first": (100, 1541), "second": (1541, 2519), "third": (2519, 3750)}


def height(station):
    return DECK + (station - DECK_STATION) * IN


def at(station, deg=0.0, r=0.0):
    p = polar(deg, r * IN)
    return (float(p[0]), float(p[1]), height(station))


def vmap(sheet):
    a, b = SHEETS[sheet]
    return lambda z: (z - a) / (b - a)


def shell(r0, z0, r1, z1, mat, sheet, thick=2.0, n=128, a0=-180, a1=180):
    """A smooth painted skin with an inner face, so that a cut shows its edge."""
    m = Mesh()
    full = a1 - a0 >= 360
    d = np.linspace(a0, a1, n, endpoint=not full)
    m.rings(d, [(r0, z0), (r1, z1)], mat, vmap(sheet), closed=False, full=full)
    m.rings(d, [(r1, z1), (r1 - thick, z1), (r0 - thick, z0), (r0, z0)], "Structure", closed=False, full=full)
    return m


def ribbed(r0, z0, r1, z1, count, tall, mat, sheet, base=0.62, crest=0.36, ends=1.5, thick=2.0):
    """A skin with hat-section ribs standing out of it and a plain ring at each end."""
    d, h = corrugated(count, base, crest, tall)
    slope = lambda z: r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    m = Mesh()
    m.rings(d, [(r0, z0), (r0, z0 + ends), (slope(z0 + ends * 1.5) + h, z0 + ends * 1.5), (slope(z1 - ends * 1.5) + h, z1 - ends * 1.5), (r1, z1 - ends), (r1, z1)], mat, vmap(sheet), closed=False)
    k = np.linspace(-180, 180, 96, endpoint=False)
    m.rings(k, [(r1, z1), (r1 - thick, z1), (r0 - thick, z0), (r0, z0)], "Structure", closed=False)
    return m


def tank(mesh, r, z0, z1, h0, h1, mat, thick=1.6, n=72, low=None, high=None):
    """A closed propellant tank: ellipsoidal ends of heights h0 (below) and h1 (above; negative dips in)."""
    def outline(q):
        bottom = dome(r - q, abs(h0) - q * (1 if h0 > 0 else -1), z0, up=h0 < 0)[::-1]
        top = dome(r - q, abs(h1) - q * (1 if h1 > 0 else -1), z1, up=h1 > 0)
        return bottom + top
    mesh.lathe(outline(0), mat, n, closed=False)
    mesh.lathe(outline(thick)[::-1], mat, n, closed=False)
    return mesh


def spindle(mesh, deg, r, z0, z1, wide, tall, mat, nose=0.3, tail=0.3, sheet=None, n=9):
    """A streamlined blister lying on the skin: half-round, tapering to a point at both ends."""
    t = np.r_[np.linspace(0, tail, 5), np.linspace(tail, 1 - nose, 3)[1:-1], np.linspace(1 - nose, 1, 6)]
    s = np.where(t < tail, np.sin(np.clip(t / tail, 0, 1) * math.pi / 2) ** 0.8, np.where(t > 1 - nose, np.sin(np.clip((1 - t) / nose, 0, 1) * math.pi / 2) ** 0.8, 1))
    a = np.linspace(-1, 1, n)
    v, f = [], []
    for q, k in zip(t, s):
        k = max(k, 0.02)
        for x in a:
            y = math.sqrt(max(0, 1 - x * x))
            v.append(polar(deg + math.degrees(x * k * wide / 2 / r), r - 1.5 + y * k * tall, z0 + (z1 - z0) * q))
    m = len(t)
    for i in range(m - 1):
        for j in range(n - 1):
            f.append([i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j])
    return mesh.add(np.array(v), f, mat)


def raceway(mesh, deg, r, z0, z1, wide, tall, mat, sheet=None):
    """A long flat cable tunnel along the skin, painted like the skin under it."""
    k = math.degrees(wide / 2 / r)
    prof = [(-k, r - 1), (-k, r + tall * 0.7), (-k * 0.7, r + tall), (k * 0.7, r + tall), (k, r + tall * 0.7), (k, r - 1)]
    zs = np.linspace(z0, z1, 2)
    v = np.array([polar(deg + a, q, z) for z in zs for a, q in prof])
    n = len(prof)
    f = [[j, j + 1, n + j + 1, n + j] for j in range(n - 1)] + [list(range(n))[::-1], list(range(n, 2 * n))]
    uv = None
    if sheet:
        m = vmap(sheet)
        u = [((deg + a + 180) % 360) / 360 for a, _ in prof]
        uv = [[(u[j], m(z0)), (u[j + 1], m(z0)), (u[j + 1], m(z1)), (u[j], m(z1))] for j in range(n - 1)]
        uv += [[(q, m(z0)) for q in u[::-1]], [(q, m(z1)) for q in u]]
    return mesh.add(v, f, mat, uv)


# ---------------------------------------------------------------- engines (gimbal at the origin, nozzle down)

def f1_engine():
    """The F-1: 222 in long and 146 in across the nozzle, in its foil heat wrap."""
    m = Mesh()
    bell = [(19.5, -30), (19.5, -46), (17.6, -53), (19.4, -60), (25, -72), (32.5, -90), (39.5, -110), (45.8, -130), (50.4, -146)]
    skirt = [(50.4, -146), (55.5, -164), (61, -186), (66.3, -208), (70, -222)]
    for prof, mat in ((bell, "F1_Bell"), (skirt, "F1_Skirt")):
        m.lathe(prof[::-1], mat, 72, closed=False)
        m.lathe([(r - 1.8, z) for r, z in prof], "Nozzle_Inside", 72, closed=False)
    m.lathe([(68.2, -222), (71.5, -222), (71.5, -218), (69, -218)], "Steel", 72)
    for z, r in ((-68, 23), (-82, 29), (-97, 35.2), (-113, 40.7), (-128, 45.2)):
        m.lathe([(r - 0.5, z - 1.3), (r + 1.9, z - 1.3), (r + 1.9, z + 1.3), (r - 1.2, z + 1.3)], "F1_Band", 72)
    for z in (-160, -171, -182, -193, -204, -213):
        r = np.interp(z, [-222, -208, -186, -164, -146], [70, 66.3, 61, 55.5, 50.4])
        m.lathe([(r - 0.3, z - 1.6), (r + 1.8, z - 1.3), (r + 1.8, z + 1.3), (r - 0.6, z + 1.6)], "F1_Band", 72)
    # Exhaust manifold: a pipe around the nozzle that tapers away from the turbine
    d = np.linspace(0, 360, 60, endpoint=False)
    size = 5.2 + 5.4 * (0.5 + 0.5 * np.cos(np.radians(d - 90)))
    p = polar(d, 51.5 + size * 0.75, -146)
    m.tube(p, size, "F1_Wrap", 14, closed=True)
    for a in range(0, 360, 20):
        s = 5.2 + 5.4 * (0.5 + 0.5 * math.cos(math.radians(a - 90)))
        t = polar(a + 90, 1)
        m.lathe([(s + 0.1, -0.7), (s + 1.1, -0.7), (s + 1.1, 0.7), (s + 0.1, 0.7)], "F1_Band", 16, center=polar(a, 51.5 + s * 0.75, -146), axis=t)
    # Injector, oxygen dome and gimbal
    m.lathe([(19, -31), (22.5, -31), (22.5, -26), (21.5, -24), (17, -18), (12, -14), (0.1, -14)], "Steel", 48, closed=False)
    m.lathe([(8, -14), (8, -8), (11, -6), (11, -1), (0.1, -1)], "Steel_Dark", 24, closed=False)
    m.ball((0, 0, -3), 7, "Steel", 20)
    for a in range(0, 360, 15):
        m.box(polar(a, 21.8, -28.5), (1.2, 1.2, 6.5), "Steel_Dark")
    # Turbopump beside the chamber: oxygen inlet, two volutes, turbine and heat exchanger
    x = 43.0
    c = (x, 0, 0)
    m.lathe([(0.1, 2), (9, 2), (9, -4), (10.5, -6), (10.5, -14), (15, -18), (17, -23), (17, -29), (13, -33), (13, -37), (18, -41), (18, -49), (13, -53), (11, -58), (17.5, -62), (19, -66), (19, -73), (15.5, -77), (15, -88), (17.5, -92), (17.5, -112), (13.5, -120), (13, -128)][::-1], "Steel", 40, center=c, closed=False)
    m.torus((x, 0, -26), 16.5, 5.2, "Steel_Dark", 40, 12)
    m.torus((x, 0, -45), 17, 4.8, "Steel_Dark", 40, 12)
    for z in (-62, -76, -92, -112):
        m.lathe([(17, z - 1), (20.5, z - 1), (20.5, z + 1), (17, z + 1)], "F1_Band", 40, center=c)
    m.tube(spline([(x, 0, -124), (x + 2, 0, -134), (x + 8, 0, -142), (x + 17, 0, -146)], 16), 11.5, "F1_Wrap", 18)
    # High-pressure ducts from the pump to the dome
    for s in (-1, 1):
        m.tube(spline([(x - 6, s * 15, -26), (x - 16, s * 25, -24), (16, s * 25, -14), (4, s * 15, -12), (0, s * 9, -17)], 26), 4.4, "Steel", 12)
        m.tube(spline([(x - 4, s * 17, -45), (x - 14, s * 29, -44), (15, s * 31, -36), (4, s * 27, -30), (0, s * 20, -30)], 26), 4.0, "Steel_Dark", 12)
        m.tube([(x, s * 8, 6), (x, s * 8, -8)], 6, "Steel", 14)
        # steering actuators
        m.rod((-6 * 1, s * 24, 2), (-12, s * 40, -52), 3.6, "Steel_Dark", 12)
        m.rod((-6, s * 24, 2), (-9, s * 32, -24), 5.0, "Steel", 14)
        m.rod((-12, s * 40, -52), (-10, s * 22, -56), 2.2, "Steel_Dark", 8)
    m.tube(spline([(x + 8, 0, -20), (x + 22, 4, -30), (x + 24, 6, -52), (x + 14, 4, -66)], 20), 3.0, "Steel", 10)
    m.ball((x + 23, 5, -52), 6.4, "Steel", 18)
    # Lines and control boxes around the chamber's neck
    for a, r, z in ((150, 24.5, -34), (210, 24.5, -34)):
        m.tube(polar(np.linspace(a - 50, a + 50, 20), r, z), 1.1, "Steel_Dark", 8)
    for a in (120, 165, 195, 240):
        m.tube(spline([polar(a, 24.4, -34), polar(a + 3, 26, -48), polar(a + 3, 25.6, -64)], 12), 0.9, "Steel_Dark", 8)
    for a in (142, 180, 218):
        m.box(polar(a, 25, -45), (6, 11, 13), "Steel" if a == 180 else "Steel_Dark", [polar(a, 1), polar(a + 90, 1), (0, 0, 1)])
    return m


def j2_engine():
    """The J-2: 133 in long and 80 in across the nozzle, wound from steel tubes."""
    m = Mesh()
    prof = [(9.4, -14), (9.4, -24), (7.6, -30), (9.6, -36), (14.5, -45), (20, -57), (25.5, -73), (30.5, -91), (35, -110), (39, -133)]
    m.lathe(prof[::-1], "J2_Bell", 64, closed=False)
    m.lathe([(r - 1.2, z) for r, z in prof], "Nozzle_Inside", 64, closed=False)
    for z in (-66, -80, -94, -108, -120, -131):
        r = np.interp(z, [-133, -110, -91, -73, -57], [39, 35, 30.5, 25.5, 20])
        m.lathe([(r - 0.4, z - 0.9), (r + 1.3, z - 0.9), (r + 1.3, z + 0.9), (r - 0.4, z + 0.9)], "Steel", 64)
    m.torus((0, 0, -58), 23.5, 3.6, "Steel", 48, 12)
    m.lathe([(9, -15), (12, -15), (12, -11), (11, -8), (8, -5), (0.1, -5)], "Steel", 32, closed=False)
    m.lathe([(5, -6), (5, -2), (7, -1), (7, 1), (0.1, 1)], "Steel_Dark", 20, closed=False)
    for s, z, h, r in ((-1, -34, 34, 8.5), (1, -30, 24, 9.5)):                       # hydrogen and oxygen pumps
        c = (s * 24, 0, z)
        m.lathe([(0.1, -h / 2), (r * 0.8, -h / 2), (r, -h / 2 + 3), (r, -h / 6), (r * 0.7, 0), (r, h / 6), (r, h / 2 - 4), (r * 0.6, h / 2), (0.1, h / 2)], "Steel", 24, center=c, closed=False)
        m.torus((s * 24, 0, z - h / 5), r, 2.6, "Steel_Dark", 24, 10)
        m.tube(spline([(s * 24, 0, z + h / 2), (s * 24, 0, 0), (s * 22, 0, 16)], 10), 4.4, "Foil_Silver", 14)
        m.tube(spline([(s * 24, 7, z - h / 5), (s * 18, 15, -26), (s * 8, 12, -14), (0, 9, -12)], 20), 2.4, "Steel", 10)
        m.tube(spline([(s * 24, -6, z - h / 2 + 2), (s * 26, -10, -52), (s * 20, -12, -58)], 14), 3.0, "Steel_Dark", 10)
    m.ball((6, -17, -20), 7.2, "Steel", 20)                                          # start tank
    m.box((-9, -17, -24), (9, 6, 12), "Steel_Dark")
    m.box((9, 17, -26), (8, 6, 10), "Steel_Dark")
    for s in (-1, 1):
        m.rod((s * 8, 14, 6), (s * 16, 20, -34), 2.2, "Steel", 10)
    return m


def sps_engine():
    """The service module's engine: the long bell hangs into the adapter."""
    m = Mesh()
    prof = [(9, 6), (9, -4), (6.4, -10), (9.5, -17), (16, -28), (24, -44), (32, -64), (39.5, -86), (45, -106), (49, -123)]
    m.lathe(prof[::-1], "SPS_Bell", 72, closed=False)
    m.lathe([(r - 1, z) for r, z in prof], "Nozzle_Inside", 72, closed=False)
    m.lathe([(24.5, -46), (27.2, -46), (27.2, -43), (23.5, -43)], "Steel", 72)
    m.lathe([(48.5, -123), (50.2, -123), (50.2, -120), (48, -120)], "Steel", 72)
    m.lathe([(0.1, 14), (8, 14), (11, 10), (11, 6), (9, 6)][::-1], "Steel", 32, closed=False)
    m.box((14, 0, 4), (10, 14, 12), "Steel_Dark")
    return m


def flame(length, r0, r1, kind="Flame", shells=((1.0, 1.0), (0.72, 0.8), (0.42, 0.55))):
    """Exhaust: nested glowing shells, bright inside. Kerosene burns orange; hydrogen and Eagle's propellants
    are nearly invisible in space, so they use the pale "Haze". The first stage's "Blaze" is almost white.
    shells: the radius and length of each, as shares."""
    m = Mesh()
    for (k, l), mat in zip(shells, (f"{kind}_Outer", f"{kind}_Mid", f"{kind}_Core")):
        t = np.linspace(0, 1, 14)
        r = (r0 + (r1 - r0) * np.sin(np.minimum(1, t * 1.7) * math.pi / 2)) * k * np.where(t > 0.55, np.clip(np.cos((t - 0.55) / 0.45 * math.pi / 2), 0, 1) ** 0.7, 1)
        m.lathe([(max(q, 0.01), -length * l * u) for q, u in zip(r, t)][::-1], mat, 36, closed=False)
    return m


# ---------------------------------------------------------------- the vehicle

def first_stage(mats, root):
    put = helper(root, mats)
    skin = Mesh()
    skin.join(ribbed(R1, 112, R1, 328, 112, 3.6, "Skin_First", "first"))
    skin.join(shell(R1 + 0.6, 328, R1 + 0.6, 602, "Skin_First", "first"))
    skin.join(ribbed(R1, 602, R1, 864, 112, 4.6, "Skin_First", "first"))
    skin.join(shell(R1, 864, R1, 1401, "Skin_First", "first"))
    skin.join(ribbed(R1, 1401, R1, 1541, 216, 1.7, "Skin_First", "first"))
    raceway(skin, 33, R1, 120, 1400, 15, 7, "Skin_First", "first")
    raceway(skin, 213 - 360, R1, 120, 1400, 15, 7, "Skin_First", "first")
    for d in (33, 213):
        for z in range(200, 600, 78):
            raceway(skin, d, R1, z, z + 3, 18, 8.4, "White")
    put(skin, "S1_Skin")

    # Engine fairings: half-cones over the outer engines, painted down to the bare metal lip
    fair = Mesh()
    fins = Mesh()
    for i, d in enumerate(FIN):
        c = 188.0
        rows = []
        for z in (340, 300, 250, 200, 150, 102):
            t = (340 - z) / 238
            rows.append((z, 4 + 54 * t))
        n = 25
        v = []
        for z, r in rows:
            for a in np.linspace(-118, 118, n):
                q = polar(d, c, z) + polar(d + a, r, 0)
                v.append(q)
        f = [[k * n + j, (k + 1) * n + j, (k + 1) * n + j + 1, k * n + j + 1] for k in range(len(rows) - 1) for j in range(n - 1)]
        fair.add(v, f, "White")
        fair.add(np.array(v) - polar(d, 1.5), [q[::-1] for q in f], "Structure")
        lip = [(58.2, 102), (58.6, 99), (62, 40), (60.5, 40), (57, 102)][::-1]
        t = Mesh().lathe(lip, "Fairing_Metal", 40, a0=d - 128, a1=d + 128)
        fair.join(t, lambda v, d=d: v + polar(d, c))
        for a in range(-108, 109, 24):
            q0, q1 = polar(d, c, 100) + polar(d + a, 60, 0), polar(d, c, 42) + polar(d + a, 62.6, 0)
            fair.rod(q0, q1, 0.9, "Fairing_Metal", 6)
        # Fins: 108 in out from the fairing, swept, with a lettered box on each side
        s0, s1 = 232, 378
        side = polar(d + 90, 1)
        o = [(s0, 188), (s0, 50), (s1, 50), (s1, 114)]
        half = {s0: 7.0, s1: 3.2}
        v = [polar(d, r, z) + side * e * half[r] for e in (-1, 1) for r, z in o]
        mid = [polar(d, s0, 196), polar(d, s0, 44), polar(d, s1 + 1, 46), polar(d, s1 + 1, 120)]
        v += mid
        fins.add(v, [[0, 1, 2, 3], [7, 6, 5, 4]], "Fin_Metal")
        for a in range(4):
            b = (a + 1) % 4
            fins.add(v, [[b, a, 8 + a, 8 + b], [4 + a, 4 + b, 8 + b, 8 + a]], "Fin_Metal")
        for e in (-1, 1):
            q = polar(d, 330, 104) + side * e * 5.6
            out = polar(d, 1) * e
            axes = [out, [0, 0, 1], side * e]
            fins.box(q, (17, 21, 0.8), "White", axes)
            glyph(fins, "ABCD"[i], q + side * e * 0.7, out, np.array([0, 0, 1.0]), side * e, 9, 13, 2.2, "Black")
    put(fair, "S1_Fairings")
    put(fins, "S1_Fins")

    bottom = Mesh()
    bottom.lathe([(0.5, 108), (196, 108), (196, 113), (0.5, 113)], "Heat_Shield", 96)
    for d in range(0, 360, 15):
        bottom.rod(polar(d, 20, 107.6), polar(d, 194, 107.6), 0.7, "Structure", 4)
    for r in (60, 110, 160):
        bottom.torus((0, 0, 107.6), r, 0.7, "Structure", 72, 4)
    for d in FIN:
        bottom.lathe([(26, 104), (30, 104), (30, 109), (26, 109)], "Steel_Dark", 40, center=polar(d, 182))
    bottom.lathe([(26, 104), (30, 104), (30, 109), (26, 109)], "Steel_Dark", 40)
    put(bottom, "S1_Base")

    thrust = Mesh()                                          # crossed beams that carry the engines
    for a in (FIN[0], FIN[1]):
        x, y = polar(a, 1), polar(a + 90, 1)
        thrust.box((0, 0, 150), (380, 10, 62), "Structure", [x, y, (0, 0, 1)])
        for z in (120, 180):
            thrust.box((0, 0, z), (380, 26, 3), "Structure", [x, y, (0, 0, 1)])
    for z in (140, 190, 240, 290):
        thrust.lathe([(184, z - 2), (195, z - 2), (195, z + 2), (184, z + 2)], "Structure", 72)
    put(thrust, "S1_Thrust_Frame")

    fuel, lox = Mesh(), Mesh()
    tank(fuel, 194, 330, 602, 112, 112, "Tank_Fuel")
    tank(lox, 194, 864, 1401, 112, 112, "Tank_Oxygen")
    for z in range(360, 600, 60):
        fuel.lathe([(178, z - 1), (192, z - 1), (192, z + 1), (178, z + 1)], "Structure", 72)
    for z in range(900, 1400, 62):
        lox.lathe([(174, z - 1), (192, z - 1), (192, z + 1), (174, z + 1)], "Structure", 72)
    for k in range(4):
        q = polar(45 + 90 * k, 120)
        lox.lathe([(0.2, 890), (8, 896), (11, 908), (11, 1112), (8, 1124), (0.2, 1130)], "Helium", 24, center=q, closed=False)
    put(fuel, "S1_Tank_Fuel")
    put(lox, "S1_Tank_Oxygen")
    ducts = Mesh()
    for d, r in [(a, 74) for a in FIN] + [(0, 0)]:
        q, e = polar(d, r), polar(d, 182 if r else 0)
        side = polar(d, 43) if r else polar(FIN[0], 43)
        end = e + side * (-1 if r else 1)
        ducts.tube(spline([q + [0, 0, 772], q + [0, 0, 640], q + [0, 0, 330], q + [0, 0, 235], (q + end) / 2 + [0, 0, 185], end + [0, 0, 130], end + [0, 0, 106]], 42), 10, "Pipe_Oxygen", 18)
    put(ducts, "S1_Pipes_Oxygen")

    f1 = f1_engine()
    made = None
    for i, d in enumerate([*FIN, 0]):
        p = at(100, d, 182 if i < 4 else 0)
        g = empty(f"Gimbal_F1_{i + 1}", p, root)
        turn = (FIN[i] if i < 4 else FIN[0])
        name = f"S1_Engine_{i + 1}"
        if made is None:
            made = make(f1, name, mats, g, IN)
            o = made
        else:
            o = made.copy()
            o.name = name
            made.users_collection[0].objects.link(o)
            o.parent = g
        # the pump (+X in the engine's own axes) faces the middle of the stage
        o.rotation_euler = (0, 0, math.radians(turn - 90 + (180 if i < 4 else 0)))


def glyph(mesh, ch, center, right, up, out, w, h, s, mat):
    """A raised block letter from bars. right, up and out are unit vectors."""
    bars = {"A": [((-1, -1), (0, 1)), ((0, 1), (1, -1)), ((-0.6, -0.25), (0.6, -0.25))],
            "B": [((-1, -1), (-1, 1)), ((-1, 1), (0.7, 1)), ((-1, 0), (0.7, 0)), ((-1, -1), (0.7, -1)), ((0.9, 0.8), (0.9, 0.15)), ((0.9, -0.15), (0.9, -0.8))],
            "C": [((-1, -0.75), (-1, 0.75)), ((-0.75, 1), (0.9, 1)), ((-0.75, -1), (0.9, -1)), ((0.95, 0.9), (0.95, 0.5)), ((0.95, -0.9), (0.95, -0.5))],
            "D": [((-1, -1), (-1, 1)), ((-1, 1), (0.5, 1)), ((-1, -1), (0.5, -1)), ((0.95, 0.7), (0.95, -0.7))]}[ch]
    right, up, out = (np.asarray(q, float) for q in (right, up, out))
    k = np.array([w / 2 - s / 2, h / 2 - s / 2])
    for a, b in bars:
        a, b = np.array(a) * k, np.array(b) * k
        d = b - a
        l = np.linalg.norm(d)
        d = d / l
        x = right * d[0] + up * d[1]
        mid = (a + b) / 2
        mesh.box(np.asarray(center) + right * mid[0] + up * mid[1], (l + s, s, 0.6), mat, [x, np.cross(out, x), out])


def helper(root, mats):
    """put(mesh, name, parent): make an object from station coordinates under an empty."""
    org = np.array([0, 0, DECK - DECK_STATION * IN])

    def put(mesh, name, parent=root):
        return make(mesh, name, mats, parent, IN, world(parent) - org)
    return put


def interstage(mats, root):
    put = helper(root, mats)
    m = ribbed(R1, 1541, R1, 1760, 216, 1.7, "Skin_Second", "second")
    for d in FIN:
        spindle(m, d, R1, 1556, 1706, 16, 13, "White", 0.34, 0.16)
        m.lathe([(4, 0), (6.2, -13), (5.6, -13), (3.4, 0)], "Steel_Dark", 20, center=polar(d, R1 + 6, 1560), axis=polar(d, -0.22, 1))
    for z in (1590, 1640, 1690, 1735):
        m.lathe([(186, z - 1.5), (195, z - 1.5), (195, z + 1.5), (186, z + 1.5)], "Structure", 72)
    put(m, "Ring_Interstage")


def second_stage(mats, root):
    put = helper(root, mats)
    m = ribbed(R1, 1760, R1, 1848, 216, 1.7, "Skin_Second", "second")
    m.join(shell(R1 + 1.0, 1848, R1 + 1.0, 2420, "Skin_Second", "second"))
    m.join(ribbed(R1, 2420, R1, 2519, 216, 1.7, "Skin_Second", "second"))
    for d, z1 in [(a, 2000) for a in FIN] + [(-55, 2000)]:
        spindle(m, d, R1, 1764, z1, 17, 15, "White", 0.5, 0.2)
    spindle(m, 84, R1, 1764, 1886, 26, 18, "White", 0.45, 0.35)
    raceway(m, 229.5 - 360, R1, 1850, 2450, 10, 4, "Skin_Second", "second")
    put(m, "S2_Skin")
    cone = ribbed(R1, 2519, R3, 2746, 144, 2.2, "Skin_Third", "third")
    for k in range(4):                                        # the braking rockets ride on the tapered ring
        d = 0 + 90 * k
        p = polar(d, 172, 2600)
        ax = polar(d, -(R1 - R3) / 227, 1)
        cone.lathe([(0.2, 30), (3, 22), (5, 10), (5.4, 0), (5.4, -26), (3, -30), (0.2, -30)][::-1], "White", 18, center=p + polar(d, 5), axis=ax, closed=False)
    for z in (2560, 2610, 2660, 2710):
        r = R1 + (R3 - R1) * (z - 2519) / 227
        cone.lathe([(r - 12, z - 1.5), (r - 2.5, z - 1.5), (r - 2.5, z + 1.5), (r - 12, z + 1.5)], "Structure", 72)
    put(cone, "S2_Interstage")

    h2, o2 = Mesh(), Mesh()
    # One shared wall: the oxygen tank's domed top is also the floor of the hydrogen tank
    tank(o2, 194, 1866, 1872, 118, 118, "Tank_Oxygen")
    for z in (1840, 1866, 1892):
        o2.lathe([(170, z - 1), (184, z - 1), (184, z + 1), (170, z + 1)], "Structure", 72)
    d0 = dome(194, 122, 1876)
    h2.lathe(d0[::-1] + [(194, 2387)] + dome(194, 118, 2387)[1:], "Tank_Hydrogen", 72, closed=False)
    h2.lathe(([(max(r - 1.6, 0.02), z + 1.6) for r, z in d0[::-1]] + [(192.4, 2387)] + [(max(r - 1.6, 0.02), z - 1.6) for r, z in dome(194, 118, 2387)[1:]])[::-1], "Tank_Hydrogen", 72, closed=False)
    for z in range(1930, 2390, 76):
        h2.lathe([(182, z - 1), (192, z - 1), (192, z + 1), (182, z + 1)], "Structure", 72)
    put(o2, "S2_Tank_Oxygen")
    put(h2, "S2_Tank_Hydrogen")
    t = Mesh()
    t.join(ribbed(116, 1722, R1 - 4, 1846, 108, 2.0, "Primer", "second"))
    for a in (FIN[0], FIN[1]):
        t.box((0, 0, 1722), (232, 12, 18), "Structure", [polar(a, 1), polar(a + 90, 1), (0, 0, 1)])
    t.lathe([(10, 1640), (150, 1640), (150, 1644), (10, 1644)], "Heat_Shield", 72)
    put(t, "S2_Thrust_Frame")
    pipes = Mesh()
    for d in FIN:
        a, e = polar(d, 24), polar(d, 105)
        pipes.tube(spline([a + [0, 0, 1756], a * 1.6 + [0, 0, 1738], e * 0.86 + [0, 0, 1718]], 14), 5, "Pipe_Oxygen", 14)
        o = polar(d, R1 + 3)
        pipes.tube(spline([o + [0, 0, 1880], o + [0, 0, 1830], polar(d, R1 - 10, 1790), polar(d, 128, 1720)], 24), 4, "Pipe_Hydrogen", 14)
    put(pipes, "S2_Pipes")
    j2 = j2_engine()
    made = None
    for i, d in enumerate([*FIN, 0]):
        o = engine(made, j2, f"S2_Engine_{i + 1}", mats, empty(f"Gimbal_J2_{i + 1}", at(1700, d, 105 if i < 4 else 0), root), d if i < 4 else 0)
        made = made or o
    return made


def engine(made, mesh, name, mats, parent, turn):
    if made is None:
        o = make(mesh, name, mats, parent, IN)
    else:
        o = made.copy()
        o.name = name
        made.users_collection[0].objects.link(o)
        o.parent = parent
    o.rotation_euler = (0, 0, math.radians(turn))
    return o


def third_stage(mats, root, j2):
    put = helper(root, mats)
    m = ribbed(R3, 2746, R3, 2832, 108, 2.0, "Skin_Third", "third")
    m.join(shell(R3 + 0.8, 2832, R3 + 0.8, 3107, "Skin_Third", "third"))
    m.join(ribbed(R3, 3107, R3, 3222, 108, 2.0, "Skin_Third", "third"))
    raceway(m, -110, R3, 2750, 3215, 11, 5, "Skin_Third", "third")
    raceway(m, 72, R3, 2750, 3215, 11, 5, "Skin_Third", "third")
    put(m, "S3_Skin")
    pods = Mesh()
    for d in (20, 200):                                       # steering pods, each with four small thrusters
        x, y = polar(d, 1), polar(d + 90, 1)
        spindle(pods, d, R3, 2742, 2838, 36, 22, "White", 0.42, 0.2, n=13)
        q = polar(d, R3 + 12, 2752)
        for e in (-1, 1):
            pods.lathe([(1.6, 0), (4.2, 11), (3.6, 11), (1.2, 0)], "Steel_Dark", 16, center=q + y * e * 13, axis=y * e)
        pods.lathe([(1.6, 0), (4.6, 12), (4, 12), (1.2, 0)], "Steel_Dark", 16, center=q + x * 6, axis=x)
        pods.lathe([(1.6, 0), (4.0, 10), (3.4, 10), (1.2, 0)], "Steel_Dark", 16, center=q + [0, 0, -6], axis=(0, 0, -1))
    for d in (130, 310):                                      # small solid motors that settle the propellant
        spindle(pods, d, R3, 2752, 2800, 12, 11, "White", 0.4, 0.2)
    put(pods, "S3_Steering_Pods")
    tk, lx = Mesh(), Mesh()
    tank(lx, 126, 2826, 2830, 104, 78, "Tank_Oxygen")
    d0 = dome(126, 81, 2834)
    out = d0[::-1] + [(126, 3107)] + dome(126, 108, 3107)[1:]
    tk.lathe(out, "Tank_Hydrogen", 72, closed=False)
    tk.lathe(([(max(r - 1.6, 0.02), z + 1.6) for r, z in d0[::-1]] + [(124.4, 3107)] + [(max(r - 1.6, 0.02), z - 1.6) for r, z in dome(126, 108, 3107)[1:]])[::-1], "Tank_Hydrogen", 72, closed=False)
    for z in range(2880, 3107, 45):
        tk.lathe([(116, z - 0.8), (124, z - 0.8), (124, z + 0.8), (116, z + 0.8)], "Structure", 72)
    for k in range(8):
        tk.ball(polar(20 + k * 14, 108, 2925), 12.5, "Helium", 20)
    put(lx, "S3_Tank_Oxygen")
    put(tk, "S3_Tank_Hydrogen")
    t = Mesh()
    t.join(ribbed(26, 2664, 92, 2752, 60, 1.6, "Primer", "third"))
    for k in range(8):
        t.ball(polar(k * 45 + 10, 74, 2708), 9.5, "Helium", 18)
    t.tube(spline([(24 * 1, 0, 2722), (25, 0, 2700), (24, 0, 2672)], 8), 4.4, "Pipe_Oxygen", 14)
    t.tube(spline([(-118, 0, 2840), (-104, 0, 2770), (-60, 0, 2690), (-24, 0, 2672)], 20), 4.4, "Pipe_Hydrogen", 14)
    put(t, "S3_Thrust_Frame")
    engine(j2, None, "S3_Engine", mats, empty("Gimbal_J2_Third", at(2655), root), 0)

    # Instrument unit: the black ring that steered the rocket
    iu = shell(R3, 3222, R3, 3258, "Skin_Third", "third")
    q = polar(-6, R3 + 1.2, 3246)
    iu.box(q, (25, 2.5, 22), "White", [polar(84, 1), polar(-6, 1), (0, 0, 1)])
    for d in (8, -30, 20, 118, 205, 260):
        iu.box(polar(d, R3 + 0.6, 3232), (7, 1.6, 8), "White", [polar(d + 90, 1), polar(d, 1), (0, 0, 1)])
    put(iu, "IU_Skin")
    box = Mesh()
    rng = np.random.default_rng(5)
    for k in range(24):
        d = k * 15 + 4
        w, hh, dd = rng.uniform(18, 27), rng.uniform(16, 27), rng.uniform(7, 14)
        ax = [polar(d + 90, 1), polar(d, 1), (0, 0, 1)]
        box.box(polar(d, R3 - 3.4, 3240), (30, 1.6, 31), "Structure", ax)
        if k in (5, 9):
            box.ball(polar(d, R3 - 16, 3240), 10.5, "Foil_Gold" if k == 5 else "Helium", 20)
            continue
        box.box(polar(d, R3 - 4 - dd / 2, 3240), (w, dd, hh), ["Instrument_White", "Instrument_Blue", "Steel"][k % 3], ax)
        for e in (-0.3, 0.3):
            box.lathe([(1.5, 0), (1.5, 2.6), (0.1, 2.6)], "Steel_Dark", 10, center=polar(d, R3 - 4 - dd, 3240 + e * hh) + polar(d + 90, w * 0.2), axis=polar(d, -1), closed=False)
    put(box, "IU_Instruments")

    # The adapter that holds Eagle: a fixed lower ring and four panels hinged on it
    r = lambda z: R3 + (RS - R3) * (z - 3258) / 336
    low = shell(R3, 3258, r(3340), 3340, "Skin_Third", "third", 2.4)
    put(low, "Adapter_Base")
    for k in range(4):
        d = 45 + 90 * k
        g = empty(f"Hinge_Adapter_{k + 1}", at(3340, d, r(3340)), root)
        p = shell(r(3340), 3340.4, r(3594), 3594, "Skin_Third", "third", 2.4, 26, d - 44.8, d + 44.8)
        put(p, f"Adapter_Panel_{k + 1}", g)


def spacecraft(mats, root, tower_root):
    """Columbia: the service module, and the command module under its cover."""
    put = helper(root, mats)
    fly = empty("Fly_Columbia", at(3700), root)
    service, crew = empty("Fly_Service", at(3700), fly), empty("Fly_Cabin", at(3751), fly)    # they part before reentry
    m = Mesh()
    zs = [(RS, 3594.6), (RS, 3749.6)]
    m.rings(np.linspace(-180, 180, 96, endpoint=False), zs, "Skin_Third", vmap("third"), closed=False)
    m.rings(np.linspace(-180, 180, 96, endpoint=False), [(RS, 3749.6), (RS - 1.5, 3749.6), (RS - 1.5, 3594.6), (RS, 3594.6)], "Structure", closed=False)
    m.lathe([(30, 3594), (RS - 1, 3594), (RS - 1, 3597), (30, 3597)], "Foil_Silver", 64)
    m.lathe([(RS - 1.5, 3749.4), (RS, 3749.4), (RS, 3762.5), (RS - 0.8, 3763), (RS - 1.5, 3762.5)], "White", 96)       # the rim that hides the heat shield
    m.lathe([(8, 3745), (RS - 2, 3745), (RS - 2, 3748), (8, 3748)], "Structure", 64)
    # Thruster groups: four nozzles each on a panel high on the side
    for d in (52, 142, 232, 322):
        x, y, z = polar(d, 1), polar(d + 90, 1), np.array([0, 0, 1.0])
        c = polar(d, RS, 3700)
        m.box(c + x * 0.6, (30, 1.2, 50), "SM_Panel", [y, x, z])
        m.box(c + x * 3.4, (9, 6.5, 13), "SM_Panel", [y, x, z], 0.85)
        for a in (y, -y, z, -z):
            m.lathe([(0.9, 0), (1.8, 3), (3.2, 8), (3.6, 11.5), (3.2, 11.5), (2.7, 8), (0.6, 1)], "RCS_Nozzle", 18, center=c + x * 4.4 + a * 5 + (x * 0.6), axis=a + x * 0.12)
    # Umbilical housing and folded dish antenna
    m.box(polar(-126, RS + 1.5, 3737), (22, 7, 22), "White", [polar(-36, 1), polar(-126, 1), (0, 0, 1)], 0.8)
    for z in (3612, 3634):
        m.ball(polar(100, RS + 0.5, z), 2.6, "White", 12)
    put(m, "SM_Skin", service)
    g = empty("Hinge_Dish", at(3598, 128, 58), service)
    a = Mesh()
    p0 = polar(128, 58, 3598)
    out = polar(128, 1)
    side = polar(38, 1)
    a.rod(p0, p0 + [0, 0, -34], 1.5, "White", 10)
    for ox, oy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        c = p0 + side * ox * 15 + out * oy * 6 + [0, 0, -44 - (0 if oy > 0 else 0)]
        prof = [(0.4, 0), (6, 0.9), (11, 3), (15, 6)]
        a.lathe([(r * 0.8, z) for r, z in prof], "White", 28, center=p0 + side * ox * 13 + np.array([0, 0, -36 - (oy + 1) * 13]), axis=out, closed=False)
        a.lathe([(r * 0.8, z - 0.4) for r, z in prof][::-1], "White", 28, center=p0 + side * ox * 13 + np.array([0, 0, -36 - (oy + 1) * 13]), axis=out, closed=False)
    a.box(p0 + [0, 0, -49], (30, 2.4, 30), "White", [side, out, (0, 0, 1)])
    put(a, "SM_Dish", g)
    sps = sps_engine()
    o = make(sps, "SM_Engine", mats, empty("Gimbal_SPS", at(3602), service), IN)
    ins = Mesh()
    for d, r, z0, z1 in ((60, 25.5, 3606, 3740), (240, 25.5, 3606, 3740), (120, 22.5, 3606, 3740), (300, 22.5, 3606, 3740)):
        c = polar(d, 45)
        h = r * 0.8
        ins.lathe([(0.1, z0), *[(p, q) for p, q in dome(r, h, z0 + h, 7, up=False)[::-1]], *dome(r, h, z1 - h, 7)], "Tank_Fuel" if r < 25 else "Tank_Oxygen", 32, center=c, closed=False)
    for z in (3640, 3704):
        ins.ball((0, 0, z), 19, "Helium", 26)
    for i, (d, z) in enumerate(((0, 3625), (0, 3664), (0, 3704), (180, 3625), (180, 3664))):
        ins.ball(polar(d, 52, z), 14 if d == 0 else 13, "Foil_Silver", 24)
    for k in range(3):
        ins.lathe([(0.1, -20), (9, -20), (11, -16), (11, 12), (8, 18), (0.1, 20)], "Foil_Gold", 24, center=polar(180 + (k - 1) * 22, 56, 3712), closed=False)
    for d in range(0, 360, 60):
        a0 = polar(d + 30, 22)
        ins.box((polar(d + 30, 48, 3671)), (52, 1.2, 146), "Structure", [polar(d + 30, 1), polar(d + 120, 1), (0, 0, 1)])
    put(ins, "SM_Tanks", service)

    # Command module: silver foil over the heat shield. Widths follow the Smithsonian's scan of Columbia.
    cm = Mesh()
    prof = [(0.2, 3751), (30, 3752.6), (55, 3756.5), (71, 3761.5), (75.8, 3765), (77, 3769), (76.2, 3772.4), (20.5, 3858), (17, 3861), (16, 3864)]
    cm.lathe(prof[1:], "CM_Foil", 96, closed=False)
    cm.lathe(prof[:4], "Heat_Shield", 96, closed=False)
    cm.lathe([(max(r - 2.5, 0.1), z + (2 if z < 3765 else 0)) for r, z in prof][::-1], "Structure", 96, closed=False)
    cone_r = lambda z: 76.2 + (20.5 - 76.2) * (z - 3772.4) / (3858 - 3772.4)
    nrm = lambda d: (polar(d, 0.838) + [0, 0, 0.545])
    def pane(d, z, w, h, mat, lift=0.5, trim=None, r=2.0):
        n = nrm(d)
        y = polar(d + 90, 1)
        up = np.cross(n, y)
        c = polar(d, cone_r(z), z) + n * lift
        a = np.linspace(0, 2 * math.pi, 28, endpoint=False)
        k = 4.0
        o = [c + y * w / 2 * np.sign(math.cos(t)) * abs(math.cos(t)) ** (2 / k) + up * (h / 2) * np.sign(math.sin(t)) * abs(math.sin(t)) ** (2 / k) for t in a]
        cm.plate(o, 0.8, mat)
    for d, z, w, h in ((0, 3806, 34, 29), (-30, 3812, 13, 13), (30, 3812, 13, 13), (-66, 3806, 12, 12), (66, 3806, 12, 12)):
        pane(d, z, w, h, "CM_Trim", 0.3)
        if w < 20:
            pane(d, z, w - 3, h - 3, "Glass_Dark", 0.6)
    pane(0, 3808, 9, 9, "Glass_Dark", 0.7)
    for d in (90, 180, 270):                                  # steering thrusters
        for e in (-4, 4):
            q = polar(d + e, cone_r(3778), 3778)
            cm.lathe([(2.6, -0.6), (3.4, 0.5), (2.6, 0.5)], "RCS_Nozzle", 14, center=q, axis=nrm(d), closed=False)
            cm.disc(2.6, "Black", 0.1, 14, center=q, axis=nrm(d))
    # Docking tunnel and probe
    cm.lathe([(16, 3862), (16.6, 3866), (16.6, 3872), (14.6, 3872), (14.6, 3860)], "Steel", 48, closed=False)
    for k in range(3):
        cm.rod(polar(k * 120, 14, 3866), polar(k * 120, 3, 3880), 1.0, "Steel", 8)
    cm.lathe([(2.6, 3862), (2.6, 3884), (1.4, 3886), (1.6, 3890), (0.1, 3892)], "Steel", 16, closed=False)
    put(cm, "CM_Shell", crew)

    # Escape tower with the cover that shielded Columbia on the way up
    tput = helper(tower_root, mats)
    c = Mesh()
    cover = [(78.6, 3757), (78.6, 3770), (77.6, 3774.5), (23.5, 3860), (20.5, 3864)]
    c.lathe(cover, "White", 96, closed=False)
    c.lathe([(r - 1.2, z) for r, z in cover][::-1], "Cork", 96, closed=False)
    c.lathe([(77.4, 3757), (79.4, 3757), (79.4, 3759.5), (77.4, 3759.5)], "White", 96)
    cr = lambda z: 77.6 + (23.5 - 77.6) * (z - 3774.5) / (3860 - 3774.5)
    for d in range(0, 360, 45):
        c.rod(polar(d + 22, cr(3776) + 0.2, 3776), polar(d + 22, cr(3858) + 0.2, 3858), 0.5, "White", 6)
    for d, z, w, h, l in ((0, 3806, 38, 33, 1.4), (90, 3782, 26, 14, 2.6), (180, 3782, 26, 14, 2.6), (270, 3782, 26, 14, 2.6), (-42, 3806, 15, 15, 1.2), (42, 3806, 15, 15, 1.2)):
        n = nrm(d)
        y = polar(d + 90, 1)
        up = np.cross(n, y)
        c.box(polar(d, cr(z), z), (w, h, l * 2), "White", [y, up, n], 0.93)
    c.box(polar(0, cr(3810), 3810) + nrm(0) * 1.6, (8, 8, 1), "Glass_Dark", [polar(90, 1), np.cross(nrm(0), polar(90, 1)), nrm(0)])
    tput(c, "Tower_Cover")
    t = Mesh()
    z0, z1, w0, w1 = 3860, 3988, 25, 17
    leg = lambda i, z: polar(45 + 90 * i, (w0 + (w1 - w0) * (z - z0) / (z1 - z0)), z)
    bays = [3864, 3894, 3924, 3956, 3986]
    for i in range(4):
        t.rod(leg(i, z0), leg(i, z1), 1.75, "White", 12)
        t.lathe([(3.4, 0), (3.4, 5), (2, 8), (0.1, 8)], "White", 12, center=leg(i, z0 - 3), closed=False)
        for k, z in enumerate(bays):
            t.rod(leg(i, z), leg((i + 1) % 4, z), 1.25, "White", 10)
            if k < len(bays) - 1:
                a, b = (i, (i + 1) % 4) if k % 2 else ((i + 1) % 4, i)
                t.rod(leg(a, z), leg(b, bays[k + 1]), 1.25, "White", 10)
    t.lathe([(0.2, 3988), (17, 3988), (19.5, 3990), (19.5, 3993), (13.4, 4014), (13, 4018), (13, 4030), (13.5, 4030), (13.5, 4032), (13, 4032), (13, 4146), (13.6, 4146), (13.6, 4149), (13, 4149), (13, 4186), (12.2, 4192), (8.6, 4206), (6.6, 4222), (4.6, 4228), (4.4, 4233), (2.6, 4238.6), (0.1, 4240.6)], "White", 48, closed=False)
    t.lathe([(4.9, 4226), (5.2, 4227), (4.9, 4229), (4.6, 4229)], "Yellow", 32)
    for i in range(4):                                        # escape motor nozzles, canted outward
        a = polar(90 * i, 0.55, -1)
        t.lathe([(3.2, 0), (4.8, 9), (6.4, 21), (5.9, 21), (4.2, 9), (2.6, 0)], "Steel_Dark", 24, center=polar(90 * i, 12.5, 3999), axis=a)
    t.box((0, 0, 4170), (7, 28.5, 3), "White")
    tput(t, "Tower_Escape")


def platform(mats):
    """The mobile launcher's deck: hold-down arms, tail service masts and flame opening, without its red tower."""
    m = Mesh()
    F = 12.0
    top, bot = DECK_STATION, DECK_STATION - 25 * F
    x0, x1, y0, y1, h = -100 * F, 60 * F, -67.5 * F, 67.5 * F, 22.5 * F
    for a, b, c, d in ((x0, -h, y0, y1), (h, x1, y0, y1), (-h, h, y0, -h), (-h, h, h, y1)):
        m.box(((a + b) / 2, (c + d) / 2, (top + bot) / 2), (b - a, d - c, top - bot), "Launcher_Gray")
    for s in (-1, 1):                                         # plate seams and stiffeners along the sides
        for x in np.arange(x0 + 48, x1, 96):
            m.box((x, y0 if s < 0 else y1, (top + bot) / 2), (7, 7, top - bot - 8), "Launcher_Dark")
        for y in np.arange(y0 + 45, y1, 90):
            m.box((x0 if s < 0 else x1, y, (top + bot) / 2), (7, 7, top - bot - 8), "Launcher_Dark")
    for z in (top - 5, bot + 7, (top + bot) / 2):
        for y in (y0, y1):
            m.box(((x0 + x1) / 2, y, z), (x1 - x0 + 6, 9, 8), "Launcher_Dark")
        for x in (x0, x1):
            m.box((x, 0, z), (9, y1 - y0 + 6, 8), "Launcher_Dark")
    rail = Mesh()
    for z in (22, 42):
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            rail.rod((*a, top + z), (*b, top + z), 1.1, "Launcher_Dark", 5)
    for x in np.arange(x0, x1 + 1, 96):
        for y in (y0, y1):
            rail.rod((x, y, top), (x, y, top + 42), 1.1, "Launcher_Dark", 5)
    for y in np.arange(y0, y1 + 1, 90):
        for x in (x0, x1):
            rail.rod((x, y, top), (x, y, top + 42), 1.1, "Launcher_Dark", 5)
    m.join(rail)
    for x in np.arange(x0 + 90, -h - 60, 150):                # deck plates and hatches
        for y in np.arange(y0 + 100, y1, 200):
            m.box((x, y, top + 0.6), (110, 70, 1.4), "Launcher_Dark")
    legs = Mesh()
    for x in (x0 + 100, (x0 + x1) / 2, x1 - 100):
        for y in (y0 + 80, y1 - 80):
            g = DECK_STATION - DECK / IN
            legs.lathe([(34, g), (34, g + 10), (22, g + 18), (22, bot - 14), (34, bot - 6), (34, bot)], "Launcher_Dark", 24, center=(x, y, 0), closed=False)
    m.join(legs)
    arms = Mesh()
    for k in range(4):                                        # four arms held the rocket until full thrust
        d = 22.5 + 90 * k
        x, y, z = polar(d, 1), polar(d + 90, 1), np.array([0, 0, 1.0])
        ax = [y, x, z]
        c = polar(d, 262, 0)
        arms.box(c + z * (top + 26), (74, 96, 52), "Launcher_Gray", ax, 0.8)
        arms.box(c + z * (top + 72) - x * 6, (46, 64, 44), "Launcher_Gray", ax, 0.72)
        arms.box(polar(d, 218, 111), (40, 44, 12), "Launcher_Dark", ax)
        arms.box(polar(d, 236, 100), (26, 26, 24), "Launcher_Gray", ax)
        for e in (-1, 1):
            arms.box(c + z * (top + 50) + y * e * 28, (5, 84, 84), "Launcher_Dark", ax, 0.6)
    masts = Mesh()
    for d in (12, 49, 109):                                   # tail service masts, hooded in white
        x, y, z = polar(d, 1), polar(d + 90, 1), np.array([0, 0, 1.0])
        ax = [y, x, z]
        c = polar(d, 318, 0)
        masts.box(c + z * (top + 14), (72, 96, 28), "Launcher_Gray", ax)
        a, b = c + x * 20 + z * (top + 28), c - x * 16 + z * 236
        for e in (-1, 1):
            for g in (-1, 1):
                masts.rod(a + y * e * 19 + x * g * 13, b + y * e * 15 + x * g * 11, 2.4, "White", 8)
        n = 5
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            for e in (-1, 1):
                s = 1 if i % 2 else -1
                masts.rod(p + y * e * 18 + x * s * 12, q + y * e * 17 - x * s * 12, 1.5, "White", 6)
        for i in (-9, 0, 9):
            masts.tube([a + y * i, b + y * i * 0.8], 3.2, "Pipe_Hose", 10)
        masts.box(c - x * 24 + z * 262, (50, 58, 56), "White", ax, 0.86)
        masts.lathe([(0.1, -25), (24, -25), (24, 25), (0.1, 25)], "White", 24, center=c - x * 24 + z * 288, axis=y, closed=False)
        masts.box(c - x * 62 + z * 246, (26, 34, 20), "Steel_Dark", ax)
        masts.tube(spline([c - x * 40 + z * 244, c - x * 78 + z * 240, c - x * 104 + z * 226], 12), 3.4, "Pipe_Hose", 10)
    c, s = math.cos(math.radians(22.5)), math.sin(math.radians(22.5))
    m.v = [v @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) for v in m.v]    # its sides face the hold-down arms
    org = np.array([0, 0, DECK - DECK_STATION * IN])
    return [make(q, n, mats, None, IN, -org) for q, n in ((m, "Env_Launcher"), (arms, "Env_Launcher_Hold_Down_Arms"), (masts, "Env_Launcher_Masts"))]
