"""Builds the lunar module Eagle (LM-5) and Tranquility Base. Used by build_model.py.

Lengths are inches from NASA's dimensioned drawing (LROC157), checked against a photo scan of the
Smithsonian's lunar module LM-2 by tushevs (Sketchfab, CC BY 4.0). Zero is the bottom of the footpads on
the center line. Eagle faces -Y: its ladder is at angle 0, its left (port) side is +X at 90 degrees.
"""

import math

import bpy
import numpy as np
from scipy.spatial import ConvexHull

from shapes import Mesh, dome, empty, make, polar, spline, world

IN = 0.0254
FLOOR, DECK_TOP, TOP = 58.3, 127.2, 238.7   # descent stage bottom and top, ascent stage top
FLAT, HALF = 83.0, 29.0                     # descent stage: distance to a leg face, half its width
APEX = np.array([113.0, 0.0, 115.0])        # where a leg hangs from its outrigger (out, across, up)
FOOT = np.array([165.0, 0.0, 9.0])
KNEE = APEX + (FOOT - APEX) * 0.66          # where the side braces grip the leg
FOLD = math.radians(45)                     # how far the legs folded in for launch
UP = np.array([0, 0, 1.0])
rng = np.random.default_rng(69)

COLORS = {
    "Foil_Amber": ((166, 96, 50), 1, 0.34, 0.25, 30),
    "Foil_Red": ((158, 70, 48), 1, 0.36, 0.3, 26),
    "Foil_Leg_Silver": ((204, 202, 200), 1, 0.3, 0.7, 24),
    "Panel_Tan": ((178, 170, 150), 0.25, 0.5, 0.10, 60),
    "Panel_Black": ((40, 41, 47), 0.1, 0.52, 0.12, 50),
    "Panel_Violet": ((74, 72, 84), 0.2, 0.48, 0.10, 60),
    "Panel_Silver": ((206, 208, 210), 0.9, 0.36, 0.06, 80),
    "Blanket_Black": ((38, 39, 45), 0.0, 0.72, 0.3, 30),
    "Seam": ((188, 186, 178), 0.2, 0.5, 0, 1),
    "Strut": ((196, 194, 188), 0.4, 0.42, 0, 1),
    "Glass_Window": ((44, 52, 70), 0.2, 0.06, 0, 1),
    "Cabin_Gray": ((142, 146, 146), 0.05, 0.6, 0, 1),
    "Cabin_Panel": ((92, 98, 102), 0.05, 0.6, 0, 1),
    "Cabin_Light": ((186, 184, 172), 0.05, 0.6, 0, 1),
    "Dial": ((18, 19, 21), 0.05, 0.35, 0, 1),
    "Dial_White": ((228, 226, 214), 0, 0.5, 0, 1),
    "DPS_Bell": ((98, 98, 102), 0.6, 0.5, 0, 1),
    "Flag_Red": ((178, 34, 40), 0, 0.8, 0, 1),
    "Flag_White": ((236, 234, 228), 0, 0.8, 0, 1),
    "Flag_Blue": ((36, 44, 96), 0, 0.8, 0, 1),
}


# ---------------------------------------------------------------- panels

def facets(mesh, points, color, wall=1.4, seams=0.42, rivets=0):
    """The convex shell around some points: flat panels colored by color(normal, center), with a seam strip
    on every edge and an inner wall so that a cut shows a thin edge."""
    p = np.asarray(points, float)
    h = ConvexHull(p)
    mid = p[h.vertices].mean(0)
    groups = []
    for s, eq in zip(h.simplices, h.equations):
        for g in groups:
            if np.dot(g[0], eq[:3]) > 0.9995 and abs(g[1] - eq[3]) < 0.3:
                g[2].update(s.tolist())
                break
        else:
            groups.append((eq[:3], eq[3], set(s.tolist())))
    edges = {}
    for n, _, idx in groups:
        idx = list(idx)
        c = p[idx].mean(0)
        x = p[idx[0]] - c
        x /= np.linalg.norm(x)
        y = np.cross(n, x)
        idx.sort(key=lambda i: math.atan2((p[i] - c) @ y, (p[i] - c) @ x))
        mat = color(n, c)
        mesh.add(p[idx], [list(range(len(idx)))], mat)
        mesh.add(mid + (p[idx] - mid) * (1 - wall / 45), [list(range(len(idx)))[::-1]], "Structure")
        for i in range(len(idx)):
            a, b = idx[i], idx[(i + 1) % len(idx)]
            edges.setdefault((min(a, b), max(a, b)), []).append(n)
    if seams:
        for (a, b), ns in edges.items():
            if len(ns) == 2 and ns[0] @ ns[1] > 0.985:
                continue
            if np.linalg.norm(p[a] - p[b]) > 2:
                mesh.rod(p[a], p[b], seams, "Seam", 5)
    return mesh


def foil(mesh, corners, mat, amp=1.5, step=5.0, seed=None, lift=0.0):
    """A crinkled foil sheet between four corners (counter-clockwise from outside), pinned at its edges."""
    a, b, c, d = (np.asarray(q, float) for q in corners)
    nu = max(3, int(np.linalg.norm(b - a) / step))
    nv = max(3, int(np.linalg.norm(d - a) / step))
    n = np.cross(b - a, d - a)
    n /= np.linalg.norm(n)
    r = np.random.default_rng(seed if seed is not None else int(abs(a.sum() * 7 + b.sum() * 13)) + 1)
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
    ju, jv = r.uniform(-0.36, 0.36, u.shape) / nu, r.uniform(-0.36, 0.36, v.shape) / nv
    edge = (u > 0) & (u < 1) & (v > 0) & (v < 1)
    uu, vv = u + ju * edge, v + jv * edge
    lu, lv = np.linalg.norm(b - a), np.linalg.norm(d - a)     # folds hang mostly along the long side
    k = r.normal(0, 0.16, u.shape)
    for q in range(9):
        t = r.normal(0, 0.5) if q < 6 else r.uniform(0, math.pi)
        s = (np.cos(t) * u * lu + np.sin(t) * v * lv) / r.uniform(9, 24) + r.uniform(0, 1)
        s = s + 0.25 * np.sin(v * r.uniform(3, 9) + r.uniform(0, 6)) + 0.2 * np.sin(u * r.uniform(3, 9))
        k += (np.abs(s % 1 - 0.5) * 2) ** 1.5 * 0.55 * np.clip(np.sin(u * r.uniform(2, 7) + v * r.uniform(2, 7) + r.uniform(0, 6)) + 0.4, 0, 1)
    k -= k.mean()
    p = ((1 - uu) * (1 - vv))[..., None] * a + (uu * (1 - vv))[..., None] * b + (uu * vv)[..., None] * c + ((1 - uu) * vv)[..., None] * d
    p = p + n * ((k * amp * edge)[..., None] + lift)
    f = []
    w = nu + 1
    for j in range(nv):
        for i in range(nu):
            q = [j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i]
            f += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]] if r.random() < 0.5 else [[q[0], q[1], q[3]], [q[1], q[2], q[3]]]
    return mesh.add(p.reshape(-1, 3), f, mat)


def face(d, x0, x1, z0, z1, r, half=None):
    """Four corners of a panel on the body: at angle d and distance r, from x0 to x1 across."""
    o, t = polar(d, 1), polar(d + 90, 1)
    return [o * r + t * x + UP * z for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]


