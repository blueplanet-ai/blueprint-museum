"""
Measure the body, wing roots and pods on the Smithsonian's 3D scan of Discovery and write
scripts/body_scan.json, which build_model.py builds those parts from. Run once, with the
scan at scan/discovery_scan.glb (see scan_bake.py):

    python scripts/measure_body.py      (with the `bpy` module)

The tables, all in the drawings' coordinates (x aft of the nose tip, y out from the
centerline, z up), with the two sides averaged:

    upper   distance from the body's axis (y 0, z 6) to its skin, by station and angle from the top
    side    half width of the aft body by station and height, down to the flare beside the engines
    under   height of the underside, body and wing together
    over    height of the wing's upper side
    pod     distance from an axis inside the pod to its skin, by station and angle
    pod_nose   distance from the body's axis to the skin where the pod's nose rises out of it
    leading_edge   (span y, x) where the wing starts

Gaps (open gear doors, rays that miss) are filled in smoothly from around them.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import measure_nose as nose  # noqa: E402
import scan_bake  # noqa: E402

NOSE_X = nose.NOSE_X
AXIS_Z = 6.0
POD_AXIS = (2.4, 8.1)  # (y, z)


def spread(lo, hi, step):
    return [round(lo + step * k, 3) for k in range(int(round((hi - lo) / step)) + 1)]


def cast(tree, x, y, z, d, reach):
    """Distance along d (drawing axes) from (x, y, z) to the scan, or nan."""
    hit = tree.ray_cast(Vector((NOSE_X - x, y, z)), Vector((-d[0], d[1], d[2])), reach)
    return hit[3] if hit[0] else math.nan


def both(measure):
    """The mean of a measurement on the two sides, or the one that worked."""
    got = [v for v in (measure(1), measure(-1)) if not math.isnan(v)]
    return sum(got) / len(got) if got else math.nan


def table(rows, cols, measure):
    return np.array([[both(lambda side: measure(r, c, side)) for c in cols] for r in rows])


def around(tree, axis, start):
    """A measurement of the distance from a lengthwise axis (y, z) to the skin, from outside in."""
    def measure(x, a, side):
        t = math.radians(a)
        dy, dz = math.sin(t), math.cos(t)
        far = start(dy, dz)
        d = cast(tree, x, side * (axis[0] + dy * far), axis[1] + dz * far, (0, -side * dy, -dz), far)
        return far - d
    return measure


def fill(grid, passes=600):
    """Fill the gaps by letting the known values spread into them until they are smooth."""
    known = ~np.isnan(grid)
    if known.all():
        return grid
    from_near = scan_bake.inpaint(padded(grid), padded(known.astype(float))[..., 0] > 0.5)[..., 0]
    out = np.where(known, grid, from_near[:grid.shape[0], :grid.shape[1]])
    for _ in range(passes):
        p = np.pad(out, 1, mode="edge")
        out = np.where(known, grid, (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)
    return out


def padded(a):
    n = 2 ** math.ceil(math.log2(max(a.shape)))
    big = np.zeros((n, n, 1))
    big[:a.shape[0], :a.shape[1], 0] = np.nan_to_num(a)
    return big


def despike(grid, limit):
    """Drop values that stand out from the middle of their neighborhood."""
    p = np.pad(grid, 2, constant_values=np.nan)
    near = np.stack([p[2 + i:p.shape[0] - 2 + i, 2 + j:p.shape[1] - 2 + j] for i in range(-2, 3) for j in range(-2, 3)])
    with np.errstate(all="ignore"):
        return np.where(np.abs(grid - np.nanmedian(near, 0)) > limit, np.nan, grid)


def smoothed(grid, rows, cols):
    """Even out the scan's grain: a Gaussian blur over so many table rows and columns."""
    for axis, sigma in ((0, rows), (1, cols)):
        if not sigma:
            continue
        n = int(3 * sigma + 0.5)
        kernel = np.exp(-0.5 * (np.arange(-n, n + 1) / sigma) ** 2)
        kernel /= kernel.sum()
        pad = [(n, n) if a == axis else (0, 0) for a in (0, 1)]
        p = np.pad(grid, pad, mode="reflect", reflect_type="odd")
        grid = np.apply_along_axis(lambda v: np.convolve(v, kernel, "valid"), axis, p)
    return grid


