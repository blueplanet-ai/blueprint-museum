"""Tranquility Base: the ground Eagle stands on and what Armstrong and Aldrin set up around it.

Meters. Eagle faces -Y, which was west, so north is -X. Positions follow NASA's map of the site.
"""

import math
import os

import bpy
import numpy as np
from PIL import Image

from materials import TEX, material, picture
from shapes import Mesh, empty, make, polar, spline

COLORS = {
    "Rock": ((116, 112, 106), 0, 0.95, 0, 1),
    "Prism": ((170, 196, 214), 0.6, 0.15, 0, 1),
    "Solar_Blue": ((38, 48, 88), 0.3, 0.25, 0, 1),
}
TILE = 7.0                                                    # meters across one copy of the ground texture
rng = np.random.default_rng(1969)


def textures(size=1024):
    """A tileable patch of moon dust: fine grain, pebbles and small pits, as color and normal maps."""
    r = np.random.default_rng(11)
    f = np.fft.fftfreq(size)[:, None] ** 2 + np.fft.fftfreq(size)[None] ** 2
    f[0, 0] = 1
    def noise(power, low=0.0):
        g = np.fft.fft2(r.normal(size=(size, size))) / f ** (power / 2)
        g[np.sqrt(f) < low] = 0
        g = np.real(np.fft.ifft2(g))
        return (g / g.std()).astype(np.float32)
    h = noise(1.5, 0.006) * 0.55 + noise(0.9, 0.04) * 0.3
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    for _ in range(240):
        cx, cy, q = r.uniform(0, size), r.uniform(0, size), 3 + 22 * r.random() ** 4
        d = np.hypot((x - cx + size / 2) % size - size / 2, (y - cy + size / 2) % size - size / 2) / q
        h += (np.where(d < 1, d * d - 1, 0) * 1.4 + 0.5 * np.exp(-((d - 1.05) / 0.22) ** 2)) * min(q / 7, 2.2)
    for _ in range(420):
        cx, cy, q = r.uniform(0, size), r.uniform(0, size), 1.4 + 4 * r.random() ** 3
        d = np.hypot((x - cx + size / 2) % size - size / 2, (y - cy + size / 2) % size - size / 2) / q
        h += np.sqrt(np.clip(1 - d * d, 0, 1)) * q * 0.8
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    v = np.stack([-gx * 0.9, gy * 0.9, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    Image.fromarray(((v * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(TEX, "moon_normal.jpg"), quality=84)
    c = 118 + 7 * noise(1.2, 0.004) + 5 * noise(0.4) + 4 * np.clip(h, -2, 2)
    Image.fromarray(np.clip(c[..., None] * np.array([1.0, 0.975, 0.94]), 0, 255).astype(np.uint8)).save(os.path.join(TEX, "moon.jpg"), quality=84)


def ground():
    m = Mesh()
    pits = [(rng.uniform(9, 26) if i < 26 else rng.uniform(26, 260), rng.uniform(0, 2 * math.pi), 0) for i in range(120)]
    pits = [(d * math.cos(a), d * math.sin(a), rng.uniform(0.4, 1.6) if i < 26 else rng.uniform(1.5, 11)) for i, (d, a, _) in enumerate(pits)]
    waves = [(rng.uniform(0, 2 * math.pi), rng.uniform(14, 70), rng.uniform(0, 6.3)) for _ in range(9)]
    n = 200
    r = np.concatenate([[0], np.linspace(0.6, 24, 60), np.geomspace(24.6, 330, 70)])
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    R, A = np.meshgrid(r, a, indexing="ij")
    x, y = R * np.cos(A), R * np.sin(A)
    z = np.zeros_like(x)
    for t, w, p in waves:
        z += 0.011 * w * np.sin((x * math.cos(t) + y * math.sin(t)) / w * 2 * math.pi + p)
    z *= np.clip((R - 7) / 30, 0, 1) ** 1.3
    for px, py, q in pits:
        d = np.hypot(x - px, y - py) / q
        z += np.where(d < 1, (d * d - 1) * 0.17 * q, 0) + 0.045 * q * np.exp(-((d - 1.05) / 0.28) ** 2)
    z += 0.018 * rng.normal(size=z.shape) * np.clip(R / 3, 0.2, 1) * (R < 40)
    z -= 0.03 + (R / 330) ** 2 * 6                            # the Moon's close horizon
    v = np.stack([x, y, z], -1).reshape(-1, 3)
    f = [[i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n] for i in range(len(r) - 1) for j in range(n)]
    uv = [[(v[k, 0], v[k, 1]) for k in q] for q in f]
    return m.add(v, f, "Regolith", uv)


def rocks():
    m = Mesh()
    for i in range(150):
        d, a = 5.6 + 40 * rng.random() ** 1.7, rng.uniform(0, 2 * math.pi)
        s = 0.03 + 0.22 * rng.random() ** 4
        k = 14
        p = rng.normal(size=(k, 3))
        p = p / np.linalg.norm(p, axis=1)[:, None] * rng.uniform(0.75, 1.1, (k, 1)) * [s, s * rng.uniform(0.6, 1), s * 0.6]
        m.hull(p + [d * math.cos(a), d * math.sin(a), s * 0.12 - 0.03], "Rock")
    return m


def flag():
    """The flag, held out by a rod along its top. Its pole stood at the origin."""
    m = Mesh()
    m.rod((0, 0, -0.1), (0, 0, 2.15), 0.0125, "Strut", 10)
    m.rod((0, 0, 2.14), (1.27, 0, 2.14), 0.009, "Strut", 8)
    w, h, nx = 1.52 * 0.84, 0.91, 48                          # the rod never opened all the way, which left ripples
    def at(u, v):
        return np.array([0.012 + u * w, 0.035 * math.sin(u * 17 + v * 1.4) * (0.35 + u) + 0.02 * math.sin(u * 7 + 2), 2.13 - v * h - 0.012 * math.sin(u * 9)])
    rows = 26
    v = [at(i / nx, j / rows) for j in range(rows + 1) for i in range(nx + 1)]
    f, mats = [], []
    for j in range(rows):
        for i in range(nx):
            q = j * (nx + 1) + i
            f.append([q, q + nx + 1, q + nx + 2, q + 1])
            mats.append("Flag_Blue" if j < 14 and i < nx * 0.4 else "Flag_Red" if (j // 2) % 2 == 0 else "Flag_White")
    for k in sorted(set(mats)):
        g = [q for q, t in zip(f, mats) if t == k]
        m.add(v, g, k)
        m.add([p + [0, 0.002, 0] for p in v], [q[::-1] for q in g], k)
    for r in range(9):
        for c in range(6 if r % 2 == 0 else 5):
            u, t = 0.4 * (2 * c + 1 + r % 2) / 12, 7 / 13 * (r + 1) / 10
            for s in (-0.002, 0.004):
                p = at(u, t) + [0, s, 0]
                m.box(p, (0.022, 0.001, 0.022), "Flag_White")
    return m


def camera():
    """The television camera on its stand, looking back at Eagle."""
    m = Mesh()
    for a in (0, 120, 240):
        m.rod(polar(a, 0.42, 0), (0, 0, 1.05), 0.012, "Strut", 8)
    m.rod((0, 0, 0.9), (0, 0, 1.42), 0.014, "Strut", 8)
    m.box((0, 0, 1.5), (0.15, 0.28, 0.09), "Panel_Silver")
    m.lathe([(0.03, 0), (0.035, 0.1), (0.001, 0.1)], "Black", 16, center=(0, 0.14, 1.5), axis=(0, 1, 0), closed=False)
    m.tube(spline([(0, -0.14, 1.48), (0.05, -0.3, 0.7), (0.1, -0.2, 0.05), (1.2, 1.0, 0.04), (0.8, 4, 0.05), (3.2, 8, 0.05), (3.7, 11.0, 0.05)], 60), 0.012, "White", 6)
    return m


def reflector():
    """The laser reflector: 100 glass corner cubes, still in use today."""
    m = Mesh()
    t = math.radians(28)
    x, y, n = np.array([1.0, 0, 0]), np.array([0, math.cos(t), math.sin(t)]), np.array([0, -math.sin(t), math.cos(t)])
    c = np.array([0, 0, 0.26])
    m.box(c, (0.46, 0.46, 0.05), "Panel_Silver", [x, y, n])
    for i in range(10):
        for j in range(10):
            q = c + x * (i - 4.5) * 0.043 + y * (j - 4.5) * 0.043 + n * 0.026
            m.lathe([(0.018, 0), (0.018, 0.002), (0.0005, 0.002)], "Prism", 10, center=q, axis=n, closed=False)
    for s in (-1, 1):
        m.rod(c + x * s * 0.2 + y * 0.18, (s * 0.2, 0.3, 0.0), 0.012, "Strut", 8)
        m.rod(c + x * s * 0.2 - y * 0.2, (s * 0.2, -0.25, 0.0), 0.012, "Strut", 8)
    m.box((0, 0, 0.03), (0.62, 0.66, 0.03), "Panel_Silver")
    return m


def seismometer():
    """The moonquake detector, between its two solar panels."""
    m = Mesh()
    m.box((0, 0, 0.1), (0.6, 0.55, 0.04), "Panel_Silver")
    m.lathe([(0.14, 0.12), (0.14, 0.34), (0.1, 0.4), (0.001, 0.41)], "Foil_Silver", 28, closed=False)
    m.box((0.2, -0.16, 0.18), (0.16, 0.16, 0.12), "White")
    for s in (-1, 1):
        u, n = np.array([s * 0.62, 0, 0.78]), np.array([s * 0.78, 0, -0.62])
        c = np.array([s * 0.68, 0, 0.42])
        m.box(c, (0.84, 0.72, 0.03), "White", [u, np.array([0, 1.0, 0]), n])
        for i in range(6):
            for j in range(5):
                m.box(c - n * 0.017 + u * (i - 2.5) * 0.135 + np.array([0, (j - 2) * 0.14, 0]), (0.125, 0.13, 0.003), "Solar_Blue", [u, np.array([0, 1.0, 0]), n])
        m.rod((s * 0.28, 0.2, 0.1), c + [0, 0.2, 0], 0.01, "Strut", 6)
    m.rod((0, 0.2, 0.1), (0, 0.32, 0.85), 0.012, "Strut", 8)
    m.lathe([(0.03, 0), (0.03, 0.3), (0.001, 0.3)], "White", 12, center=(0, 0.32, 0.8), axis=(0, 0.6, 0.8), closed=False)
    return m


def wind_sheet():
    """The foil sheet that caught particles from the Sun and came home with the crew."""
    m = Mesh()
    m.rod((0, 0, -0.1), (0, 0, 1.55), 0.012, "Strut", 8)
    m.box((0.16, 0, 0.8), (0.3, 0.004, 1.4), "Foil_Silver")
    return m


def build(mats):
    if not os.path.exists(os.path.join(TEX, "moon.jpg")):
        textures()
    mats["Regolith"] = material("Regolith", (118, 115, 110), 0, 0.97, 1.0, TILE, image=picture("moon.jpg"), normal=picture("moon_normal.jpg", True))
    make(ground(), "Env_Moon_Ground", mats, smooth=80)
    make(rocks(), "Env_Moon_Rocks", mats, smooth=20)
    for name, mesh, at, turn in (
            ("Env_Moon_Flag", flag(), (-4.4, -7.6, 0), 28), ("Env_Moon_TV_Camera", camera(), (-7.5, -15.5, 0), -24),
            ("Env_Moon_Reflector", reflector(), (15.5, 3.5, 0), 0), ("Env_Moon_Seismometer", seismometer(), (18.5, 0.5, 0), 100),
            ("Env_Moon_Solar_Wind", wind_sheet(), (-6.6, -2.2, 0), 115)):
        e = empty(name.replace("Env_", "Spot_"), at)
        o = make(mesh, name, mats, e, 1.0, smooth=35 if "Flag" not in name else 80)
        e.rotation_euler = (0, 0, math.radians(turn))
