"""
Turn the Smithsonian's laser scan of the 1903 Wright Flyer into straight, separate parts.

    python scripts/straighten.py <scan folder> <work folder>        (needs numpy and scipy)

The scan is CC0. Unzip this file into <scan folder> (23 OBJ parts, inches):
https://smithsonian-open-access.s3-us-west-2.amazonaws.com/3d/d8c62e5e-4ebc-11ea-b77f-2e728ce88125/resources/wright_flyer-full_resolution.obj.zip

The museum displays the aircraft leaning about 1.4 degrees to its left with its wings warped, so
this script levels it, then takes the warp out of the outer wings: the two sides are twisted by
opposite amounts, so the average of one side and the mirror of the other is the untwisted shape.
Struts, wires and fittings between the wings move with them.

Writes <work>/parts.npz, one vertex and face array for each connected piece, in metres with
X forward, Y to the pilot's left, Z up and the origin on top of the launching rail; and
<work>/wings.npz, height maps of both wings that build_model.py uses to fit the ribs and spars.
"""

import glob
import os
import subprocess
import sys

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

SCAN, WORK = sys.argv[1], sys.argv[2]
INCH = 0.0254
# The aircraft's axes in the scan's own coordinates, from its leading edges and propeller shafts.
CENTER = np.array([-288.3775499, -47.4839889])
RIGHT = np.array([-0.6190067, 0.7853857])
FORWARD = np.array([-0.7853857, -0.6190067])
ROLL = np.radians(1.42)
RAIL_TOP = -188.2                 # inches, where the front roller touches the rail
WING_JOINT = 96.0                 # the wings bend and warp outboard of this strut
TIP_L, TIP_R = 240.9, 244.9       # the right wing is four inches longer


def read_obj(path):
    cache = os.path.join(WORK, "cache", os.path.basename(path)[:-4].replace(" ", "_") + ".npz")
    if not os.path.exists(cache):
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        def grab(cmd, dtype):
            return np.array(subprocess.run(cmd, shell=True, capture_output=True).stdout.split(), dtype=dtype).reshape(-1, 3)
        v = grab(f"grep '^v ' '{path}' | cut -c3-", np.float32)
        f = grab(f"grep '^f ' '{path}' | cut -c3- | sed 's#/[^ ]*##g'", np.int64) - 1
        np.savez(cache, V=v, F=f.astype(np.int32))
    d = np.load(cache)
    return d["V"].astype(np.float64), d["F"]


def level(v):
    """Scan coordinates to inches: x to the right, y forward, z up, with the lean taken out."""
    q = v[:, :2] - CENTER
    x, y, z = q @ RIGHT, q @ FORWARD, v[:, 2] + 140
    c, s = np.cos(ROLL), np.sin(ROLL)
    return np.c_[x * c + z * s, y, -x * s + z * c - 140]


