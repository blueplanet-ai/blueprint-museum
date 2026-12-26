"""Launch Pad 39A for the liftoff step of the Timeline: the concrete hardstand, the flame trench with its
deflector, the marsh and the Atlantic around it, and the fire and smoke that come out of the trench.

Sizes are NASA's (SP-4204, appendix B): the trench is 13 m deep, 18 m wide and 137 m long, the deflector 12 m high,
15 m wide and 23 m long, and the platform stands on pedestals 7 m high. The hardstand is "roughly octagonal"; its
outline and slopes are judged from photographs. The red tower is left out, as on the platform.

Meters, in the pad's own directions: +X runs south along the trench, +Y east to the ocean, Z is up from the top of
the hardstand. "Prop_Site" turns all of it to face the platform.
"""

import math
import os

import bpy
import numpy as np
from mathutils import Vector, noise
from PIL import Image

import space
from materials import TEX, material, picture
from shapes import Mesh, empty, make

DEPTH = 13.0                                                  # of the trench; the land lies this far below the pad
WIDE = 9.0                                                    # half of the trench's width
SOUTH, NORTH = 69.0, -68.0                                    # its ends at the top of the pad
SLOPE = 27.0                                                  # how far the pad's sides run out
PUFFS = 3                                                     # shapes of smoke


def concrete_map():
    """Slabs about 6 m across, stained and streaked. It repeats every 24 m."""
    n = 1024
    g = 0.88 + 0.018 * space.noise(n, n, 7, 21) + 0.018 * space.noise(n, n, 3, 22)
    rng = np.random.default_rng(8)
    s = n // 4
    for i in range(4):
        for j in range(4):
            g[i * s:(i + 1) * s, j * s:(j + 1) * s] *= rng.uniform(0.96, 1.03)
    for k in range(0, n, s):
        g[k:k + 3] *= 0.72
        g[:, k:k + 3] *= 0.72
    c = np.clip(g, 0, 1)[..., None] * np.array([196, 188, 172])
    Image.fromarray(c.astype(np.uint8)).save(os.path.join(TEX, "concrete.jpg"), quality=86)


LAND = 3000.0                                                 # half of the land's width


def land_map():
    """Merritt Island from above: scrub, ponds and sand, the beach and the ocean to the east (the top of the map)."""
    n = 2048
    y, x = np.mgrid[0:n, 0:n]
    e, s = (0.5 - y / n) * 2 * LAND, (x / n - 0.5) * 2 * LAND  # meters east and south of the rocket
    a, b, fine = space.noise(n, n, 6, 31), space.noise(n, n, 8, 32), space.noise(n, n, 9, 33)
    c = np.array([92, 98, 58.0]) + (np.array([58, 74, 44]) - np.array([92, 98, 58.0])) * np.clip(0.5 + 0.5 * b, 0, 1)[..., None]
    mix = lambda c, k, w: c + (np.array(k, float) - c) * np.clip(w, 0, 1)[..., None]
    c = mix(c, (176, 164, 132), (fine + a * 0.6 - 1.25) * 1.4)                     # bare sand
    near = np.hypot(e / 1.0, s / 1.35)
    c = mix(c, (150, 142, 116), (185 + 14 * fine - near) / 22)                     # cleared ground around the pad
    c = mix(c, (44, 66, 78), (a * 0.9 + b * 0.25 - 0.95) * 9 * (near > 260))       # ponds
    shore = e + 26 * a + 8 * b - 760
    c = mix(c, (214, 202, 172), 1 - np.abs(shore + 22) / 34)                       # beach
    c = mix(c, (38, 78, 98), shore / 10)
    c = mix(c, (228, 234, 234), (1 - np.abs(shore - 14 - 5 * fine) / 7) * 0.8)     # surf
    for y0 in (-13.5, 13.5):                                                        # the crawlerway's two lanes
        c = mix(c, (186, 176, 150), ((s > 60) & (np.abs(e - y0) < 7)) * 0.95)
    c *= (1 + 0.07 * fine)[..., None]
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "land.jpg"), quality=85)