def sheet(mesh, corners, mat, thick=0.5):
    return mesh.plate(corners, thick, mat)


def wrapped(mesh, a, b, r0, r1, mat, rings=9, amp=0.5, n=12):
    """A strut wrapped in foil: a tube with a crumpled surface."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    m = max(3, int(np.linalg.norm(b - a) / 5))
    t = Mesh().tube(np.linspace(a, b, m), np.linspace(r0, r1, m), mat, n)
    v = np.concatenate(t.v)
    ax = (b - a) / np.linalg.norm(b - a)
    rad = v - a - ((v - a) @ ax)[:, None] * ax
    k = np.random.default_rng(int(abs(a.sum()) * 3) + 2).normal(0, amp, len(v))
    t.v = [v + rad / np.maximum(np.linalg.norm(rad, axis=1), 1e-6)[:, None] * k[:, None]]
    return mesh.join(t)


def lettering(mesh, text, corner, right, up, height, mat, out):
    """Small block letters built from a 3 by 5 grid."""
    G = {"U": "101101101101111", "N": "111101101101101", "I": "010010010010010", "T": "111010010010010", "E": "111100110100111",
         "D": "110101101101110", "S": "111100111001111", "A": "111101111101101"}
    s = height / 5
    x = 0
    for ch in text:
        if ch in G:
            for i, b in enumerate(G[ch]):
                if b == "1":
                    q = np.asarray(corner) + right * (x + (i % 3 + 0.5) * s) + up * ((4 - i // 3 + 0.5) * s)
                    mesh.box(q + out * 0.15, (s * 1.02, s * 1.02, 0.3), mat, [right, up, out])
        x += 4 * s
    return mesh


def flag(mesh, corner, right, up, out, w, h):
    for i in range(13):
        mesh.box(corner + right * w / 2 + up * h * (i + 0.5) / 13, (w, h / 13, 0.3), "Flag_Red" if i % 2 == 0 else "Flag_White", [right, up, out])
    mesh.box(corner + right * w * 0.2 + up * h * 10 / 13, (w * 0.4, h * 7 / 13 * 0.99 - 0.02, 0.5), "Flag_Blue", [right, up, out])
    for r in range(9):
        for c in range(6 if r % 2 == 0 else 5):
            q = corner + right * w * 0.4 * (2 * c + 1 + r % 2) / 12 + up * h * (6 / 13 + 7 / 13 * (r + 1) / 10) + out * 0.3
            mesh.box(q, (w * 0.012, w * 0.012, 0.1), "Flag_White", [right, up, out])


# ---------------------------------------------------------------- lower stage

def lower_body():
    m = Mesh()
    H, F = HALF, FLAT
    z0, z1 = FLOOR, DECK_TOP
    # Leg faces: gold and amber foil; diagonal faces: panels, each quarter its own way
    for d in (0, 90, 180, 270):
        foil(m, face(d, -H, H, z0, z1, F), "Foil_Amber", 3.4, 5.2, seed=d + 3)
        for x in (-H, H):
            m.tube([face(d, x, x, z0, z1, F)[0], face(d, x, x, z0, z1, F)[3]], 0.8, "Foil_Gold", 6)
    W = math.hypot(F - H, F - H) / 2                          # half-width of a diagonal face
    R = (F + H) / math.sqrt(2)
    # Front left (45): black panels with the UNITED STATES plate
    sheet(m, face(45, -W, W, z0, z1, R), "Panel_Black")
    for x in (-W / 3, W / 3):
        m.rod(*(face(45, x, x, z0, z1, R + 0.2)[i] for i in (0, 3)), 0.3, "Panel_Violet", 4)
    for z in (80, 104):
        m.rod(*face(45, -W, W, z, z, R + 0.2)[:2], 0.3, "Panel_Violet", 4)
    o, t = polar(45, 1), polar(135, 1)
    foil(m, face(45, -W, -W + 13, z0, 96, R + 0.6), "Foil_Red", 1.4, 2.6)
    q = face(45, -W + 15, -W + 41, 63, 77, R + 0.7)
    sheet(m, q, "White", 0.6)
    o, t = polar(45, 1), polar(135, 1)
    lettering(m, "UNITED", q[0] + UP * 7.6 + t * 1.6, t, UP, 4.8, "Black", o)
    lettering(m, "STATES", q[0] + UP * 1.6 + t * 1.6, t, UP, 4.8, "Black", o)
    # Rear left (135): the equipment bay that Aldrin unloaded, with its doors gone
    R2 = R - 0.2
    sheet(m, face(135, -W, W, 104, z1, R2), "Panel_Black")
    foil(m, face(135, -W, -W + 20, 88, 106, R2 + 0.4), "Foil_Gold", 0.9, 4)
    sheet(m, face(135, -W + 20, W - 6, 88, 108, R2 + 3.5), "Blanket_Black", 3.5)
    for x0, x1 in ((-W, -W + 3), (W - 3, W)):
        foil(m, face(135, x0, x1, z0, 89, R2 + 0.6), "Foil_Gold", 0.5, 3)
    bay = [polar(135, R - 26) + polar(225, 1) * x + UP * z for x, z in ((-W + 3, 62), (W - 3, 62), (W - 3, 88), (-W + 3, 88))]
    sheet(m, bay, "Cabin_Light", 0.6)
    o, t = polar(135, 1), polar(225, 1)
    for z in (61, 74.5, 88):
        m.box(o * (R - 13) + UP * z, (W * 2 - 4, 26, 0.9), "Instrument_White", [t, o, UP])
    for x in np.linspace(-W + 3, W - 3, 4):
        m.box(o * (R - 13) + t * x + UP * 75, (0.9, 26, 27), "Instrument_White", [t, o, UP])
    for i in range(9):
        x, z = -W + 12 + (i % 3) * 25 + rng.uniform(-3, 3), 68 + (i // 3) * 7
        m.box(o * (R - 14) + t * x + UP * z, (rng.uniform(6, 13), rng.uniform(6, 12), rng.uniform(3, 6)), ["Steel", "White", "Steel_Dark"][i % 3], [t, o, UP])
    for x in np.linspace(-W + 8, W - 8, 7):
        m.rod(o * (R - 3) + t * x + UP * 62, o * (R - 3) + t * (x + 6) + UP * 87, 0.5, "White", 6)
    # Rear right (225): black blankets
    sheet(m, face(225, -W, W, z0, z1, R), "Blanket_Black")
    for z in (76, 104):
        m.rod(*face(225, -W, W, z, z, R + 0.3)[:2], 0.35, "Panel_Violet", 4)
    # Front right (315): foil with the flag; the equipment tray is a separate part that folds down
    foil(m, face(315, -W, W, z0, z1, R - 9), "Foil_Amber", 1.0, 6)
    sheet(m, face(315, -W, W, 106, z1, R), "Panel_Black")
    foil(m, face(315, -W, -W + 17, z0, 107, R), "Foil_Amber", 1.4, 4)
    foil(m, face(315, W - 17, W, z0, 107, R), "Foil_Amber", 1.4, 4)
    # The flag is on the foil beside the right-hand leg
    c = face(315, -W, -W, 82, 82, R + 2.2)[0] + polar(45, 1) * 0
    flag(m, face(315, -W + 1, -W + 1, 80, 80, R + 2.4)[0], polar(45, 1), UP, polar(315, 1), 19, 11)
    # Deck, underside and skirt
    ring = [q for d in (0, 90, 180, 270) for q in (polar(d, F) - polar(d + 90, H), polar(d, F) + polar(d + 90, H))]
    top = [q + UP * z1 for q in ring]
    m.add(top, [list(range(8))], "Blanket_Black")
    for i in range(8):                                        # soft black edge around the deck
        wrapped(m, top[i], top[(i + 1) % 8], 2.0, 2.0, "Blanket_Black", amp=0.5, n=8)
    low = [q + UP * z0 for q in ring]
    inner = [np.array([q[0] * 0.68, q[1] * 0.68, z0 - 12.5]) for q in ring]
    for i in range(8):
        j = (i + 1) % 8
        foil(m, [low[j], low[i], inner[i], inner[j]], "Foil_Red", 1.2, 6)
    r = np.linalg.norm(inner[0][:2])
    a = np.degrees(np.arctan2([q[0] for q in inner], [-q[1] for q in inner]))
    n = len(inner)
    hole = [polar(x, 36, z0 - 12.5) for x in a]
    m.add(inner + hole, [[(i + 1) % n, i, n + i, n + (i + 1) % n] for i in range(n)], "Foil_Silver")
    m.lathe([(30, z0 - 12), (37, z0 - 12.5), (37, z0 - 8), (31, z0 + 6), (30, z0 + 6)], "Black", 48, closed=False)
    # Landing radar behind the engine on the left
    c = polar(150, 47, z0 - 19)
    m.box(c, (22, 24, 7), "Foil_Silver", [polar(240, 1), polar(150, 0.95) + UP * 0.31, polar(150, -0.31) + UP * 0.95])
    m.box(c + UP * 7, (8, 8, 12), "Steel_Dark")
    return m


def legs_fixed(m):
    """The outriggers that hold the legs: foil-wrapped tubes from the body to each apex."""
    for d in (0, 90, 180, 270):
        o, t = polar(d, 1), polar(d + 90, 1)
        p = lambda q: o * q[0] + t * q[1] + UP * q[2]
        a = p(APEX)
        for s in (-1, 1):
            wrapped(m, p((FLAT - 2, s * (HALF - 2), DECK_TOP - 5)), a + UP * 1.5, 5.6, 3.6, "Blanket_Black", amp=0.9)
            wrapped(m, p((FLAT - 1, s * (HALF - 2), FLOOR + 5)), a - UP * 1, 3.4, 2.4, "Foil_Red", amp=0.35)
        m.ball(a, 3.6, "Foil_Gold", 12)
    return m


def engine_down():
    m = Mesh()
    prof = [(9, 62), (6, 55), (9, 49), (14.5, 41), (20.5, 32), (25.5, 24), (29, 16.5)]
    m.lathe(prof[::-1], "DPS_Bell", 56, closed=False)
    m.lathe([(r - 0.7, z) for r, z in prof], "Nozzle_Inside", 56, closed=False)
    m.lathe([(28.6, 16.2), (29.6, 16.2), (29.6, 17.4), (28.5, 17.4)], "Steel", 56)
    m.lathe([(9, 62), (11, 64), (11, 78), (8, 84), (0.1, 84)], "Steel", 32, closed=False)
    m.torus((0, 0, 86), 14, 1.6, "Steel_Dark", 32, 8)
    for s in (-1, 1):
        m.rod((s * 11, 0, 74), (s * 24, 0, 92), 1.6, "Steel_Dark", 8)
    return m


def tanks_down():
    m = Mesh()
    for d in (0, 90, 180, 270):
        c = polar(d, 54)
        r, z0, z1 = 25, 64, 122
        m.lathe([(0.1, z0)] + dome(r, 22, z0 + 22, 9, up=False)[::-1] + dome(r, 22, z1 - 22, 9), "Tank_Fuel" if d in (0, 180) else "Tank_Oxygen", 40, center=c, closed=False)
    m.ball(polar(225, 60, 84), 12, "Helium", 24)
    m.ball(polar(315, 62, 116), 8, "Helium", 18)
    for i in range(4):
        m.box(polar(45, 62, 0) + polar(135, 1) * (i - 1.5) * 15 + UP * 82, (10, 24, 14), "Instrument_Blue" if i % 2 else "Steel", [polar(135, 1), polar(45, 1), UP])
    return m


def frame():
    """The crossed beams that hold the tanks and carry the legs."""
    m = Mesh()
    for d in (0, 90, 180, 270):
        o, t = polar(d, 1), polar(d + 90, 1)
        for s in (-1, 1):
            m.box(o * 56 + t * s * 27.5 + UP * 93, (54, 0.9, 66), "Structure", [o, t, UP])
        m.box(o * 28.5 + UP * 93, (0.9, 55, 66), "Structure", [o, t, UP])
    return m


def leg(k):
    """One leg in its own frame at the apex: (out, across, up). Leg 0 carries the ladder."""
    m = Mesh()
    a, f = np.zeros(3), FOOT - APEX
    u = f / np.linalg.norm(f)
    j = KNEE - APEX
    L = np.linalg.norm(f)
    at = lambda s: u * L * s
    m.lathe([(0.8, 0), (3, 5), (4.2, 11)], "Strut", 14, center=at(0.0), axis=u, closed=False)
    # Upper cylinder: silver foil taped with gold bands, a red strip on the shaded inner side
    wrapped(m, at(0.09), at(0.70), 4.4, 4.4, "Foil_Leg_Silver", amp=0.22, n=14)
    for s in np.linspace(0.12, 0.68, 11):
        m.lathe([(4.5, -0.7), (4.9, -0.7), (4.9, 0.7), (4.5, 0.7)], "Foil_Amber", 14, center=at(s), axis=u)
    side = np.cross(u, [0, 1.0, 0])
    side *= -1 if side[0] > 0 else 1                          # toward the body
    for s0 in np.linspace(0.09, 0.62, 6):
        p, q = at(s0), at(s0 + 0.105)
        w = np.array([0, 4.0, 0])
        foil(m, [p + w + side * 3.4, p - w + side * 3.4, q - w + side * 3.4, q + w + side * 3.4], "Foil_Red", 0.4, 2.6, seed=int(s0 * 100) + k)
    wrapped(m, at(0.70), at(0.965), 4.7, 4.1, "Foil_Gold", amp=0.45, n=14)
    m.ball(j, 5.4, "Foil_Gold", 12)
    # Footpad: a dish 37 in across, wrapped in gold foil
    c = f + np.array([0, 0, -9.0])
    prof = [(0.3, 0), (7, 0.25), (12.5, 1.9), (16.4, 4.8), (18.5, 8.2)]
    n = 36
    t = Mesh().lathe(prof, "Foil_Gold", n, closed=False)
    t.lathe([(18.5, 8.2), (17.7, 8.4), (15.5, 5.6), (11.5, 3.2), (6, 2), (0.3, 1.8)], "Foil_Gold", n, closed=False)
    v = np.concatenate(t.v)
    r = np.random.default_rng(k + 20)
    v = v + r.normal(0, 0.28, v.shape) * (np.linalg.norm(v[:, :2], axis=1) > 5)[:, None]
    m.add(v + c, t.f, "Foil_Gold")
    wrapped(m, c + UP * 1.6, f + UP * 3, 6, 4.6, "Foil_Gold", amp=0.5)
    if k == 0:
        # Nine rungs between rails, standing off the leg's outer side, with the plaque between two of them
        out = -side
        for s in (-1, 1):
            m.rod(at(0.13) + out * 8.5 + [0, s * 9.6, 0], at(0.70) + out * 8.5 + [0, s * 9.6, 0], 0.72, "Strut", 8)
        rungs = np.linspace(0.145, 0.69, 9)
        for s in rungs:
            m.rod(at(s) + out * 8.5 - [0, 9.6, 0], at(s) + out * 8.5 + [0, 9.6, 0], 0.62, "Strut", 8)
            for e in (-1, 1):
                if s in rungs[::3]:
                    m.rod(at(s) + out * 8.5 + [0, e * 9.6, 0], at(s) + out * 3 + [0, e * 3, 0], 0.5, "Strut", 6)
        q = at((rungs[3] + rungs[4]) / 2) + out * 6.4
        m.box(q, (9, 7.6, 0.4), "Steel", [np.array([0, 1.0, 0]), -u, out])
        for i in range(5):
            m.box(q + out * 0.25 + u * (-1.8 + i * 1.1), (6, 0.35, 0.12), "Steel_Dark", [np.array([0, 1.0, 0]), -u, out])
        for e in (-1, 1):
            m.lathe([(1.5, 0), (1.5, 0.15), (0.1, 0.15)], "Steel_Dark", 16, center=q + out * 0.2 - u * 2.2 + [0, e * 2.1, 0], axis=out, closed=False)
    return m


def braces(folded):
    """The side braces of one leg, in the frame of the leg's angle with the body's center as origin."""
    m = Mesh()
    knee = KNEE.copy()
    t = 0.0
    if folded:
        r = KNEE - APEX
        c, s = math.cos(FOLD), math.sin(FOLD)
        knee = APEX + np.array([r[0] * c + r[2] * s, 0, -r[0] * s + r[2] * c])
        t = math.radians(9)
    bend = lambda y: np.array([FLAT + 34 * math.cos(t), y, FLOOR + 1 + 34 * math.sin(t)])
    ks = [bend(-44), bend(44)]
    for s, k in zip((-1, 1), ks):
        root = np.array([FLAT, s * (HALF - 1), FLOOR + 3])
        far = np.array([FLAT, -s * (HALF - 1), FLOOR + 1])
        m.rod(root, k, 1.7, "Foil_Red", 10)
        m.rod(far, k, 1.2, "Foil_Leg_Silver", 8)
        m.rod(root + [0, 0, 16], k, 1.2, "Steel_Dark", 8)
        d = knee - k
        e0, e1, e2 = k, k + d * 0.62, knee
        m.rod(e0, e1, 3.0, "Blanket_Black", 12)
        m.rod(e1, e2, 1.9, "Foil_Leg_Silver", 12)
        m.ball(k, 3.0, "Foil_Gold", 10)
    m.rod(ks[0], ks[1], 1.3, "Foil_Leg_Silver", 8)
    return m


def probe(bent):
    """Contact probe under a footpad: 67 in long. After landing it lay bent beside the pad."""
    m = Mesh()
    f = FOOT - APEX - [0, 0, 9]
    if bent:
        p = spline([f + [-12, 6, 4], f + [-16, 12, 1.4], f + [-18, 30, 0.6], f + [-10, 66, 0.9]], 14)
    else:
        p = spline([f + [-12, 0, 4], f + [-13, 0, -6], f + [-7, 0, -13], f + [-7, 0, -67]], 14)
    m.tube(p, 0.62, "Foil_Amber", 8)
    m.ball(p[-1], 1.1, "Steel", 10)
    return m


def porch():
    m = Mesh()
    y0, y1 = -(FLAT + 1), -(FLAT + 33)
    for y in np.linspace(y0, y1, 11):
        m.tube([(-23.5, y, DECK_TOP + 2.2), (23.5, y, DECK_TOP + 2.2)], 0.9, "Panel_Silver", 8)
    for x in (-23.5, 0, 23.5):
        m.rod((x, y0, DECK_TOP + 1), (x, y1, DECK_TOP + 1), 1.0, "Strut", 8)
    for s in (-1, 1):
        m.tube(spline([(s * 20, y0 + 2, DECK_TOP + 2), (s * 20, y0, DECK_TOP + 15), (s * 20, y0 - 6, DECK_TOP + 18), (s * 20, y1 + 4, DECK_TOP + 15), (s * 20, y1, DECK_TOP + 11), (s * 20, y1, DECK_TOP + 2)], 24), 0.8, "Strut", 8)
        m.rod((s * 20, y1, DECK_TOP + 1), (0, -APEX[0] + 6, APEX[2] + 3), 0.9, "Strut", 8)
    return m


def deflectors():
    """Black shields under the thrusters that kept their exhaust off the lower stage, and their struts."""
    m = Mesh()
    for d in (45, 135, 225, 315):
        o, t = polar(d, 1), polar(d + 90, 1)
        n = 9
        for a, b in ((0, 1),):
            rows = []
            for z, r, w in ((170, 92, 9), (150, 91, 13), (131, 94, 17), (126, 99, 18)):
                rows.append([o * (r + 3.5 * math.cos(q * math.pi / 2)) + t * q * w + UP * z for q in np.linspace(-1, 1, n)])
            v = np.array(rows[::-1]).reshape(-1, 3)
            f = [[j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i] for j in range(3) for i in range(n - 1)]
            m.add(v, f, "Blanket_Black")
            m.add(v - o * 0.5, [q[::-1] for q in f], "Foil_Silver")
        for s in (-1, 1):
            foot = o * (FLAT + HALF) / math.sqrt(2) + t * s * 34 + UP * (DECK_TOP + 0.5)
            m.rod(foot, o * 90 + UP * 168, 0.95, "Strut", 8)
            m.rod(foot, o * 93 + UP * 128, 0.95, "Strut", 8)
            m.rod(foot - UP * 14, o * 93 + UP * 128, 0.8, "Strut", 8)
    return m


def tray():
    """The equipment tray (MESA) folded shut against the front right quarter, in its hinge's frame."""
    m = Mesh()
    W = (FLAT - HALF) / math.sqrt(2)
    o, t = polar(315, 1), polar(45, 1)
    w = W - 17.5
    foil(m, [t * -w + UP * 1, t * w + UP * 1, t * w + UP * 46, t * -w + UP * 46], "Foil_Amber", 2.6, 5)
    m.box(-o * 5 + UP * 23, (w * 2 - 1, 8, 43), "Blanket_Black", [t, o, UP])
    for x in np.linspace(-w + 7, w - 7, 3):
        for z in (12, 33):
            m.box(-o * 10 + t * x + UP * z, (9, 5, 13), ["White", "Steel", "Foil_Silver"][int(x > 1) + int(z > 20)], [t, o, UP])
    c = -o * 13 + t * (-w + 8) + UP * 40                      # the television camera
    m.box(c, (6, 11, 3.6), "Steel", [t, o, UP])
    m.lathe([(1.4, 0), (1.4, 4), (0.1, 4)], "Black", 14, center=c - o * 5.5, axis=-o, closed=False)
    return m