def main():
    bpy.ops.wm.open_mainfile(filepath=scan_bake.BLEND)
    bpy.context.scene.frame_set(scan_bake.BAKE_FRAME)
    tree = nose.scan_tree()
    out = {"note": "Shape of the body, wing roots and pods, measured on the Smithsonian 3D "
                   "scan of Discovery by measure_body.py. Meters and degrees."}

    def write(name, rows, cols, grid, blur=(0, 0), **more):
        print("%-6s %d x %d, %.1f%% filled in" % (name, len(rows), len(cols), 100 * np.isnan(grid).mean()))
        out[name] = {"rows": rows, "cols": cols, "values": np.round(smoothed(fill(grid), *blur), 3).tolist(), **more}

    xs, angles = spread(8.6, 27.2, 0.3), spread(0, 90, 3)
    write("upper", xs, angles, despike(table(xs, angles, around(tree, (0.0, AXIS_Z), lambda dy, dz: 4.5)), 0.05),
          blur=(3, 0.5), axis=[0.0, AXIS_Z])

    xs, zs = spread(27.2, 32.4, 0.2), spread(2.8, 6.4, 0.1)
    side = table(xs, zs, lambda x, z, s: 3.6 - cast(tree, x, s * 3.6, z, (0, -s, 0), 1.2))
    side[[x < 29.8 for x in xs]] = np.where(np.array(zs) < 4.3, np.nan, side[[x < 29.8 for x in xs]])  # inside the wing
    side[side > 3.33] = np.nan  # the elevon's inner end
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    side[(X > 31.9) & (side < 2.95) & (Z > 3.0)] = np.nan  # past the slanted back wall
    write("side", xs, zs, despike(side, 0.05), blur=(1.5, 1.5))

    xs, ys = spread(7.0, 32.4, 0.1), spread(0.0, 12.0, 0.1)
    under = table(xs, ys, lambda x, y, s: 1.95 + cast(tree, x, s * y, 1.95, (0, 0, 1), 3.2))
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    under[(X > 20.2) & (X < 24.7) & (Y > 2.55) & (Y < 4.95)] = np.nan  # the open main wheel wells and doors
    under[(X > 26.9) & (X < 29.0) & (Y < 2.4)] = np.nan  # the open doors of the external tank's fuel lines
    under = despike(under, 0.06)
    write("under", xs, ys, under, blur=(1, 1))
    over = table(xs, ys, lambda x, y, s: 6.0 - cast(tree, x, s * y, 6.0, (0, 0, -1), 4.0) if y > 2.75 else math.nan)
    over[(X > 28.5) & (Y < 3.5)] = np.nan  # the body's flare
    write("over", xs, ys, despike(over, 0.08), blur=(1, 1))

    outline = []  # the wing's leading edge: the first x with anything between the two surfaces
    for y in spread(2.8, 11.9, 0.1):
        front = both(lambda s: min((x for x in spread(7.0, 31.0, 0.02)
                                    if not math.isnan(cast(tree, x, s * y, 0.9, (0, 0, 1), 3.9 if y > 3.0 else 3.4))
                                    and cast(tree, x, s * y, 0.9, (0, 0, 1), 5.0) > 1.9), default=math.nan))
        outline.append((y, round(front, 3)))
    out["leading_edge"] = outline

    xs, angles = spread(27.0, 32.35, 0.107), spread(0, 355, 5)
    write("pod", xs, angles, despike(table(xs, angles, around(
        tree, POD_AXIS, lambda dy, dz: min(2.6, (POD_AXIS[0] - 0.6) / -dy) if dy < -0.05 else 2.6)), 0.25), blur=(1, 0.7), axis=POD_AXIS)
    xs, angles = spread(27.2, 28.2, 0.05), spread(0, 100, 2)
    write("pod_nose", xs, angles, table(xs, angles, around(tree, (0.0, AXIS_Z), lambda dy, dz: 4.5)), blur=(1, 0.5))
    with open(os.path.join(HERE, "body_scan.json"), "w") as fh:
        json.dump(out, fh, separators=(",", ":"))


if __name__ == "__main__":
    main()