def hardstand():
    m = Mesh()
    top = [(SOUTH, WIDE), (SOUTH, 34), (44, 52), (-46, 52), (NORTH, 34), (NORTH, WIDE)]
    n = len(top)
    for side in (1, -1):
        out = []
        for i, (x, y) in enumerate(top):                      # the foot of the slope, pushed out square to each side
            if i in (0, n - 1):
                out.append((x + math.copysign(SLOPE, x), y))
                continue
            p, q, r = (np.array(top[j], float) for j in (i - 1, i, i + 1))
            u, v = (q - p) / np.linalg.norm(q - p), (r - q) / np.linalg.norm(r - q)
            nu, nv = np.array([u[1], -u[0]]), np.array([v[1], -v[0]])
            nu, nv = (k if k @ q > 0 else -k for k in (nu, nv))
            out.append(tuple(q + SLOPE * (nu + nv) / (1 + nu @ nv)))
        v = [(x, y * side, 0) for x, y in top] + [(x, y * side, -DEPTH) for x, y in out]
        flip = lambda q: q if side > 0 else q[::-1]
        f = [flip(list(range(n)))]
        f += [flip([i, i + n, i + 1 + n, i + 1]) for i in range(n - 1)]
        m.add(v, f, "Concrete")
        m.add([v[0], v[n - 1], v[2 * n - 1], v[n]], [flip([0, 1, 2, 3])], "Trench_Brick")                # the trench's wall
        for x in (SOUTH, NORTH):                              # curbs along its edge
            m.box((x / 2, side * (WIDE + 0.4), 0.3), (abs(x), 0.8, 0.6), "Concrete")
    a, b = SOUTH + SLOPE + 4, NORTH - SLOPE - 4
    m.add([(b, -WIDE, 0.06 - DEPTH), (a, -WIDE, 0.06 - DEPTH), (a, WIDE, 0.06 - DEPTH), (b, WIDE, 0.06 - DEPTH)], [[0, 1, 2, 3]], "Trench_Brick")
    # The deflector: an upside-down V under the engines that turns the fire both ways
    w, h = 7.5, 12 - DEPTH
    prof = [(-11.5, -DEPTH), (-6.5, -DEPTH + 2.6), (-2.6, -DEPTH + 7.2), (0, h), (2.6, -DEPTH + 7.2), (6.5, -DEPTH + 2.6), (11.5, -DEPTH)]
    k = len(prof)
    v = [(x, y, z) for y in (-w, w) for x, z in prof]
    m.add(v, [[i, i + 1, i + 1 + k, i + k] for i in range(k - 1)] + [list(range(k))[::-1], list(range(k, 2 * k))], "Trench_Brick")
    # The ramp to the crawlerway climbs one meter in twenty
    run = DEPTH / 0.05
    for side in (1, -1):
        y0, y1, s = WIDE, 27, 16
        v = [(SOUTH, y0, 0), (SOUTH, y1, 0), (SOUTH + run, y1, -DEPTH), (SOUTH + run, y0, -DEPTH), (SOUTH, y1 + s, -DEPTH), (SOUTH, y0, -DEPTH)]
        v = [(x, y * side, z - 0.03) for x, y, z in v]
        flip = lambda q: q if side > 0 else q[::-1]
        m.add(v, [flip([0, 3, 2, 1]), flip([1, 2, 4]), flip([0, 5, 3])], "Concrete")
    return m


