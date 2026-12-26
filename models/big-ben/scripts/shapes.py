"""Geometry helpers for the clock and its tower: gears, moldings, lathes, tubes, plates and boxes.
The round and flat shapes are shared with the Saturn V's shapes.py.

A Mesh collects vertices, faces, a material per face and a UV per face corner. Lengths are in the caller's units.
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
        self.layer = 0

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


    # ------------------------------------------------------------ things on the face of a wall or a frame
    # Seen from the front: u runs right, z up, and d toward the viewer (-Y).

    def lift(self):
        """A hair of extra height, different each time, so pieces that cross never share a surface."""
        self.layer = (self.layer + 1) % 11
        return self.layer * 0.0004

    def slab(self, outline, d0, d1, mat, side=None, back=True):
        """A flat polygon (counter-clockwise seen from the front) with thickness from d0 out to d1."""
        d1 += self.lift()
        p = np.asarray(outline, float)
        k = len(p)
        x, y = p[:, 0], p[:, 1]
        if np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:
            p = p[::-1]
        v = np.concatenate([np.c_[p[:, 0], np.full(k, -d1), p[:, 1]], np.c_[p[:, 0], np.full(k, -d0), p[:, 1]]])
        self.add(v, [list(range(k))], mat)
        self.n -= 2 * k
        self.v.pop()
        f = [[i, k + i, k + (i + 1) % k, (i + 1) % k] for i in range(k)]
        start = len(self.f)
        self.add(v, f, side or mat)
        if back:
            self.f.append([i + self.n - 2 * k for i in range(k, 2 * k)][::-1])
            self.m.append(side or mat)
            self.uv.append([(float(a), float(b)) for a, b in p[::-1]])
        assert start
        return self

    def bar(self, path, w, d0, d1, mat, closed=False):
        """A molding of width w that follows a line on the wall, with mitered corners."""
        d1 += self.lift()
        p = np.asarray(path, float)
        n = len(p)
        fwd = (np.roll(p, -1, 0) - p) if closed else np.vstack([np.diff(p, axis=0), p[-1:] - p[-2:-1]])
        fwd /= np.linalg.norm(fwd, axis=1)[:, None]
        bwd = np.roll(fwd, 1, 0)
        if not closed:
            bwd[0] = fwd[0]
            fwd[-1] = bwd[-1]
        na, nb = np.c_[-bwd[:, 1], bwd[:, 0]], np.c_[-fwd[:, 1], fwd[:, 0]]
        m = na + nb
        m /= np.maximum(np.linalg.norm(m, axis=1), 1e-6)[:, None]
        k = (w / 2 / np.maximum(np.sum(m * na, 1), 0.4))[:, None]
        a, b = p + m * k, p - m * k                          # left and right of the direction of travel
        lift = lambda q, d: np.c_[q[:, 0], np.full(n, -d), q[:, 1]]
        v = np.concatenate([lift(a, d1), lift(b, d1), lift(b, d0), lift(a, d0)])
        f = []
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            for r in range(4):
                s = (r + 1) % 4
                f.append([r * n + i, s * n + i, s * n + j, r * n + j])
        if not closed:
            f += [[0, 3 * n, 2 * n, n], [n - 1, 2 * n - 1, 3 * n - 1, 4 * n - 1]]
        return self.add(v, f, mat)

    def brick(self, u0, u1, z0, z1, d0, d1, mat, corner=False):
        """corner: stop just short of the neighboring side's own face, so the two never share a plane."""
        if corner:
            u0, u1 = max(u0, 0.004 - d1), min(u1, d1 - 0.004)
        return self.box(((u0 + u1) / 2, -(d0 + d1) / 2, (z0 + z1) / 2), (u1 - u0, d1 - d0, z1 - z0), mat)

    # ------------------------------------------------------------ wheels, turning around the Y axis

    def gear(self, teeth, r, y0, y1, rim, tooth, spokes=6, hub=None, rim_depth=None, at=0.0, spoke_w=None, face=None):
        """A toothed wheel around the origin from y0 (front) to y1. `at` (degrees) is where one tooth sits,
        counter-clockwise from +X seen from the front. spokes 0 makes it solid."""
        mod = 2 * r / teeth
        top, root = r + 0.85 * mod, r - 1.05 * mod
        a = np.radians(at + (np.arange(teeth)[:, None] + np.array([-0.27, -0.13, 0.13, 0.27])) * 360 / teeth).ravel()
        rr = np.tile([root, top, top, root], teeth)
        n = len(a)
        hub = hub or r * 0.16
        inner = max(hub, root - (rim_depth or max(0.09 * r, 2.2 * mod))) if spokes else hub * 0.5
        ring = lambda q, y: np.c_[q * np.cos(a), np.full(n, y), q * np.sin(a)]
        mid = root - 0.25 * mod
        v = np.concatenate([ring(rr, y0), ring(rr, y1), ring(np.full(n, mid), y0), ring(np.full(n, mid), y1),
                            ring(np.full(n, inner), y0), ring(np.full(n, inner), y1)])
        f1, f2 = [], []
        for i in range(n):
            j = (i + 1) % n
            f1 += [[i, n + i, n + j, j][::-1], [2 * n + i, 2 * n + j, j, i][::-1], [3 * n + i, 3 * n + j, n + j, n + i]]
        for i in range(0, n, 2):
            j, k = (i + 1) % n, (i + 2) % n
            f2 += [[4 * n + i, 4 * n + j, 4 * n + k, 2 * n + k, 2 * n + j, 2 * n + i][::-1],
                   [5 * n + i, 5 * n + j, 5 * n + k, 3 * n + k, 3 * n + j, 3 * n + i],
                   [4 * n + i, 4 * n + j, 4 * n + k, 5 * n + k, 5 * n + j, 5 * n + i]]
        self.add(v, f1, tooth)
        self.v.pop()
        self.n -= len(v)
        self.add(v, f2, face or rim)
        if spokes:
            ym, half = (y0 + y1) / 2, (y1 - y0) / 2
            w = spoke_w or max(0.07 * r, 0.7)
            for i in range(spokes):
                t = math.radians(at + 360 * i / spokes)
                e, s = np.array([math.cos(t), 0, math.sin(t)]), np.array([-math.sin(t), 0, math.cos(t)])
                rows = [(hub * 0.8, w * 0.75), ((hub + inner) / 2, w * 0.5), (inner + 0.05 * r * 0.4, w * 0.8)]
                self.hull_strip([[e * q + s * k * c + np.array([0, ym + half * h * b, 0]) for c, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                                 for (q, k), h in zip(rows, (0.8, 0.6, 0.8))], rim)
            self.lathe([(hub, y0 - half * 0.3), (hub, y1 + half * 0.3), (0.001, y1 + half * 0.3), (0.001, y0 - half * 0.3)][::-1], rim, 24, axis=(0, 1, 0))
        return self

    def hull_strip(self, rows, mat):
        """Join four-cornered cross-sections, one after another."""
        v = np.asarray(rows, float).reshape(-1, 3)
        f = [[4 * i + j, 4 * i + 4 + j, 4 * i + 4 + (j + 1) % 4, 4 * i + (j + 1) % 4] for i in range(len(rows) - 1) for j in range(4)]
        f += [[0, 1, 2, 3], [4 * len(rows) - 1 - j for j in range(4)]]
        return self.add(v, f, mat)

    def drum(self, r, y0, y1, mat, n=24, center=(0, 0), hole=0.0):
        """A cylinder along Y."""
        h = hole or 0.001
        return self.lathe([(h, y0), (h, y1), (r, y1), (r, y0)], mat, n, (center[0], 0, center[1]), (0, 1, 0))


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
    me.polygons.foreach_set("use_smooth", [True] * len(mesh.f))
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


def arch(u0, u1, z0, spring, rise, n=7):
    """The outline of a pointed arch: up the left side, over the point, and down the right."""
    c, h = (u0 + u1) / 2, (u1 - u0) / 2
    big = (h * h + rise * rise) / (2 * h)                     # the arcs start upright at the springing
    top = math.atan2(rise, big - h)
    t = np.linspace(0, top, n)
    left = np.c_[u0 + big - big * np.cos(t), spring + big * np.sin(t)]
    right = np.c_[2 * c - left[::-1, 0], left[::-1, 1]][1:]
    return np.vstack([[(u0, z0)], left, right, [(u1, z0)]])


def circle(r, n=48, c=(0, 0), a0=0.0, a1=360.0):
    full = abs(a1 - a0) >= 360
    t = np.radians(np.linspace(a0, a1, n, endpoint=not full))
    return np.c_[c[0] + r * np.cos(t), c[1] + r * np.sin(t)]


def words(text, font, height, depth, spacing=1.0):
    """Letters as a Mesh-ready (vertices, faces), standing on z = 0 and centered on u = 0, facing the viewer."""
    cu = bpy.data.curves.new("words", 'FONT')
    if font:
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.body, cu.size, cu.extrude, cu.resolution_u = text, height, depth / 2, 2
    cu.space_character = spacing
    cu.align_x = 'CENTER'
    o = bpy.data.objects.new("words", cu)
    bpy.context.scene.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    v = np.array([p.co for p in me.vertices])
    f = [list(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(cu)
    return np.c_[v[:, 0], -v[:, 2], v[:, 1]], f
