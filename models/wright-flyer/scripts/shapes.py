"""Small geometry helpers for build_model.py: cloth surfaces cut from the scan, tubes, sweeps and lathes."""

import math

import numpy as np

TAU = 2 * math.pi


def rotation(axis, angle):
    """Rotation matrix about an axis (right-handed, radians)."""
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * k @ k


def turn(v, axis, angle, center):
    c = np.asarray(center, float)
    return (v - c) @ rotation(axis, angle).T + c


# ---------------------------------------------------------------- cloth

class Cutter:
    """Cross-sections of a scanned surface. Columns of v are (chord, span, thickness)."""

    def __init__(self, v, f):
        tri = v[f].astype(np.float32)
        lo, hi = tri[:, :, 1].min(1), tri[:, :, 1].max(1)
        order = np.argsort(lo)
        self.tri, self.lo, self.hi = tri[order], lo[order], hi[order]
        self.reach = float((hi - lo).max())

    def cut(self, s):
        """Segments (n, 2, 2) of (chord, thickness) where the plane span = s meets the surface."""
        a, b = np.searchsorted(self.lo, [s - self.reach, s])
        t = self.tri[a:b][self.hi[a:b] > s]
        d = t[:, :, 1] - s
        ends, seen = np.zeros((len(t), 2, 2)), np.zeros(len(t), int)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            m = (d[:, i] > 0) != (d[:, j] > 0)
            w = d[m, i] / (d[m, i] - d[m, j])
            ends[m, np.minimum(seen[m], 1)] = t[m][:, i][:, [0, 2]] * (1 - w)[:, None] + t[m][:, j][:, [0, 2]] * w[:, None]
            seen[m] += 1
        return ends[seen == 2]

    def profile(self, s, share):
        """Top and bottom points at the given shares of the chord (0 leading edge, 1 trailing edge)."""
        seg = self.cut(s)
        c0, c1 = seg[:, :, 0].min(1), seg[:, :, 0].max(1)
        lead, trail = c1.max(), c0.min()
        top, bottom = [], []
        for k in share:
            c = np.clip(lead + (trail - lead) * k, trail + 1e-4, lead - 1e-4)
            m = (c0 <= c) & (c1 >= c)
            d = seg[m, 1, 0] - seg[m, 0, 0]
            w = np.where(np.abs(d) > 1e-9, (c - seg[m, 0, 0]) / np.where(np.abs(d) > 1e-9, d, 1), 0.5)
            z = seg[m, 0, 1] + (seg[m, 1, 1] - seg[m, 0, 1]) * np.clip(w, 0, 1)
            top.append((c, z.max() if len(z) else np.nan))
            bottom.append((c, z.min() if len(z) else np.nan))
        top, bottom = np.array(top), np.array(bottom)
        for p in (top, bottom):
            bad = np.isnan(p[:, 1])
            if bad.any():
                p[bad, 1] = np.interp(np.nonzero(bad)[0], np.nonzero(~bad)[0], p[~bad, 1])
        for i in (0, -1):                             # both faces meet at the edges
            top[i] = bottom[i] = (top[i] + bottom[i]) / 2
        return top, bottom


def cloth(cutter, stations, share=26):
    """A clean grid laid over a scanned cloth surface: (stations, n, 2) points for each face.
    share: the chord shares to follow between the edges, or how many to spread over the chord."""
    if np.ndim(share):
        share = np.r_[0, share, 1]
    else:
        u = np.linspace(0, 1, share)
        share = 0.55 * (1 - np.cos(math.pi * u)) / 2 + 0.45 * u
    faces = [cutter.profile(s, share) for s in stations]
    return np.array([p[0] for p in faces]), np.array([p[1] for p in faces])


def cloth_mesh(top, bottom, stations):
    """Vertices (chord, span, thickness), quads and per-vertex (span, chord share) for a cloth skin."""
    s, n = top.shape[:2]
    ring = 2 * n - 2
    v = np.zeros((s, ring, 3))
    v[:, :n, [0, 2]], v[:, n:, [0, 2]] = top, bottom[:, -2:0:-1]
    v[:, :, 1] = np.asarray(stations)[:, None]
    grid = np.arange(s * ring).reshape(s, ring)
    nxt = np.roll(grid, -1, axis=1)
    quads = np.stack([grid[:-1], nxt[:-1], nxt[1:], grid[1:]], -1).reshape(-1, 4).tolist()
    for row, flip in ((grid[0], False), (grid[-1], True)):         # close both ends
        for i in range(n - 1):
            a, b, c, d = row[i], row[i + 1], row[(ring - i - 1) % ring], row[(ring - i) % ring]
            q = [d, c, b, a] if not flip else [a, b, c, d]
            quads.append([int(x) for x in dict.fromkeys(q)])
    lead = v[:, :1, 0]
    chord = lead - v[:, n - 1:n, 0]
    uv = np.stack([np.broadcast_to(v[:, :, 1], (s, ring)), (lead - v[:, :, 0]) / chord], -1)
    return v.reshape(-1, 3), quads, uv.reshape(-1, 2)