def surroundings():
    m = Mesh()
    v = [(-LAND, -LAND, 0), (LAND, -LAND, 0), (LAND, LAND, 0), (-LAND, LAND, 0)]
    m.add([(x, y, -DEPTH) for x, y, _ in v], [[0, 1, 2, 3]], "Land", [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    for x, y in ((58, -40), (-20, -56), (-62, -36), (58, 40), (-20, 56), (-62, 36)):     # floodlight masts
        m.tube([(x, y, -3 if abs(y) > 50 else 0), (x, y, 27)], [0.32, 0.16], "Mast_Gray", 8)
        m.box((x, y, 27.6), (3.2, 0.7, 1.6), "Mast_Gray")
    m.ball((-190, 175, 0), 10.5, "White", 40)                 # the liquid oxygen tank
    for k in range(8):
        a = math.tau * k / 8
        p = (-190 + 8.5 * math.cos(a), 175 + 8.5 * math.sin(a))
        m.tube([(*p, -DEPTH), (*p, -5)], 0.4, "Mast_Gray", 8)
    return m


def puff(seed):
    """A billow of smoke, one meter across before the animation grows it."""
    import bmesh
    b = bmesh.new()
    bmesh.ops.create_icosphere(b, subdivisions=5, radius=1.0)
    off = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
    lump = lambda p, k: 1 - min(1.2, noise.voronoi(p * k + off * k)[0][0])
    p = [v.co.copy() for v in b.verts]
    d = [0.56 + 0.42 * lump(q, 1.25) + 0.20 * lump(q, 2.9) + 0.085 * lump(q, 6.5) for q in p]
    v = np.array([q * k for q, k in zip(p, d)]) * 0.5
    f = [[w.index for w in q.verts] for q in b.faces]
    b.free()
    return Mesh().add(v, f, "Smoke", [[(0, 0), (1, 0), (0, 1)]] * len(f))


def plan():
    """Every cloud: (shape, frame it appears, path from start to end, size at the end, warm)."""
    rng = np.random.default_rng(17)
    out = []
    for way, gate in ((1, SOUTH + 16), (-1, NORTH - 16)):
        for i in range(11):
            t = i / 10
            far = rng.uniform(40, 175) * (1 - 0.35 * t)
            side = rng.uniform(-1, 1) * (18 + far * 0.36)
            size = rng.uniform(44, 74) * (0.8 + 0.35 * far / 175)
            out.append((i % PUFFS, 6 + round(3.2 * i), (gate * 0.93, rng.uniform(-4, 4), -9),
                        (gate + way * far, side, size * 0.30 - DEPTH + rng.uniform(0, 34) * (far > 60)), size, i % 3 == 1))
    for i in range(8):                                        # steam from the water that cools the platform
        a = math.tau * (i + 0.5) / 8
        size, out_to = rng.uniform(20, 38), rng.uniform(30, 46)
        out.append((i % PUFFS, 9 + 2 * i, (6 * math.cos(a), 8 * math.sin(a), 2), (out_to * math.cos(a) - 6, out_to * math.sin(a), 5), size, False))
    return out


def build(mats, flame):
    for file, paint in (("concrete.jpg", concrete_map), ("land.jpg", land_map)):
        if not os.path.exists(os.path.join(TEX, file)):
            paint()
    mats["Concrete"] = material("Concrete", (255, 255, 255), 0, 0.95, image=picture("concrete.jpg"), tile=24)
    mats["Land"] = material("Land", (255, 255, 255), 0, 1.0, image=picture("land.jpg"))
    mats["Trench_Brick"] = material("Trench_Brick", (92, 78, 66), 0, 0.95)
    mats["Mast_Gray"] = material("Mast_Gray", (128, 130, 130), 0.3, 0.6)
    for n, c, glow in (("Smoke", (240, 233, 220), 0.0), ("Smoke_Warm", (247, 214, 160), 0.16)):
        mats[n] = material(n, c, 0, 1.0)
        p = mats[n].node_tree.nodes["Principled BSDF"]
        p.inputs["Specular IOR Level"].default_value = 0
        p.inputs["Emission Color"].default_value = (1.0, 0.52, 0.2, 1)
        p.inputs["Emission Strength"].default_value = glow
    site = empty("Prop_Site", (0, 0, 0), None, 5)
    make(hardstand(), "Prop_Pad", mats, site, 1.0, smooth=20)
    make(surroundings(), "Prop_Land", mats, site, 1.0)
    first = None
    for way, name in ((1, "South"), (-1, "North")):           # fire along the trench
        o = make(flame, f"Prop_Fire_{name}", mats, site, 0.0254) if first is None else first.copy()
        if first:
            o.name = f"Prop_Fire_{name}"
            bpy.context.scene.collection.objects.link(o)
        first = first or o
        o.location = (way * 5, 0, 1.0 - DEPTH + 5.5)
        o.rotation_euler = (0, -way * math.pi / 2, 0)
    shapes = {}
    for i, (k, _, _, _, _, warm) in enumerate(plan()):
        if (k, warm) not in shapes:
            q = puff(k)
            q.m = ["Smoke_Warm" if warm else "Smoke"] * len(q.m)
            o = shapes[k, warm] = make(q, f"Prop_Smoke_{i + 1:02d}", mats, site, 1.0, smooth=180)
        else:
            o = shapes[k, warm].copy()
            o.name = f"Prop_Smoke_{i + 1:02d}"
            bpy.context.scene.collection.objects.link(o)
            o.parent = site
        o.rotation_euler = (0, 0, i * 2.4)
    site.rotation_euler = (0, 0, math.radians(22.5))
