"""Geometry helpers for the Saturn V and Eagle: lathes, corrugated skins, tubes, plates and boxes.

A Mesh collects vertices, faces, a material per face and a UV per face corner. Angles follow the
rocket: 0 faces the camera side (-Y), 90 is to its right (+X). Lengths are in the caller's units.
"""

import math

import bpy
import numpy as np

TAU = 2 * math.pi


def polar(deg, r, z=0.0):
    a = np.radians(deg)
    return np.stack(np.broadcast_arrays(r * np.sin(a), -r * np.cos(a), z), -1)


class Mesh:
    def __init__(self):
        self.v, self.f, self.m, self.uv, self.n = [], [], [], [], 0

    def add(self, v, f, mat, uv=None):
        """uv: one (u, v) list per face, or None to project each face flat (in the mesh's own units)."""
        v = np.asarray(v, float).reshape(-1, 3)
        for k, q in enumerate(f):
            self.f.append([int(i) + self.n for i in q])
            self.m.append(mat)
            if uv is not None:
                self.uv.append(uv[k])
            else:
                p = v[list(q)]
                n = np.abs(np.cross(p[1] - p[0], p[2] - p[0]))
                a = int(np.argmax(n))
                self.uv.append([(float(c[(a + 1) % 3]), float(c[(a + 2) % 3])) for c in p])
        self.v.append(v)
        self.n += len(v)
        return self

    def join(self, other, move=None):
        v = np.concatenate(other.v)
        if move is not None:
            v = move(v)
        self.v.append(v)
        self.f += [[i + self.n for i in q] for q in other.f]
        self.m += other.m
        self.uv += other.uv
        self.n += len(v)
        return self

    # ------------------------------------------------------------ round things

    def rings(self, deg, prof, mat, vmap=None, closed=True, full=True):
        """Loft rings around the Z axis. prof: (r, z) with r a number or one value per angle; closed: join
        the last ring back to the first (a solid shell). vmap(z) gives the texture's v; u is the angle."""
        deg = np.asarray(deg, float)
        n, m = len(deg), len(prof)
        v = np.concatenate([polar(deg, np.broadcast_to(r, n), z) for r, z in prof])
        f, uv = [], []
        run = np.r_[0, np.cumsum([math.hypot(float(np.mean(prof[j + 1][0]) - np.mean(prof[j][0])), prof[j + 1][1] - prof[j][1]) for j in range(m - 1)] + [0])]
        round_ = TAU * float(np.mean([np.mean(r) for r, _ in prof]))
        ang = np.r_[deg, deg[0] + 360]
        for j in range(m if closed else m - 1):
            k = (j + 1) % m
            for i in range(n if full else n - 1):
                e = (i + 1) % n
                f.append([j * n + i, j * n + e, k * n + e, k * n + i])
                if vmap:
                    u0, u1 = ang[i] / 360 + 0.5, ang[i + 1] / 360 + 0.5
                    a, b = vmap(prof[j][1]), vmap(prof[k][1])
                else:
                    u0, u1 = ang[i] / 360 * round_, ang[i + 1] / 360 * round_
                    a, b = run[j], run[j + 1] if k else run[j]
                uv.append([(u0, a), (u1, a), (u1, b), (u0, b)])
        if closed and not full:                       # flat ends of a partial shell
            f += [[j * n for j in range(m)], [j * n + n - 1 for j in range(m)][::-1]]
            uv += [[(0, 0)] * m] * 2
        return self.add(v, f, mat, uv)

    def lathe(self, prof, mat, n=64, center=(0, 0, 0), axis=(0, 0, 1), closed=True, vmap=None, a0=-180.0, a1=180.0):
        """Spin a (radius, along) outline. The outline runs so that outward faces point out: up the outside,
        down the inside."""
        full = abs(a1 - a0) >= 359.9
        deg = np.linspace(a0, a1, n, endpoint=not full)
        t = Mesh().rings(deg, prof, mat, vmap, closed, full)
        return self.join(t, lambda v: place(v, center, axis))

    def disc(self, r, mat, z=0.0, n=32, center=(0, 0, 0), axis=(0, 0, 1), up=True):
        v = polar(np.arange(n) * 360 / n, r, z)
        q = list(range(n))
        return self.add(place(v, center, axis), [q if up else q[::-1]], mat)

    def ball(self, center, r, mat, n=20, squash=1.0):
        t = np.linspace(-math.pi / 2, math.pi / 2, max(6, n // 2))
        prof = [(max(r * math.cos(a), r * 1e-3), r * squash * math.sin(a)) for a in t]
        return self.lathe(prof, mat, n, center, closed=False)

    def tube(self, path, r, mat, n=10, closed=False, caps=True):
        p = np.asarray(path, float)
        t = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        # Carry one side vector along the path so that the tube does not twist
        s = np.cross(t[0], [0, 0, 1.0])
        if np.linalg.norm(s) < 0.2:
            s = np.cross(t[0], [1.0, 0, 0])
        sides = []
        for d in t:
            s = s - d * (s @ d)
            s = s / np.linalg.norm(s)
            sides.append(s)
        sides = np.array(sides)
        ups = np.cross(t, sides)
        r = np.broadcast_to(np.asarray(r, float), len(p))
        a = np.arange(n) * TAU / n
        v = (p[:, None] + (sides[:, None] * np.cos(a)[None, :, None] + ups[:, None] * np.sin(a)[None, :, None]) * r[:, None, None]).reshape(-1, 3)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        k = len(p)
        w = TAU * float(r.mean()) / n
        f, uv = [], []
        for i in range(k if closed else k - 1):
            for j in range(n):
                f.append([i * n + j, ((i + 1) % k) * n + j, ((i + 1) % k) * n + (j + 1) % n, i * n + (j + 1) % n])
                y0, y1 = run[i], run[(i + 1) % k]
                uv.append([(j * w, y0), (j * w, y1), ((j + 1) * w, y1), ((j + 1) * w, y0)])
        if caps and not closed:
            f += [list(range(n)), [(k - 1) * n + j for j in range(n)][::-1]]
            uv += [[(0, 0)] * n] * 2
        return self.add(v, f, mat, uv)

    def rod(self, a, b, r, mat, n=10):
        return self.tube([a, b], r, mat, n)

    def torus(self, center, big, small, mat, n=48, k=12, axis=(0, 0, 1), a0=0, a1=360):
        full = a1 - a0 >= 360
        d = np.linspace(a0, a1, n, endpoint=not full)
        return self.tube(place(polar(d, big), center, axis), small, mat, k, closed=full)

    # ------------------------------------------------------------ flat things

    def box(self, center, size, mat, axes=None, taper=1.0):
        """axes: three unit vectors (rows) for the box's own x, y, z. taper: scale of the top face."""
        s = np.asarray(size, float) / 2
        c = np.array([(x, y, z) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float)
        c[4:, :2] *= taper
        v = c * s
        if axes is not None:
            v = v @ np.asarray(axes, float)
        f = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
        return self.add(v + np.asarray(center, float), f, mat)

    def plate(self, outline, thick, mat, uv=None):
        """A flat polygon with thickness, given its corners counter-clockwise seen from outside."""
        p = np.asarray(outline, float)
        n = np.zeros(3)
        for i in range(len(p)):
            n += np.cross(p[i], p[(i + 1) % len(p)])
        n /= np.linalg.norm(n)
        k = len(p)
        v = np.concatenate([p, p - n * thick])
        f = [list(range(k)), list(range(k, 2 * k))[::-1]]
        f += [[(i + 1) % k, i, k + i, k + (i + 1) % k] for i in range(k)]
        return self.add(v, f, mat)

    def hull(self, points, mat):
        """The convex solid around a set of points."""
        from scipy.spatial import ConvexHull
        p = np.asarray(points, float)
        h = ConvexHull(p)
        c = p.mean(0)
        f = []
        for s in h.simplices:
            a, b, d = p[s]
            f.append(list(s) if np.dot(np.cross(b - a, d - a), a - c) > 0 else list(s[::-1]))
        return self.add(p, f, mat)


def place(v, center=(0, 0, 0), axis=(0, 0, 1)):
    """Turn geometry built along +Z to run along an axis, then move it to a center."""
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    v = np.asarray(v, float)
    if abs(a[2] - 1) > 1e-9:
        if abs(a[2] + 1) < 1e-9:
            v = v * [1, -1, -1]
        else:
            x = np.cross([0, 0, 1.0], a)
            x /= np.linalg.norm(x)
            y = np.cross(a, x)
            v = v @ np.array([x, y, a])
    return v + np.asarray(center, float)


def corrugated(count, base, crest, height, start=0.0):
    """Angles and heights of hat-section ribs: `base` and `crest` are widths as shares of the spacing."""
    step = 360 / count
    d, h = [], []
    for i in range(count):
        c = -180 + start + (i + 0.5) * step
        for o, k in ((-base / 2, 0), (-crest / 2, 1), (crest / 2, 1), (base / 2, 0)):
            d.append(c + o * step)
            h.append(k * height)
    return np.array(d), np.array(h)


def spline(points, n=24):
    """A smooth curve through points (Catmull-Rom)."""
    p = np.asarray(points, float)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    per = max(2, n // (len(p) - 3))
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, per, endpoint=False):
            a, b, c, d = p[i - 1:i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(p[-2])
    return np.array(out)


def dome(r, height, z, n=14, up=True, start=0.0):
    """(radius, z) points of an ellipsoidal tank end from its rim to its pole."""
    t = np.linspace(start, math.pi / 2, n)
    s = 1 if up else -1
    return [(max(r * math.cos(a), 0.02 * r / 10), z + s * height * math.sin(a)) for a in t]


def make(mesh, name, mats, parent=None, scale=1.0, origin=(0, 0, 0), smooth=35.0, collection=None):
    """Build a Blender object. Vertices are scaled, then taken relative to `origin` (world, meters), which
    must be where the parent empty sits. A material's "tile" property is the size of its texture in mesh units."""
    v = np.concatenate(mesh.v) * scale - np.asarray(origin, float)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], mesh.f)
    used = sorted(set(mesh.m))
    for k in used:
        me.materials.append(mats[k])
    slot = {k: i for i, k in enumerate(used)}
    me.polygons.foreach_set("material_index", [slot[k] for k in mesh.m])
    me.polygons.foreach_set("use_smooth", [k != "Foil_Amber" for k in mesh.m])    # creased foil stays sharp
    layer = me.uv_layers.new(name="UVMap")
    size = np.array([mats[k].get("tile", 1.0) for k, q in zip(mesh.m, mesh.uv) for _ in q])
    layer.data.foreach_set("uv", (np.array([c for q in mesh.uv for c in q], float) / size[:, None]).ravel())
    me.validate()
    me.set_sharp_from_angle(angle=math.radians(smooth))
    o = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def empty(name, at=(0, 0, 0), parent=None, size=0.5):
    """An empty at a world position; its parent must be an unturned empty."""
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = size
    bpy.context.scene.collection.objects.link(o)
    base = np.zeros(3)
    if parent is not None:
        o.parent = parent
        base = world(parent)
    o.location = np.asarray(at, float) - base
    return o


def world(o):
    p = np.zeros(3)
    while o is not None:
        p += np.array(o.location)
        o = o.parent
    return p