def find_ribs(cutter, lo, hi, at=0.42, step=0.01, least=0.0008, apart=0.18):
    """Span positions where the cloth peaks over a rib."""
    s = np.arange(lo, hi, step)
    h = np.array([cutter.profile(x, [0, at, 1])[0][1, 1] for x in s])
    k = np.exp(-0.5 * (np.arange(-30, 31) / 12.0) ** 2)
    pad = np.pad(h, 30, mode="reflect")
    bump = h - np.convolve(pad, k / k.sum(), "valid")
    found = []
    for i in np.argsort(-bump):
        if bump[i] < least:
            break
        if all(abs(s[i] - q) > apart for q in found):
            found.append(float(s[i]))
    return sorted(found)


# ---------------------------------------------------------------- solids

def frames(path, closed=False):
    p = np.asarray(path, float)
    t = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    up = np.array([0, 0, 1.0]) if abs(t[:, 2]).mean() < 0.9 else np.array([1.0, 0, 0])
    side = np.cross(up, t)
    side /= np.linalg.norm(side, axis=1)[:, None]
    return p, t, side, np.cross(t, side)


def sweep(path, outline, closed=False):
    """Carry a flat outline (side, up) along a path."""
    p, _, side, up = frames(path, closed)
    o = np.asarray(outline, float)
    n, m = len(p), len(o)
    v = (p[:, None] + side[:, None] * o[None, :, :1] + up[:, None] * o[None, :, 1:]).reshape(-1, 3)
    f = [[i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j]
         for i in range(n if closed else n - 1) for j in range(m)]
    if not closed:
        f += [list(range(m))[::-1], [(n - 1) * m + j for j in range(m)]]
    return v, f


def circle(r, n=10):
    a = np.arange(n) * TAU / n
    return np.c_[np.cos(a), np.sin(a)] * r


def tube(path, r, n=10, closed=False):
    return sweep(path, circle(r, n), closed)


def box(lo, hi):
    (a, b, c), (d, e, g) = lo, hi
    v = np.array([(x, y, z) for x in (a, d) for y in (b, e) for z in (c, g)], float)
    return v, [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]


def lathe(profile, axis_point, axis, n=48):
    """Spin a closed (along, radius) outline about an axis."""
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    e = np.cross(a, [0, 0, 1.0])
    e /= np.linalg.norm(e)
    g = np.cross(a, e)
    ang = np.arange(n) * TAU / n
    pr = np.asarray(profile, float)
    m = len(pr)
    v = [np.asarray(axis_point) + a * u + (e * math.cos(q) + g * math.sin(q)) * r for q in ang for u, r in pr]
    f = [[i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m]
         for i in range(n) for j in range(m)]
    return np.array(v), f


def sprocket(teeth, root, tip, thick, bore, center, axis):
    """A toothed disc with a round bore."""
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    e = np.cross(a, [0, 0, 1.0])
    e /= np.linalg.norm(e)
    g = np.cross(a, e)
    rim = []
    for i in range(teeth):
        for q, r in ((-0.5, root), (-0.27, root), (-0.12, tip), (0.12, tip), (0.27, root)):
            rim.append(((i + q) * TAU / teeth, r))
    n = len(rim)
    v = []
    for u in (-thick / 2, thick / 2):
        v += [center + a * u + (e * math.cos(q) + g * math.sin(q)) * r for q, r in rim]
        v += [center + a * u + (e * math.cos(q) + g * math.sin(q)) * bore for q, r in rim]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [[i, j, 2 * n + j, 2 * n + i], [n + j, n + i, 3 * n + i, 3 * n + j],
              [j, i, n + i, n + j], [2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i]]
    return np.array(v), f


def join(meshes):
    vs, fs, k = [], [], 0
    for v, f in meshes:
        vs.append(np.asarray(v, float))
        fs += [[int(i) + k for i in q] for q in f]
        k += len(v)
    return np.concatenate(vs), fs


def along(path, d):
    """Points at distances d along a polyline."""
    p = np.asarray(path, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return np.stack([np.interp(d, s, p[:, i]) for i in range(3)], -1), s[-1]