# ---------------------------------------------------------------- upper stage

CABIN_Z, CABIN_R = 180.0, 49.5
NOSE, MID0, MID1, TAIL = -61.0, -32.0, 33.0, 72.0


def cabin_outline(front):
    """The cabin's cross-section: round below, with flat roof slopes above the windows."""
    pts = []
    for a in np.linspace(-228, 48, 40):
        x, z = CABIN_R * math.cos(math.radians(a)), CABIN_Z + CABIN_R * math.sin(math.radians(a))
        if front and z > 202:
            continue
        pts.append((x, z))
    pts += [(-30, 226), (30, 226)] if front else [(-38, 238), (38, 238)]
    return pts


def upper_shell():
    m = Mesh()
    pf, pr = cabin_outline(True), cabin_outline(False)

    def cabin(n, c):
        if n[1] < -0.9:
            return "Panel_Black"
        if n[2] > 0.25 and c[2] > 195:
            return "Panel_Tan"
        if c[2] < 160:
            return "Panel_Black"
        return "Panel_Black" if c[0] < 0 else "Panel_Violet"
    facets(m, [(x, NOSE, z) for x, z in pf] + [(x, MID0, z) for x, z in pr], cabin, seams=0)
    for ring, y in ((pf, NOSE),):
        q = sorted(ring, key=lambda e: math.atan2(e[1] - 190, e[0]))
        m.tube([(x, y, z) for x, z in q], 0.6, "Seam", 6, closed=True)
    for y in (-46,):
        a = np.linspace(-205, 25, 30)
        m.tube([(CABIN_R * 1.004 * math.cos(math.radians(k)), y, CABIN_Z + CABIN_R * 1.004 * math.sin(math.radians(k))) for k in a], 0.35, "Seam", 5)
    # Front face, set back beside the hatch: black on the left of the picture, violet over tan on the right
    def half(sign, lo, hi, mat):
        ring = sorted([(abs(x), z) for x, z in pf if x * sign >= 24 and lo <= z <= hi], key=lambda e: e[1])
        lo, hi = max(lo, ring[0][1]), min(hi, ring[-1][1])
        top = [(22, 181)] if hi > 190 else [(22, hi)]
        q = [np.array([sign * x * 0.99, NOSE - 0.6, z]) for x, z in [(22, lo)] + ring + top]
        sheet(m, q if sign > 0 else q[::-1], mat, 0.6)
        m.tube(q, 0.4, "Seam", 5, closed=True)
    half(1, 130, 166, "Panel_Tan")
    half(1, 166, 208, "Panel_Violet")
    half(-1, 130, 150, "Panel_Black")
    half(-1, 150, 178, "Panel_Black")
    half(-1, 178, 208, "Panel_Black")

    # The brow: a box that juts out over the hatch, with a window angled back on each side of it
    def part(q, mat, s, thick=0.8, edge=True):
        q = [np.array([s * x, y, z], float) for x, y, z in q]
        q = q if s > 0 else q[::-1]
        sheet(m, q, mat, thick)
        if edge:
            m.tube(q, 0.4, "Seam", 5, closed=True)
        return q
    K, A, B, C, D = (18.6, -84, 190), (22, -61.6, 181), (45, -57.5, 208), (15.7, -84, 213), (21.5, -62, 131)
    E, F, G, H = (12.6, -84, 240), (30, -57, 227), (12.6, MID0, 240), (36, MID0, 238)
    for s in (-1, 1):
        part([K, A, C], "Panel_Black", s)
        part([K, D, A], "Panel_Black" if s < 0 else "Panel_Violet", s)
        q = part([C, A, B], "Panel_Black", s)
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n /= np.linalg.norm(n)
        mid = sum(q) / 3 + UP * 1.2
        ed = [mid + (e - mid) * 0.78 + n * 0.9 for e in q]
        sheet(m, ed, "Glass_Window", 0.5)
        m.tube([e + n * 0.2 for e in ed], 0.55, "Seam", 5, closed=True)
        part([C, B, F, E], "Panel_Silver" if s > 0 else "Panel_Tan", s)
        part([E, F, H, G], "Panel_Tan", s)
        lip = [np.array([s * x, y, z]) for x, y, z in ((K[0], K[1], K[2]), (K[0] + 1.5, -76, 160), (D[0], D[1] - 6, D[2]))]
        foil(m, [lip[0], lip[2], np.array([s * (D[0] - 1), NOSE, 133]), np.array([s * 18, NOSE, 180])][::1 if s > 0 else -1], "Foil_Red", 0.8, 3)
        m.tube(spline(lip, 8), 1.2, "Foil_Red", 8)
    sheet(m, [(-18.6, -84.6, 190), (18.6, -84.6, 190), (12.6, -84.6, 240.4), (-12.6, -84.6, 240.4)], "Panel_Silver", 1.2)
    sheet(m, [(-12.6, -84, 240), (12.6, -84, 240), (12.6, MID0, 240), (-12.6, MID0, 240)], "Panel_Silver", 0.8)
    sheet(m, [(-18, NOSE - 0.5, 178), (18, NOSE - 0.5, 178), (18.6, -84, 190), (-18.6, -84, 190)], "Panel_Tan", 0.8)
    for x in (-8.5, -4.5, 4.5, 8.5):                          # stiffeners under the brow
        m.rod((x, NOSE - 1, 177.4), (x, -83.6, 189.2), 0.45, "Seam", 5)
    m.lathe([(6.4, 0), (6.4, 1.4), (4.6, 1.8), (4.4, 0.4), (0.1, 0.4)], "Steel", 36, center=(0, -85, 211), axis=(0, -1, 0), closed=False)
    m.lathe([(4.4, 0), (4.4, 0.9), (0.1, 0.9)], "Black", 30, center=(0, -85, 211), axis=(0, -1, 0), closed=False)
    for s in (-1, 1):
        m.ball((s * 11, -85.6, 212), 1.5, "Foil_Gold", 12)
    m.lathe([(2.2, 0), (2.2, 3), (1, 5), (0.1, 5)], "Black", 14, center=(7, -85, 228), axis=(0, -1, 0), closed=False)
    # Hatch frame and the sill that leads out to the porch
    for z0, z1, x0, x1 in ((134, 178, -21.5, -17.2), (134, 178, 17.2, 21.5), (169, 178, -20, 20), (131, 137, -21, 21)):
        m.box(((x0 + x1) / 2, NOSE - 0.6, (z0 + z1) / 2), (x1 - x0, 1.6, z1 - z0), "Panel_Tan")
    foil(m, [(-22, -84, 128.6), (22, -84, 128.6), (20, NOSE - 1, 134), (-20, NOSE - 1, 134)], "Foil_Amber", 0.7, 3)

    # Middle section with a propellant tank bulging out of each side
    mid = [(38, 241), (53.5, 229), (57.5, 176), (55, 131)]

    def middle(n, c):
        if abs(n[1]) > 0.9:
            return "Panel_Black"
        if n[2] > 0.9:
            return "Panel_Tan"
        return "Panel_Tan" if 175 < c[2] < 229 else "Panel_Black"
    pts = [(s * x, y, z) for s in (-1, 1) for x, z in mid for y in (MID0, MID1)]
    facets(m, pts, middle)
    for s in (-1, 1):                                         # each side is one big sheet in four parts
        x = lambda z: s * (53.5 + (229 - z) * 4 / 53 + 0.3)
        for a, b in (((MID0, 203), (MID1, 203)), ((0, 176), (0, 229))):
            m.rod((x(a[1]), *a), (x(b[1]), *b), 0.4, "Seam", 5)

    def bulge(s, reach, low, high):
        ring = [(s * 57, -31, 174), (s * 57, 31, 174), (s * 55, -31, 131), (s * 55, 31, 131), (s * 57, -12, 190 if s > 0 else 178), (s * 57, 12, 190 if s > 0 else 178)]
        inner = [(s * (reach - 17), y, z) for y in (-24, 24) for z in (low - 8, high + 6)] + [(s * (reach - 20), y, z) for y in (-11, 11) for z in (129, high + 15)]
        outer = [(s * reach, y, z) for y in (-11.5, 11.5) for z in (low, high)]

        def tint(n, c):
            if abs(n[0]) > 0.95:
                return "Panel_Tan"
            return "Panel_Tan" if n[1] < -0.45 and n[2] > 0.2 else "Panel_Black"
        facets(m, ring + inner + outer, tint, rivets=1)
    bulge(1, 101, 146, 167)
    bulge(-1, 74, 142, 160)

    # Equipment bay at the back: light panels with cut-off corners
    out = [(-44, 154), (44, 154), (44, 203), (19, 217), (-19, 217), (-44, 203)]
    back = [(x, TAIL, z) for x, z in out]
    front = [(x, MID1, z) for x, z in [(-48, 148), (48, 148), (48, 205), (22, 220), (-22, 220), (-48, 205)]]

    def aft(n, c):
        if n[1] > 0.8:
            return "Panel_Tan"
        if n[2] > 0.3:
            return "Panel_Black"
        return "Foil_Silver" if abs(n[0]) > 0.8 else "Panel_Tan"
    facets(m, back + front, aft)
    for x, z in ((-24, 213), (0, 217), (24, 213)):
        m.rod((x, TAIL + 0.3, 154), (x, TAIL + 0.3, 202), 0.32, "Seam", 5)
    m.rod((-44, TAIL + 0.3, 202), (44, TAIL + 0.3, 202), 0.32, "Seam", 5)
    m.box((26, TAIL + 0.5, 172), (2.6, 0.8, 8), "Foil_Amber")
    for s in (-1, 1):                                         # silver film from the panel's edges out to the thrusters
        for z0, z1, mat in ((158, 200, "Foil_Silver"),):
            q = [np.array([s * x, y, z]) for (x, y), z in (((44, 71), z0), ((62, 64), z0 + 8), ((62, 64), z1 - 6), ((44, 71), z1))]
            foil(m, q if s < 0 else q[::-1], mat, 0.7, 4, seed=40 + s)
            q = [np.array([s * x, y, z]) for (x, y), z in (((62, 64), z0 + 8), ((51, 34), z0), ((51, 34), z1), ((62, 64), z1 - 6))]
            foil(m, q if s < 0 else q[::-1], mat, 0.7, 4, seed=50 + s)

    # Film around the ascent engine's space between the stages
    for d in range(0, 360, 45):
        a, b = polar(d, 40), polar(d + 45, 40)
        foil(m, [a + UP * 128, b + UP * 128, b + UP * 151, a + UP * 151], "Foil_Red", 1.2, 5)
    # Roof: docking tunnel ring, target and overhead window
    m.lathe([(16.4, 240), (19.2, 240), (19.2, 244), (17, 246.5), (15.6, 246.5), (15.6, 240)], "Steel", 48)
    m.lathe([(0.1, 241.4), (15.8, 241.4), (15.8, 242.2), (0.1, 242.2)], "Panel_Silver", 40, closed=False)
    x = np.array([25.4, 0, -3.0]) / 25.6                       # the small window over the commander's head
    y = np.array([0, 1.0, 0])
    m.box((23, -43, 239.4), (6, 13, 1.0), "Glass_Window", [x, y, np.cross(x, y)])
    m.box((23, -43, 239.0), (8, 15, 1.0), "Seam", [x, y, np.cross(x, y)])
    m.lathe([(8, 0), (8, 0.8), (0.1, 0.8)], "Black", 28, center=(25, 20, 241), closed=False)
    m.rod((25, 20, 241.8), (25, 20, 249), 0.4, "White", 6)
    for a in (0, 90):
        m.box((25, 20, 249), (9, 0.8, 0.8), "White", [polar(a, 1), polar(a + 90, 1), UP])
    return m


