"""What the Timeline adds around the spacecraft: the Earth, the Moon as a globe, Columbia's exhaust, the heat of
reentry, and the parachutes, sea and floats of the splashdown. All are "Prop_" objects, shown only in the Timeline.

Meters. The globes are models of convenience: a few hundred meters across and close by, so they fit the scene.
"""

import math
import os

import bpy
import numpy as np
from PIL import Image

from materials import TEX, glow, material, picture
from shapes import Mesh, empty, make, polar

GLOBE = 1000.0                                                # radius of both globes as built
CHUTE = 12.7                                                  # radius of a main parachute: 83.5 ft across
RISER = 34.0                                                  # from Columbia's nose to the parachute's rim


def noise(w, h, octaves, seed):
    """Smooth noise on a globe's map: it wraps left to right and calms down toward the poles."""
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    for o in range(octaves):
        n = 5 * 2 ** o
        g = r.normal(size=(n // 2 + 1, n)).astype(np.float32)
        g = np.concatenate([g[:, -2:], g, g[:, :2]], 1)
        k = w / n
        im = Image.fromarray(g).resize((round((n + 4) * k), h), Image.BICUBIC)
        out += np.asarray(im)[:, round(2 * k):round(2 * k) + w] * 0.62 ** o
    return out / out.std()


def earth_map():
    """NASA's Blue Marble, with painted clouds over it."""
    sea = Image.open(os.path.join(TEX, "earth_nasa.jpg")).convert("RGB")
    c = np.asarray(sea, np.float32) / 255
    w, h = sea.size
    warp = noise(w, h, 5, 2)
    n = noise(w, h, 9, 5)
    y, x = np.mgrid[0:h, 0:w]
    n = n[np.clip(y + warp * h / 64, 0, h - 1).astype(int), ((x + warp * w / 45) % w).astype(int)]
    lat = np.abs(y / h - 0.5) * 180
    wet = 0.25 + 0.55 * np.exp(-(lat / 9) ** 2) + 0.75 * np.exp(-((lat - 52) / 17) ** 2) - 0.35 * np.exp(-((lat - 24) / 9) ** 2)
    a = np.clip((n - 0.95 + wet) * 0.62, 0, 0.93)[..., None]
    c = np.clip(1.3 * c ** 0.82, 0, 1) * (1 - a) + a * np.array([0.95, 0.96, 0.98])
    Image.fromarray((c * 255).astype(np.uint8)).save(os.path.join(TEX, "earth.jpg"), quality=84)


def moon_map():
    """NASA's Moon map, enlarged, with small painted craters: close to the ground the map alone is a blur."""
    im = Image.open(os.path.join(TEX, "moon_nasa.jpg")).convert("RGB").resize((4096, 2048), Image.BICUBIC)
    c = np.asarray(im, np.float32) / 255
    h, w = c.shape[:2]
    g = 1 + 0.035 * noise(w, h, 9, 11)
    rng = np.random.default_rng(12)
    for _ in range(9000):
        lat, q = math.asin(rng.uniform(-0.96, 0.96)), 2.2 * rng.pareto(1.9) + 2.2
        if q > 22:
            continue
        cy, cx, wide = int((0.5 - lat / math.pi) * h), rng.integers(w), 1 / math.cos(lat)
        n, k = int(q * 1.6) + 1, int(q * 1.6 * wide) + 1
        y, x = np.mgrid[-n:n + 1, -k:k + 1]
        d = np.hypot(y, x / wide) / q
        lit = (x / wide * 0.8 + y * 0.6) / q                  # sunlit on the far wall, dark on the near one
        dent = np.where(d < 1, 0.17 * lit * d, 0) + 0.12 * np.exp(-((d - 1.08) / 0.13) ** 2)
        ys = np.clip(cy + y[:, 0], 0, h - 1)
        g[np.ix_(ys, (cx + x[0]) % w)] += dent * rng.uniform(0.4, 1)
    Image.fromarray((np.clip(c * g[..., None], 0, 1) * 255).astype(np.uint8)).save(os.path.join(TEX, "moon_globe.jpg"), quality=84)


def sea_map():
    """A normal map of small waves that repeats."""
    n = 512
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n, 1 / n), np.fft.fftfreq(n, 1 / n)))
    z = np.fft.fft2(np.random.default_rng(3).normal(size=(n, n))) * np.exp(-(f / 45) ** 2) / np.maximum(f, 3) ** 1.5 * (f > 0)
    z = np.fft.ifft2(z).real
    dx, dy = (np.roll(z, -1, a) - np.roll(z, 1, a) for a in (1, 0))
    k = 0.28 / dx.std()
    v = np.stack([-dx * k, dy * k, np.ones_like(z)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    Image.fromarray(((v * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(TEX, "sea_normal.jpg"), quality=88)


def globe(mat, west=False, middle=0):
    """A sphere with north along +Y, so that turning it about Y carries the ground past a craft flying along X.
    That craft flies east, or west as Apollo did around the Moon. `middle` is the longitude on top."""
    m, nu, nv = Mesh(), 160, 80
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
    lon, lat = (u - 0.5) * 2 * math.pi, (v - 0.5) * math.pi
    p = np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1).reshape(-1, 3)
    if west:
        p = p * [-1, -1, 1]
    uv = np.stack([u + middle / 360, v], -1).reshape(-1, 2)
    f = [[j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i] for j in range(nv) for i in range(nu)]
    return m.add(p * GLOBE, f, mat, [[tuple(uv[k]) for k in q] for q in f])


def parachute():
    """One main parachute above the origin, with its lines meeting there."""
    m, gores = Mesh(), 48
    t = np.linspace(0.06, 1, 13)
    prof = [(CHUTE * math.sin(a * math.pi / 2 * 1.04), RISER + CHUTE * 0.72 * math.cos(a * math.pi / 2 * 1.04)) for a in t]
    a = np.radians(np.arange(gores) * 360 / gores)
    puff = 1 + 0.012 * np.where(np.arange(gores) % 2, 1, -1)
    v = np.array([[r * q * math.cos(b), r * q * math.sin(b), z] for r, z in prof for q, b in zip(puff, a)])
    for color, first in (("Chute_Orange", 0), ("Chute_White", 1)):                 # stripes run from the crown to the rim
        m.add(v, [[j * gores + k, (j + 1) * gores + k, (j + 1) * gores + (k + 1) % gores, j * gores + (k + 1) % gores]
                  for j in range(len(prof) - 1) if j != 3 for k in range(first, gores, 2)], color)
    m.add(v, [[3 * gores + k, 4 * gores + k, 4 * gores + (k + 1) % gores, 3 * gores + (k + 1) % gores] for k in range(gores)], "Chute_Ring")
    r, z = prof[-1]
    for k in range(24):
        m.rod((0, 0, 3), polar(k * 15, r, z), 0.035, "Chute_White", 4)
    m.rod((0, 0, 0), (0, 0, 3), 0.06, "Chute_White", 6)
    return m


def sea():
    m = Mesh()
    r = np.concatenate([[0], np.linspace(1, 40, 46), np.geomspace(41.5, 2600, 60)])
    n = 128
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    R, A = np.meshgrid(r, a, indexing="ij")
    x, y = R * np.cos(A), R * np.sin(A)
    rng = np.random.default_rng(7)
    z = np.zeros_like(x)
    for _ in range(14):                                       # waves of up to three feet, as on the day
        t, w = rng.normal(0.5, 0.5), rng.uniform(3.5, 22)
        z += 0.007 * w * np.sin((x * math.cos(t) + y * math.sin(t)) / w * 2 * math.pi + rng.uniform(0, 6))
    z *= np.clip(1.3 - R / 200, 0.1, 1)
    f = [[i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n] for i in range(len(r) - 1) for j in range(n)]
    return m.add(np.stack([x, y, z], -1).reshape(-1, 3), f, "Sea")


def splash():
    """A burst of spray, one meter across: the animation scales it."""
    m = Mesh()
    rng = np.random.default_rng(4)
    for _ in range(700):
        t = rng.beta(1.0, 2.6)                                # how far up its arc a drop is
        a, r = rng.uniform(0, 360), 0.3 + 0.42 * t + rng.normal(0, 0.05)
        m.ball(polar(a, r, 0.95 * t * rng.uniform(0.7, 1.05)), rng.uniform(0.006, 0.034) * (1.25 - t), "Foam", 6)
    return m


COLLAR = 0.72                                                 # its height above the heat shield's lowest point


def collar():
    """The inflated ring that divers put around Columbia. The Smithsonian has it: 28 inches wide when flat, so about
    18 inches thick when full. Its stripe, straps and flaps follow NASA photos S69-21698 and S69-21783."""
    m = Mesh()
    big, small = 2.16, 0.228
    m.torus((0, 0, 0), big, small, "Collar_Orange", 96, 18)
    band = lambda a0, a1, k: [(big + small * k * math.cos(math.radians(a)), small * k * math.sin(math.radians(a))) for a in np.linspace(a0, a1, 6)]
    m.lathe(band(8, 34, 1.012), "Collar_Green", 96, closed=False)
    for k in range(9):
        d = 40 * k + 12
        for w, lift, mat in ((1.5, 0.005, "Chute_White"), (1.0, 0.009, "Collar_Strap")):    # black straps with white edges
            m.torus((0, 0, 0), big, small + lift, mat, 4, 24, a0=d - w, a1=d + w)
        a, b, tip = polar(d + 13, 2.06, 0.18), polar(d + 27, 2.06, 0.18), polar(d + 20, 1.485, 0.56)    # flaps tied up the cone
        out = polar(d + 20, 0.02, 0.012)
        m.add([a, b, tip, a - out, b - out, tip - out], [[0, 1, 2], [5, 4, 3], [0, 3, 4, 1], [1, 4, 5, 2], [2, 5, 3, 0]], "Collar_Orange")
    m.torus((0, 0, 0.53), 1.5, 0.014, "Rope", 72, 6)        # the rope through their tips
    return m


def heat():
    """Glowing air around Columbia, which flies blunt end first toward -Z: shells that trail off behind."""
    m = Mesh()
    for k, mat, tail in ((1.0, "Heat_Outer", 20), (0.95, "Heat_Outer", 16), (0.9, "Heat_Mid", 12), (0.86, "Heat_Mid", 8.5), (0.83, "Heat_Core", 5.5)):
        t = np.linspace(0, 1, 34)
        front = np.sqrt(np.clip(t / 0.10, 0, 1) * (2 - np.clip(t / 0.10, 0, 1)))
        r = 2.55 * k * front * np.cos(np.clip((t - 0.1) / 0.9, 0, 1) * math.pi / 2) ** 0.8
        z = -0.85 * k + (tail + 0.85) * t ** 1.5
        m.lathe([(max(a, 0.01), b) for a, b in zip(r, z)], mat, 48, closed=False)
    for k in (1.0, 1.05):                                     # brightest just ahead of the shield
        m.lathe([(2.35 * k * math.sin(a), 0.75 - 1.5 * k * math.cos(a)) for a in np.linspace(0.02, 1.75, 16)], "Heat_Front", 48, closed=False)
    return m


def build(mats, flame):
    for file, paint in (("earth.jpg", earth_map), ("moon_globe.jpg", moon_map), ("sea_normal.jpg", sea_map)):
        if not os.path.exists(os.path.join(TEX, file)):
            paint()
    mats["Earth"] = material("Earth", (255, 255, 255), 0, 0.8, image=picture("earth.jpg"))
    mats["Moon_Globe"] = material("Moon_Globe", (255, 255, 255), 0, 1.0, image=picture("moon_globe.jpg"))
    for n, c, r in (("Chute_Orange", (232, 96, 34), 0.8), ("Chute_Ring", (84, 110, 104), 0.8), ("Chute_White", (240, 238, 230), 0.8),
                    ("Foam", (244, 248, 250), 0.7), ("Collar_Orange", (236, 92, 40), 0.55), ("Collar_Green", (22, 104, 84), 0.6),
                    ("Collar_Strap", (24, 24, 26), 0.8), ("Rope", (206, 192, 160), 0.9), ("Float_Bag", (226, 222, 206), 0.6)):
        mats[n] = material(n, c, 0, r)
    for n, c, k, a in (("Heat_Outer", (255, 90, 36), 1.0, 0.09), ("Heat_Mid", (255, 140, 70), 1.3, 0.1), ("Heat_Front", (255, 196, 150), 2.4, 0.22), ("Heat_Core", (255, 214, 190), 1.8, 0.12)):
        mats[n] = glow(n, c, k, a)
    mats["Sea"] = material("Sea", (14, 50, 80), 0, 0.2, bump=1.0, tile=9, normal=picture("sea_normal.jpg", True))
    for n, g in (("Prop_Earth", globe("Earth", middle=-78)), ("Prop_Moon", globe("Moon_Globe", west=True))):
        o = make(g, n, mats, None, 1.0, smooth=180)
        o.location = (0, 0, -GLOBE)
    make(sea(), "Prop_Sea", mats, None, 1.0, smooth=180)
    make(splash(), "Prop_Splash", mats, None, 1.0, smooth=60)
    o = make(flame, "Prop_Flame_Columbia", mats, bpy.data.objects["Gimbal_SPS"], 0.0254)
    o.location = (0, 0, -2.6)
    cabin = bpy.data.objects["Fly_Cabin"]
    make(heat(), "Prop_Heat", mats, cabin, 1.0, smooth=80)
    first = None
    for k in range(3):
        g = empty(f"Prop_Parachute_{k + 1}", (0, 0, 0), cabin)
        g.location = (0, 0, 3.05)
        if first is None:
            first = make(parachute(), "Prop_Canopy_1", mats, g, 1.0, smooth=60)
        else:
            o = first.copy()
            o.name = f"Prop_Canopy_{k + 1}"
            bpy.context.scene.collection.objects.link(o)
            o.parent = g
    for k in range(3):                                        # the floats that turned Columbia upright
        g = empty(f"Prop_Float_{k + 1}", (0, 0, 0), cabin)
        g.location = polar(60 + 120 * k, 0.62, 2.55)
        b = Mesh().ball(polar(60 + 120 * k, 0.45, 0.35), 0.62, "Float_Bag", 24)
        make(b, f"Prop_Bag_{k + 1}", mats, g, 1.0, smooth=180)
    make(collar(), "Prop_Collar", mats, cabin, 1.0, smooth=50).location = (0, 0, COLLAR)