def pieces(v, f):
    """Split a mesh into its connected pieces, welding the duplicate vertices first."""
    _, first, inv = np.unique(v.round(4), axis=0, return_index=True, return_inverse=True)
    v, f = v[first], inv.reshape(-1)[f]
    n = len(v)
    g = coo_matrix((np.ones(len(f) * 2), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    lf = lab[f[:, 0]]
    for k in np.nonzero(np.bincount(lf) >= 60)[0]:
        ff = f[lf == k]
        used, new = np.unique(ff, return_inverse=True)
        yield v[used], new.reshape(-1, 3)


XS, YS = np.arange(-246, 247, 1.0), np.arange(-98, -14, 1.0)


def height_maps(v):
    """Top and bottom of a wing on a one-inch grid (NaN outside its outline)."""
    i = np.rint(v[:, 0] - XS[0]).astype(int)
    j = np.rint(v[:, 1] - YS[0]).astype(int)
    ok = (i >= 0) & (i < len(XS)) & (j >= 0) & (j < len(YS))
    top = np.full((len(XS), len(YS)), -np.inf)
    bot = np.full_like(top, np.inf)
    np.maximum.at(top, (i[ok], j[ok]), v[ok, 2])
    np.minimum.at(bot, (i[ok], j[ok]), v[ok, 2])
    top[np.isinf(top)] = np.nan
    bot[np.isinf(bot)] = np.nan
    return top, bot


def fill(a):
    idx = distance_transform_edt(np.isnan(a), return_distances=False, return_indices=True)
    return a[tuple(idx)]


def mirror_x(x):
    """The matching station on the other side; the outer right wing is four inches longer."""
    ax = np.abs(x)
    own, other = np.where(x > 0, TIP_R, TIP_L), np.where(x > 0, TIP_L, TIP_R)
    out = WING_JOINT + (ax - WING_JOINT) * (other - WING_JOINT) / (own - WING_JOINT)
    return -np.sign(x) * np.where(ax > WING_JOINT, out, ax)


def unwarp_field(v):
    top, bot = height_maps(v)
    mid = fill((top + bot) / 2)
    f = RegularGridInterpolator((XS, YS), mid, bounds_error=False, fill_value=None)
    gx, gy = np.meshgrid(XS, YS, indexing="ij")
    other = f(np.c_[mirror_x(gx.ravel()), gy.ravel()]).reshape(mid.shape)
    ramp = np.clip((np.abs(gx) - 44) / (WING_JOINT - 44), 0, 1)
    delta = gaussian_filter((other - mid) / 2, (10, 8), mode="nearest") * ramp
    return RegularGridInterpolator((XS, YS), delta, bounds_error=False, fill_value=None)


def clip_xy(v):
    return np.c_[np.clip(v[:, 0], XS[0], XS[-1]), np.clip(v[:, 1], YS[0], YS[-1])]


def to_metres(v):
    return np.c_[v[:, 1], -v[:, 0], v[:, 2] - RAIL_TOP] * INCH


def main():
    os.makedirs(WORK, exist_ok=True)
    found = {}
    for path in sorted(glob.glob(os.path.join(SCAN, "**", "*.obj"), recursive=True)):
        name = os.path.basename(path)[:-4].replace(" ", "_").replace("Top_Support_Pivot_Link.wrpWing", "Wing")
        if "Complete" in name or not os.path.isfile(path):
            continue
        v, f = read_obj(path)
        found[name] = list(pieces(level(v), f))
        print(name, len(found[name]), flush=True)

    wings = [p for p in found["Full_Wing_Surface_Group"] if np.ptp(p[0][:, 0]) > 400]
    upper, lower = sorted(wings, key=lambda p: -p[0][:, 2].mean())
    up, lo = unwarp_field(upper[0]), unwarp_field(lower[0])

    def straight(name, v):
        v = v.copy()
        if name == "upper":
            v[:, 2] += up(clip_xy(v))
        elif name == "lower":
            v[:, 2] += lo(clip_xy(v))
        else:
            t = np.clip((v[:, 2] + 170) / 74, 0, 1)
            v[:, 2] += lo(clip_xy(v)) * (1 - t) + up(clip_xy(v)) * t
        return v

    out, k = {}, 0
    for name, parts in found.items():
        for v, f in parts:
            label = name
            if name == "Full_Wing_Surface_Group":
                label = "upper" if v is upper[0] else "lower" if v is lower[0] else "Elevator_Surfaces"
            out[f"{k:03d}|{label}|V"] = to_metres(straight(label, v)).astype(np.float32)
            out[f"{k:03d}|{label}|F"] = f.astype(np.int32)
            k += 1
    np.savez(os.path.join(WORK, "parts.npz"), **out)
    maps = {}
    for label, (v, _) in (("upper", upper), ("lower", lower)):
        t, b = height_maps(straight(label, v))
        maps[label + "_top"], maps[label + "_bottom"] = t, b
    np.savez(os.path.join(WORK, "wings.npz"), x=XS, y=YS, **maps)
    print("wrote", k, "pieces")


main()