def thrusters():
    m = Mesh()
    for d in (45, 135, 225, 315):
        o, t = polar(d, 1), polar(d + 90, 1)
        c = o * 94 + UP * 182
        base = o * 62 + UP * 182
        for a, b, w, h, mat in ((base, c - o * 6, 13, 15, "Foil_Silver"),):
            v = [q + t * x * w * k + UP * z * h * k for q, k in ((a, 1.25), (b, 0.62)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for i in range(4):
                j = (i + 1) % 4
                foil(m, [v[j], v[i], v[4 + i], v[4 + j]] if True else None, mat if i != 2 else "Panel_Black", 0.7, 5, seed=d + i)
        m.box(c, (9, 11, 13), "Foil_Silver", [o, t, UP])
        m.box(c + UP * 7, (11, 13, 2), "Panel_Black", [o, t, UP])
        x, y = np.sign(o[0]) * np.array([1.0, 0, 0]), np.sign(o[1]) * np.array([0, 1.0, 0])
        for ax, off in ((UP, UP * 8), (-UP, -UP * 6.5), (x, x * 5), (y, y * 5)):
            m.lathe([(1.1, 0), (1.5, 2), (2.6, 6), (3.4, 11.4), (2.9, 11.4), (2.1, 6), (0.7, 1)], "RCS_Nozzle", 20, center=c + off, axis=ax)
            m.lathe([(2.4, 0), (2.4, 1.4), (1.2, 2.2)], "Steel", 16, center=c + off, axis=ax, closed=False)
    return m


def antennas_fixed():
    m = Mesh()
    for base, tip in (((-31, 40, 236), (-34, 62, 251)), ((50, -28, 230), (63, -31, 249))):       # two VHF antennas
        b, c = np.array(base, float), np.array(tip, float)
        m.rod(b, c, 1.3, "Foil_Amber", 8)
        m.rod(b + [0, -12, 1], c, 0.7, "Strut", 6)
        m.lathe([(2.2, -2), (2.2, 2), (0.1, 3)], "Foil_Silver", 14, center=c, closed=False)
        for a in range(8):
            e = np.array([math.cos(a * math.pi / 4), math.sin(a * math.pi / 4) * 0.8, 0.6 * (1 if a % 2 else -0.5)])
            m.rod(c, c + e / np.linalg.norm(e) * 9.5, 0.28, "Strut", 5)
    for s in (-1, 1):                                         # small lamps and the two in-flight antennas
        m.lathe([(2.8, 0), (2.8, 1), (0.3, 5)], "White", 14, center=(s * 34, NOSE - 1.2, 146), axis=(0, -1, 0), closed=False)
    return m


def mast():
    """The antenna that Armstrong and Aldrin's backpacks talked to; it was raised after landing."""
    m = Mesh()
    c = np.array([30, 28, 240.0])                             # the antenna for the walk outside
    m.rod(c, c + UP * 42, 0.35, "Strut", 6)
    for a in range(5):
        p = polar(a * 72, 3.5)
        m.tube([c + UP * 26, c + p + UP * 16, c + p * 0.9 + UP * 12], 0.15, "Strut", 4)
    return m


def dish(r, depth, feed, mat="White"):
    """A dish facing +Z in its own frame."""
    m = Mesh()
    t = np.linspace(0.02, 1, 9)
    m.lathe([(r * q, depth * q * q) for q in t][::-1], "Panel_Silver", 40, closed=False)
    m.lathe([(r * q, depth * q * q + 0.35) for q in t], mat, 40, closed=False)
    m.torus((0, 0, depth), r, 0.4, "Steel", 40, 6)
    for a in range(0, 360, 90):
        m.rod(polar(a, r * 0.72, depth * 0.5), (0, 0, feed), 0.3, "Steel_Dark", 5)
    m.lathe([(1.4, 0), (1.4, feed), (0.1, feed + 1)], "Steel_Dark", 14, closed=False)
    return m


def steerable():
    """The steerable dish, at the origin of its hinge, looking up and back toward Earth."""
    m = Mesh()
    d = dish(13, 3.4, 10)
    a = np.array([-0.35, 0.25, 0.9])
    from shapes import place
    m.join(d, lambda v: place(v, a / np.linalg.norm(a) * 6, a))
    m.box((0, 0, 0), (6, 6, 9), "Foil_Silver")
    m.box((-3, -2, -12), (9, 7, 11), "Foil_Silver")
    m.rod((0, 0, 0), (-3, -2, -10), 1.4, "Steel", 10)
    return m


def radar():
    """The rendezvous radar on the brow, at the origin of its hinge, facing forward."""
    m = Mesh()
    from shapes import place
    m.join(dish(12.2, 4.2, 9), lambda v: place(v, (0, -7, 2), (0, -1, 0.05)))
    m.box((0, 0, 2), (9, 8, 10), "Foil_Silver")
    for s in (-1, 1):
        m.lathe([(3, -2.4), (3, 2.4), (0.1, 2.4)], "Steel", 18, center=(s * 7.4, 0, 0), axis=(s, 0, 0), closed=False)
    return m


def radar_mount():
    m = Mesh()
    for s in (-1, 1):
        m.rod((s * 8.5, -78, 240), (s * 8.5, -80, 258), 1.3, "Foil_Silver", 8)
        m.rod((s * 8.5, -60, 240), (s * 8.5, -80, 258), 1.0, "Foil_Silver", 8)
    m.box((0, -70, 241), (22, 22, 3), "Foil_Silver")
    m.lathe([(2.8, 240), (2.8, 247), (1.5, 249), (0.1, 249)], "Steel", 16, center=(0, -48, 0), closed=False)
    # Boom for the steerable dish, out to the right
    m.rod((-44, 6, 236), (-78, -7, 242), 1.7, "Strut", 10)
    m.rod((-44, -20, 232), (-78, -7, 242), 1.0, "Strut", 8)
    return m


def hatch():
    """The front hatch, in its hinge's frame: it swung inward on the left of a person going out."""
    m = Mesh()
    m.box((17.2, 0, 16), (34, 1.8, 31.6), "Panel_Tan")
    m.box((17.2, -1.0, 16), (29, 0.5, 26), "Panel_Tan")
    m.lathe([(3.6, 0), (3.6, 0.6), (0.1, 0.6)], "Panel_Black", 24, center=(8, -1.2, 16), axis=(0, -1, 0), closed=False)
    m.lathe([(2.6, 0), (2.6, 0.7), (0.1, 0.7)], "Foil_Gold", 24, center=(26, -1.2, 16), axis=(0, -1, 0), closed=False)
    m.box((26, 1.6, 16), (6, 1.4, 1.4), "Steel")
    return m


def engine_up():
    m = Mesh()
    prof = [(5, 158), (3.4, 152), (5.5, 146), (9.5, 138), (13, 130), (15.8, 120)]
    m.lathe(prof[::-1], "SPS_Bell", 44, closed=False)
    m.lathe([(r - 0.6, z) for r, z in prof], "Nozzle_Inside", 44, closed=False)
    m.lathe([(5, 158), (8, 160), (8, 168), (0.1, 170)], "Steel", 28, closed=False)
    return m


def tanks_up():
    m = Mesh()
    m.ball((72, 0, 156), 24.5, "Tank_Fuel", 40)
    m.ball((-45, 0, 153), 19, "Tank_Oxygen", 40)
    for s in (-1, 1):
        for y in (-14, 14):
            m.lathe([(0.1, 192)] + dome(6.2, 6, 198, 6, up=False)[::-1] + dome(6.2, 6, 218, 6), "Tank_Fuel" if y < 0 else "Tank_Oxygen", 22, center=(s * 48, y, 0), closed=False)
        m.ball((s * 47, 0, 226), 6.6, "Helium", 18)
        m.ball((s * 26, 50, 200), 10.5, "Helium", 24)
        m.ball((s * 46, 46, 176), 9.5, "Foil_Gold", 22)
    for i in range(6):                                        # electronics racks in the rear bay
        for j in range(3):
            m.box((-42 + i * 17, 62, 160 + j * 15), (14, 13, 12.6), ["Instrument_Blue", "Instrument_White", "Steel"][(i + j) % 3])
            m.box((-42 + i * 17, 69, 160 + j * 15), (10, 1, 2), "Steel_Dark")
    return m


def cockpit():
    """Where Armstrong and Aldrin stood: panels, hand controllers, engine cover and lockers."""
    m = Mesh()
    m.box((0, -46, 146), (72, 27, 1.6), "Cabin_Gray")         # floor of the front cabin
    m.box((0, 0, 164), (84, 62, 1.4), "Cabin_Gray")           # raised floor of the middle section
    m.box((0, -32.5, 155), (76, 1.2, 18), "Cabin_Panel")
    m.lathe([(17, 164), (17, 181), (14, 184), (0.1, 184)], "Cabin_Light", 40, closed=False)
    m.lathe([(17.2, 176), (17.8, 176), (17.8, 178), (17.2, 178)], "Steel", 40)

    def console(c, size, x, y, rows, cols, seed):
        """A panel of dials, switches and lamps facing the crew. x across, y up the panel."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        x, y = x / np.linalg.norm(x), y / np.linalg.norm(y)
        n = np.cross(x, y)
        c = np.asarray(c, float)
        m.box(c - n * 1.6, (size[0], size[1], 3.2), "Cabin_Panel", [x, y, n])
        r = np.random.default_rng(seed)
        for i in range(rows):
            for j in range(cols):
                q = c + x * size[0] * ((j + 0.5) / cols - 0.5) * 0.94 + y * size[1] * ((i + 0.5) / rows - 0.5) * 0.92
                k = r.random()
                s = min(size[0] / cols, size[1] / rows)
                if k < 0.3:
                    m.lathe([(s * 0.36, 0), (s * 0.36, 0.35), (0.05, 0.35)], "Dial", 16, center=q, axis=n, closed=False)
                    m.box(q + n * 0.42, (s * 0.06, s * 0.5, 0.1), "Dial_White", [x, y, n])
                elif k < 0.5:
                    m.box(q + n * 0.2, (s * 0.7, s * 0.55, 0.4), "Dial", [x, y, n])
                    m.box(q + n * 0.45, (s * 0.5, s * 0.08, 0.1), "Dial_White", [x, y, n])
                else:
                    for e in (-0.25, 0.25):
                        m.rod(q + x * s * e, q + x * s * e + n * 0.9 + y * 0.35, 0.16, "Steel", 5)
                        m.box(q + x * s * e + y * s * 0.3, (s * 0.3, s * 0.08, 0.12), "Dial_White", [x, y, n])
    for s in (-1, 1):
        console((s * 9.6, -64, 196), (18, 24), (-1, 0, 0), (0, -0.25, 1), 5, 6, 4 + s)                   # main panels
        console((s * 12.5, -56, 180), (22, 9), (-1, 0, 0), (0, -0.75, 0.66), 2, 6, 14 + s)
        console((s * 44, -46, 187), (24, 15), (0, -s, 0), (s * 0.3, 0, 1), 4, 8, 24 + s)                  # side panels
        console((s * 42, -46, 171), (24, 9), (0, -s, 0), (s * 0.85, 0, 0.5), 2, 8, 34 + s)
        for x in (s * 13, s * 34):                            # hand controllers and arm rests
            m.box((x, -47, 180), (3, 10, 1.4), "Cabin_Gray")
            m.rod((x, -52, 180), (x, -52, 186), 0.9, "Black", 10)
        m.box((s * 36, -20, 184), (14, 20, 38), "Cabin_Light")          # lockers and life support
        m.box((s * 36, 14, 184), (14, 34, 38), "Cabin_Light")
        for z in (172, 184, 196):
            m.box((s * 28.6, 14, z), (0.6, 30, 10.6), "Cabin_Gray")
            m.box((s * 28.6, -20, z), (0.6, 17, 10.6), "Cabin_Gray")
    q = np.array([0, -55.5, 172.5])                             # the computer's keyboard and display
    ax = [np.array([-1.0, 0, 0]), np.array([0, -0.75, 0.66]), np.array([0, 0.66, 0.75])]
    m.box(q + ax[2] * 0.6, (8, 8, 1.6), "Cabin_Light", ax)
    m.box(q + ax[2] * 1.5 + ax[1] * 1.8, (6.6, 3.4, 0.2), "Dial", ax)
    for i in range(3):
        for j in range(6):
            m.box(q + ax[2] * 1.6 + ax[0] * (j - 2.5) * 1.15 - ax[1] * (0.8 + i * 1.1), (0.9, 0.85, 0.5), "Dial_White", ax)
    m.lathe([(2.4, 212), (2.4, 236), (0.1, 236)], "Steel_Dark", 18, center=(0, -50, 0), closed=False)     # telescope
    m.lathe([(15.5, 224), (16.4, 224), (16.4, 240), (15.5, 240)], "Cabin_Gray", 40)
    for y in (31.0,):
        m.box((0, y, 196), (84, 1.2, 62), "Cabin_Gray")
    for i in range(6):
        m.tube(spline([(-24 + i * 9, 29.5, 170 + (i % 3) * 8), (-20 + i * 9, 27.5, 190), (-26 + i * 9, 29.5, 212)], 10), 0.9, "Cabin_Light" if i % 2 else "Pipe_Hose", 8)
    return m


# ---------------------------------------------------------------- putting it together

def build(mats, at=(0, 0, 0)):
    """Eagle with its legs out, standing at `at` (meters). Returns its root."""
    at = np.asarray(at, float)
    root = empty("Eagle", at)
    put = lambda mesh, name, parent, smooth=35: make(mesh, name, mats, parent, IN, world(parent) - at, smooth)
    m = lower_body()
    legs_fixed(m)
    put(m, "Eagle_Lower_Body", root, 38)
    put(porch(), "Eagle_Porch", root)
    put(deflectors(), "Eagle_Deflectors", root, 50)
    put(engine_down(), "Eagle_Landing_Engine", empty("Gimbal_Eagle", at + [0, 0, 66 * IN], root))
    put(tanks_down(), "Eagle_Lower_Tanks", root)
    put(frame(), "Eagle_Frame", root)
    legs_mesh = None
    for k, d in enumerate((0, 90, 180, 270)):
        turn = math.radians(d - 90)                           # the leg's frame has +X out
        a = polar(d, APEX[0]) + UP * APEX[2]
        side = empty(f"Eagle_Side_{k + 1}", at, root)
        side.rotation_euler = (0, 0, turn)
        h = bpy.data.objects.new(f"Hinge_Leg_{k + 1}", None)
        bpy.context.scene.collection.objects.link(h)
        h.parent = side
        h.location = APEX * IN
        h.empty_display_size = 0.4
        if k in (0, 1):
            o = make(leg(k), f"Eagle_Leg_{k + 1}", mats, h, IN, (0, 0, 0), 30)
            legs_mesh = o
        else:
            o = legs_mesh.copy()
            o.name = f"Eagle_Leg_{k + 1}"
            bpy.context.scene.collection.objects.link(o)
            o.parent = h
        if k == 0:
            brace = make(braces(False), "Eagle_Braces_1", mats, side, IN)
        else:
            b = brace.copy()
            b.name = f"Eagle_Braces_{k + 1}"
            bpy.context.scene.collection.objects.link(b)
            b.parent = side
        if k:
            make(probe(True), f"Eagle_Probe_Bent_{k + 1}", mats, h, IN)
            make(probe(False), f"Prop_Probe_{k + 1}", mats, h, IN)
    W = (FLAT + HALF) / math.sqrt(2)
    g = empty("Hinge_Tray", at + (polar(315, W + 0.5) + UP * 60) * IN, root)
    make(tray(), "Eagle_Tray", mats, g, IN, (0, 0, 0), 30)

    up = empty("Fly_Ascent", at + [0, 0, DECK_TOP * IN], root)
    put(upper_shell(), "Eagle_Upper_Shell", up, 30)
    put(thrusters(), "Eagle_Thrusters", up)
    a = antennas_fixed()
    a.join(radar_mount())
    put(a, "Eagle_Antennas", up)
    put(mast(), "Eagle_Walk_Antenna", up)
    g = empty("Hinge_Eagle_Dish", at + np.array([-80, -7, 246]) * IN, up)
    make(steerable(), "Eagle_Dish", mats, g, IN)
    g = empty("Hinge_Radar", at + np.array([0, -82, 259]) * IN, up)
    make(radar(), "Eagle_Radar", mats, g, IN)
    g = empty("Hinge_Hatch", at + np.array([-17.2, NOSE - 0.8, 137]) * IN, up)
    make(hatch(), "Eagle_Hatch", mats, g, IN)
    put(engine_up(), "Eagle_Ascent_Engine", up)
    put(tanks_up(), "Eagle_Upper_Tanks", up)
    put(cockpit(), "Eagle_Cockpit", up)
    return root


def twin(root, mats, prefix, parent, at):
    """Eagle as it rode inside the rocket: a second copy that shares its meshes, with the legs folded and
    nothing that was put out on the Moon. Every object gets `prefix` in front of its name."""
    skip = ("Eagle_Probe_Bent", "Prop_", "Eagle_Walk_Antenna", "Eagle_Braces")
    folded = None

    def copy(o, up):
        nonlocal folded
        if o.name.startswith(skip):
            return
        n = o.copy()                                          # shares the mesh
        n.name = prefix + o.name
        bpy.context.scene.collection.objects.link(n)
        n.parent = up
        if o.name.startswith("Hinge_Leg"):
            n.rotation_euler = (0, FOLD, 0)
            b = folded.copy() if folded else make(braces(True), "x", mats, None, IN)
            if folded:
                bpy.context.scene.collection.objects.link(b)
            folded = folded or b
            b.name = prefix + "Eagle_Braces_" + o.name[-1]
            b.parent = up
        for c in o.children:
            copy(c, n)
        return n
    n = copy(root, parent)
    n.location = np.asarray(at, float) - (world(parent) if parent else 0)
    return n
