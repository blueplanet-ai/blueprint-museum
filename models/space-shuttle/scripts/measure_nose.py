"""
Measure the nose and crew cabin on the Smithsonian's 3D scan of Discovery and write
scripts/nose_scan.json, which build_model.py builds the forward fuselage from. Run once, with the
scan at scan/discovery_scan.glb (see scan_bake.py):

    python scripts/measure_nose.py      (with the `bpy` module)

At each station the scan is sampled with rays aimed at an axis inside the body. The two sides are
averaged. Where the scan has an opening (windows, thrusters, star trackers, the nose wheel well) the
surface is filled in smoothly from around it; build_model.py cuts the openings itself.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_bake  # noqa: E402
import shapes as S  # noqa: E402

NOSE_X = 18.52
AXIS = [(0.0, 4.59), (6.0, 5.69)]  # (x, z) of the axis the rays aim at; level after the last point
STEP_X, STEP_A = 0.05, 2  # the grid that is written: meters and degrees
FINE = 5  # rays per grid step


def axis_z(x):
    (x0, z0), (x1, z1) = AXIS
    return z0 + (z1 - z0) * min(max((x - x0) / (x1 - x0), 0.0), 1.0)


def scan_tree():
    to_drawing = bpy.data.objects["Orbiter"].matrix_world.inverted()
    verts, faces = [], []
    for o in scan_bake.import_scan():
        base, m = len(verts), to_drawing @ o.matrix_world
        verts += [m @ v.co for v in o.data.vertices]
        faces += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, faces)


def inside(poly, x, a):
    hit = False
    for (x0, a0), (x1, a1) in zip(poly, poly[1:] + poly[:1]):
        if (a0 > a) != (a1 > a) and x < x0 + (x1 - x0) * (a - a0) / (a1 - a0):
            hit = not hit
    return hit


def grown(poly, k):
    cx, ca = (sum(p[i] for p in poly) / len(poly) for i in (0, 1))
    return [(cx + (x - cx) * k, ca + (a - ca) * k) for x, a in poly]


WINDOWS = [grown(w, 1.10) for w in S.WINDOWS]
STAR_TRACKERS = [(4.85, 30.5, 0.24, 9.0), (4.76, 65.0, 0.27, 7.5)]  # port side only


def is_open(x, a, r, side):
    """True where the scan shows an opening instead of the skin (a: degrees from the top)."""
    if any(inside(w, x, a) for w in WINDOWS):
        return True
    for (cx, ca), hx, ha, skew, *_ in S.NOSE_THRUSTERS:
        if ((x - cx - skew * (a - ca)) / (hx + 0.05)) ** 2 + ((a - ca) / (ha + 2.0)) ** 2 < 1:
            return True
    if side > 0:
        for cx, ca, hx, ha in STAR_TRACKERS + [(*S.HATCH_WINDOW[:2], 0.2, 5.0)]:
            if ((x - cx) / hx) ** 2 + ((a - ca) / ha) ** 2 < 1:
                return True
    if 0.68 < x < 3.90 and a > 132.5 + 8.2 * (x - 0.85):  # behind the open nose gear doors
        return True
    return a > 90 and 3.0 < x < 4.40 and r * math.sin(math.radians(a)) < 0.78  # the well and the gear leg


def sample(tree, x, a, side):
    t = math.radians(a)
    d = Vector((0, side * math.sin(t), math.cos(t)))
    o = Vector((NOSE_X - x, 0, axis_z(x)))
    hit = tree.ray_cast(o + d * 6, -d, 6)[0]
    return (hit - o).length if hit else math.nan


def fill(r):
    """Fill the gaps (nan) with the smoothest surface through what is around them: the one whose
    squared Laplacian is least. The grid mirrors at the top and belly centerlines."""
    rows, cols = r.shape
    gap = np.argwhere(np.isnan(r))
    index = {(i, j): k for k, (i, j) in enumerate(gap)}
    near = {(i + di, j + dj) for i, j in gap for di, dj in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 < i + di < rows - 1 and 0 <= j + dj < cols}
    A, b = np.zeros((len(near), len(gap))), np.zeros(len(near))
    for row, (i, j) in enumerate(sorted(near)):
        for di, dj, w in ((0, 0, -4.0), (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0)):
            jj = j + dj
            jj = -jj if jj < 0 else 2 * (cols - 1) - jj if jj >= cols else jj
            k = index.get((i + di, jj))
            if k is None:
                b[row] -= w * r[i + di, jj]
            else:
                A[row, k] += w
    out = r.copy()
    out[tuple(gap.T)] = np.linalg.lstsq(A, b, rcond=None)[0]
    return out


def smooth(r):
    """Average out the scan's grain: a [1 2 1] pass each way, mirrored at the centerlines."""
    p = np.pad(r, ((0, 0), (1, 1)), mode="reflect")
    r = (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:]) / 4
    r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4
    return r


def main():
    bpy.ops.wm.open_mainfile(filepath=scan_bake.BLEND)
    bpy.context.scene.frame_set(scan_bake.BAKE_FRAME)
    tree = scan_tree()
    xs = [0.05, 0.075] + [round(0.1 + STEP_X * i, 3) for i in range(int((9.0 - 0.1) / STEP_X) + 1)]
    angles = list(range(0, 181, STEP_A))
    r = np.full((len(xs), len(angles)), np.nan)
    offsets = [(k - (FINE - 1) / 2) / FINE for k in range(FINE)]
    for i, x in enumerate(xs):
        for j, a in enumerate(angles):
            got = []
            for side in (1, -1):
                for du in offsets if x > 0.2 else (0.0,):
                    for dv in offsets:
                        fx, fa = x + du * STEP_X, abs(a + dv * STEP_A)
                        fa = 360 - fa if fa > 180 else fa
                        v = sample(tree, fx, fa, side)
                        if not math.isnan(v) and not is_open(fx, fa, v, side):
                            got.append(v)
            if len(got) >= FINE:
                r[i, j] = np.median(got) if len(got) < 10 else np.mean(got)
    print("filled in %.1f%% of the grid" % (100 * np.isnan(r).mean()))
    r = fill(r)
    ahead = np.array(xs) < 5.0  # forward of the windshield, whose edges stay as sharp as the grid allows
    r[ahead] = smooth(smooth(r[ahead]))
    with open(os.path.join(HERE, "nose_scan.json"), "w") as fh:
        json.dump({"note": "Distance (m) from the axis to the nose's skin, by station x (m aft of the nose tip) and "
                           "angle (degrees from the top), measured on the Smithsonian 3D scan of Discovery.",
                   "axis": AXIS, "x": xs, "angle": angles, "r": np.round(r, 4).tolist()}, fh)


if __name__ == "__main__":
    main()
