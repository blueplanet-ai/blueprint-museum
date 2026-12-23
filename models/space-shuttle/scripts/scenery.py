"""
The Timeline's scenery: launch smoke, the space station and the Earth below the orbit phases.

    python scripts/scenery.py         (with the `bpy` module), or
    blender -b space_shuttle.blend --python-exit-code 1 -P scripts/scenery.py

build_model.py puts simple stand-ins in place. This script, run after texture.py, swaps in the
detailed shapes and keeps each object's name, parent and motion. Safe to rerun.
"""

import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

MODEL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(MODEL_DIR, "space_shuttle.blend")
TEX_DIR = os.path.join(MODEL_DIR, "textures")


def material(name, rgb, rough=0.7, metal=0.0, vcol=False, image=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()
    bsdf = tree.nodes.new('ShaderNodeBsdfPrincipled')
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    tree.links.new(bsdf.outputs[0], out.inputs['Surface'])
    bsdf.inputs['Base Color'].default_value = (*[(c / 255) ** 2.2 for c in rgb], 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if vcol:
        n = tree.nodes.new('ShaderNodeVertexColor')
        n.layer_name = "Color"
        tree.links.new(n.outputs['Color'], bsdf.inputs['Base Color'])
    if image:
        n = tree.nodes.new('ShaderNodeTexImage')
        n.image = image
        tree.links.new(n.outputs['Color'], bsdf.inputs['Base Color'])
    return m


def swap(name, mesh, mats):
    obj = bpy.data.objects[name]
    old = obj.data
    for m in mats:
        mesh.materials.append(m)
    obj.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)
    mesh.name = name
    print(f"{name}: {len(mesh.polygons)} faces")


# ---------------------------------------------------------------- launch smoke

def smoke():
    """Two banks of billowing cloud rolling out of the flame trench, bright on top and dusty below."""
    import bmesh
    rnd = random.Random(11)
    puffs = []
    for k in range(64):
        side = 1 if k % 2 else -1
        along = rnd.random() ** 0.8
        d = 6 + 42 * along
        spread = 4 + 11 * along
        r = (3.2 + 4.6 * along) * rnd.uniform(0.7, 1.25)
        lift = r * rnd.uniform(0.35, 0.8) + rnd.random() ** 2 * 9 * (0.4 + along)
        puffs.append((Vector((side * d, rnd.uniform(-1, 1) * spread, lift)), r))
    for k in range(14):  # low cloud that closes the gap around the platform's foot
        a = 2 * math.pi * k / 14
        puffs.append((Vector((15 * math.cos(a), 21 * math.sin(a), rnd.uniform(1.0, 3.0))), rnd.uniform(4.5, 6.5)))
    bm = bmesh.new()
    layer = bm.verts.layers.float_color.new("Color")
    top, low = np.array((0.80, 0.79, 0.77)), np.array((0.34, 0.29, 0.24))
    for c, r in puffs:
        made = bmesh.ops.create_icosphere(bm, subdivisions=4 if r > 6.8 else 3, radius=1.0)["verts"]
        seed = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))
        for v in made:
            n = v.co.normalized()
            # Rounded lobes with creases between them, at three sizes, like a cauliflower cloud
            bump = sum(a * (1 - 2 * abs(noise.noise(n * f + seed * (i + 1)))) for i, (f, a) in enumerate(((1.7, 0.26), (3.6, 0.13), (7.5, 0.055))))
            p = c + n * r * (0.82 + bump)
            p.z = max(p.z, -0.05)
            v.co = p
            t = min(1.0, max(0.0, (p.z + n.z * 4 + 1) / 14)) * min(1.0, max(0.55, 0.85 + bump))
            v[layer] = (*(low + (top - low) * t), 1.0)
    # drop what the ground hides
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if max(v.co.z for v in f.verts) <= 0.0], context='FACES')
    mesh = bpy.data.meshes.new("smoke")
    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()
    swap("Prop_Launch_Smoke", mesh, [material("Smoke", (205, 200, 192), 1.0, vcol=True)])


# ---------------------------------------------------------------- the space station

class Kit:
    """Collects simple solids into one mesh."""

    def __init__(self):
        self.v, self.f, self.m, self.s = [], [], [], []

    def add(self, verts, faces, mat, smooth=False):
        base = len(self.v)
        self.v += [tuple(p) for p in verts]
        self.f += [tuple(base + i for i in f) for f in faces]
        self.m += [mat] * len(faces)
        self.s += [smooth] * len(faces)

    def box(self, center, size, mat, turn=None):
        c = Vector(center)
        pts = []
        for x in (-.5, .5):
            for y in (-.5, .5):
                for z in (-.5, .5):
                    p = Vector((x * size[0], y * size[1], z * size[2]))
                    pts.append(c + (turn @ p if turn else p))
        self.add(pts, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat)

    def tube(self, start, axis, profile, mat, segments=28):
        """A turned shape: profile is (distance along the axis, radius)."""
        axis = Vector(axis).normalized()
        e1 = axis.orthogonal().normalized()
        e2 = axis.cross(e1)
        rings = [[Vector(start) + axis * d + r * (math.cos(a) * e1 + math.sin(a) * e2)
                  for a in (2 * math.pi * k / segments for k in range(segments))] for d, r in profile]
        faces = []
        for i in range(len(rings) - 1):
            for k in range(segments):
                j = (k + 1) % segments
                faces.append((i * segments + k, i * segments + j, (i + 1) * segments + j, (i + 1) * segments + k))
        self.add([p for ring in rings for p in ring], faces, mat, True)
        last = (len(rings) - 1) * segments
        self.add(rings[0], [tuple(reversed(range(segments)))], mat)
        self.add(rings[-1], [tuple(range(segments))], mat)
        return last

    def module(self, start, axis, length, radius, mat=0):
        """A pressurized module: tapered ends, docking rings, and seams between its shield panels."""
        t = min(0.55, length * 0.12)
        self.tube(start, axis, [(0, radius * 0.55), (0.12, radius * 0.55), (0.12, radius * 0.62), (t, radius), (length - t, radius),
                                (length - 0.12, radius * 0.62), (length - 0.12, radius * 0.55), (length, radius * 0.55)], mat)
        n = max(2, round((length - 2 * t) / 1.5))
        for k in range(n + 1):
            d = t + (length - 2 * t) * k / n
            self.tube(Vector(start) + Vector(axis).normalized() * (d - 0.035), axis, [(0, radius + 0.03), (0.07, radius + 0.03)], 1)


def station():
    """The International Space Station as Discovery left it in 2011, to scale, in the docked
    shuttle's frame: the shuttle sits on the forward port with its nose to the zenith, so here
    +Z is aft along the line of modules, +X is up (zenith) and +Y is port."""
    WHITE, GREY, GOLD, DARK = 0, 1, 2, 3
    k = Kit()
    z = Vector((0, 0, 1))
    # Forward to aft: docking adapter, Harmony, Destiny, Unity, adapter, Zarya, Zvezda
    k.tube((0, 0, 0), z, [(0.0, 0.70), (0.25, 0.72), (0.4, 0.80), (1.5, 1.25), (2.2, 1.30)], DARK)
    k.module((0, 0, 2.2), z, 7.2, 2.2)
    k.module((0, 0, 9.4), z, 8.5, 2.2)
    k.module((0, 0, 17.9), z, 5.5, 2.25)
    k.tube((0, 0, 23.4), z, [(0.0, 1.25), (1.0, 1.0), (1.9, 0.75)], DARK)
    k.module((0, 0, 25.3), z, 12.6, 2.05)
    k.module((0, 0, 37.9), z, 7.8, 2.05)
    k.module((0, 0, 45.7), z, 5.3, 1.45)
    # Columbus to starboard and Kibo to port of Harmony, with Kibo's storage module and porch
    k.module((0, -2.2, 5.8), (0, -1, 0), 6.9, 2.24)
    k.module((0, 2.2, 5.8), (0, 1, 0), 11.2, 2.2)
    k.module((2.2, 10.4, 5.8), (1, 0, 0), 4.2, 2.2)
    k.box((-0.4, 16.2, 5.8), (3.6, 5.2, 4.6), WHITE)
    for y in (14.6, 16.4, 18.2):
        k.box((1.9, y, 5.0), (0.9, 1.0, 1.6), GREY)
    # Quest airlock to starboard and Tranquility with its Cupola to port of Unity
    k.module((0, -2.2, 20.6), (0, -1, 0), 5.5, 1.9)
    k.module((0, 2.2, 20.6), (0, 1, 0), 6.7, 2.2)
    k.tube((-2.2, 6.4, 20.6), (-1, 0, 0), [(0, 1.45), (0.7, 1.3), (1.4, 0.75)], DARK, 6)
    # Soyuz and Progress craft
    for start, axis in (((-2.0, 0, 35.5), (-1, 0, 0)), ((2.0, 0, 39.5), (1, 0, 0)), ((0, 0, 51.0), (0, 0, 1))):
        k.tube(start, axis, [(0, 0.5), (0.4, 1.0), (2.2, 1.12), (2.7, 0.9), (4.4, 1.1), (7.0, 1.36)], GREY, 18)
        a, s = Vector(axis), Vector(start)
        for side in (1, -1):
            k.box(s + a * 5.6 + Vector((0, side * 3.4, 0)), (1.3 if not a.x else 1.9, 4.2, 0.04 if a.x else 1.9) if a.x else (0.04, 4.2, 1.9), GOLD)
    # Zvezda's arrays
    for side in (1, -1):
        k.box((0, side * 9.0, 41.5), (0.05, 12.5, 3.2), GOLD)

    # The main truss crosses above Destiny. An open box girder: four rails, frames and diagonals.
    tx, tz, h = 4.6, 13.6, 1.9
    for side in (1, -1):
        k.box((3.0, side * 1.2, tz), (2.0, 0.25, 0.25), GREY, Matrix.Rotation(math.radians(20 * side), 3, 'Z'))
    HALF = 54.0
    for dx in (-h, h):
        for dz in (-h, h):
            k.box((tx + dx, 0, tz + dz), (0.26, 2 * HALF, 0.26), WHITE)
    n = 40
    for i in range(n + 1):
        y = -HALF + 2 * HALF * i / n
        for dz in (-h, h):
            k.box((tx, y, tz + dz), (2 * h, 0.16, 0.16), GREY)
        for dx in (-h, h):
            k.box((tx + dx, y, tz), (0.16, 0.16, 2 * h), GREY)
            if i < n:
                step = 2 * HALF / n
                tilt = math.atan2(2 * h, step) * (1 if i % 2 else -1)
                k.box((tx + dx, y + step / 2, tz), (0.12, math.hypot(step, 2 * h), 0.12), GREY, Matrix.Rotation(tilt, 3, 'X'))
    for y in (-31, -20, -9, 9, 20, 31):  # equipment pallets and electronics inside the girder
        k.box((tx, y, tz), (2.6, 4.4, 2.6), WHITE)

    # Eight solar wings, in pairs at four stations, turned together to face the sun
    turn = Matrix.Rotation(math.radians(-32), 3, 'Y')
    LENGTH, WIDTH, FIRST = 33.0, 4.6, 3.0
    for y in (-48.5, -34.0, 34.0, 48.5):
        hub = Vector((tx, y, tz))
        k.box(hub, (3.2, 2.2, 3.2), WHITE, turn)
        for up in (1, -1):
            out = turn @ Vector((up, 0, 0))
            k.box(hub + out * (FIRST + LENGTH) / 2, (FIRST + LENGTH, 0.34, 0.34), WHITE, turn)     # mast
            k.box(hub + out * FIRST, (0.35, 2 * WIDTH + 1.6, 0.5), WHITE, turn)                    # blanket boxes
            k.box(hub + out * (FIRST + LENGTH), (0.25, 2 * WIDTH + 1.6, 0.35), WHITE, turn)
            for side in (1, -1):
                bays = 14
                for b in range(bays):  # the blanket folds like a fan, with a seam at each fold
                    d = FIRST + 0.5 + (LENGTH - 1.0) * (b + 0.5) / bays
                    k.box(hub + out * d + Vector((0, side * (WIDTH / 2 + 0.55), 0)), ((LENGTH - 1.0) / bays - 0.14, WIDTH, 0.03), GOLD, turn)
        # each station's own small radiator
        k.box(hub + Vector((0, 0, 7.0)), (0.08, 3.4, 11.0), WHITE)
    # The two big radiators, three panels each, trail aft from the truss
    for y in (-14.0, 14.0):
        for j in (-1, 0, 1):
            for b in range(7):
                k.box((tx, y + j * 3.6, tz + h + 2.2 + b * 3.0), (0.08, 3.2, 2.85), WHITE)
        k.box((tx, y, tz + h + 0.8), (0.4, 11.0, 0.4), GREY)

    mesh = bpy.data.meshes.new("station")
    mesh.from_pydata(k.v, [], k.f)
    mesh.polygons.foreach_set("material_index", k.m)
    mesh.polygons.foreach_set("use_smooth", k.s)
    mesh.update()
    swap("Prop_Space_Station", mesh, [material("ISS_White", (222, 222, 218), 0.55), material("ISS_Grey", (150, 152, 156), 0.5, 0.4),
                                      material("Solar_Gold", (128, 78, 34), 0.35, 0.4), material("ISS_Dark", (70, 72, 78), 0.5, 0.3)])


# ---------------------------------------------------------------- the Earth

RADIUS, SPAN, PIX = 3000.0, 2400.0, 2048


def value_noise(x, y, seed):
    rng = np.random.default_rng(seed)
    table = rng.random((256, 256), np.float32)
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    g = lambda i, j: table[(yi + j) & 255, (xi + i) & 255]
    return (g(0, 0) * (1 - fx) + g(1, 0) * fx) * (1 - fy) + (g(0, 1) * (1 - fx) + g(1, 1) * fx) * fy


def fbm(x, y, seed, octaves=6, gain=0.5):
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * value_noise(x * 2 ** o + 17.3 * o, y * 2 ** o + 9.1 * o, seed + o)
        norm += amp
        amp *= gain
    return total / norm


def ramp(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def earth_image():
    """Ocean, a green and tan coast, broken cloud with swirls and its shadow, and blue haze that
    thickens towards the horizon."""
    axis = (np.arange(PIX, dtype=np.float32) + 0.5) / PIX - 0.5
    u, w = np.meshgrid(axis * SPAN, axis * SPAN)
    wx, wy = fbm(u / 260, w / 260, 3, 5) - 0.5, fbm(u / 260 + 40, w / 260 + 7, 9, 5) - 0.5
    ground = fbm(u / 420 + wx * 0.9 + 3.1, w / 420 + wy * 0.9 + 8.4, 21, 8, 0.55)
    dry = fbm(u / 170 + 5, w / 170, 33, 6)
    fine = fbm(u / 22, w / 22, 41, 5)
    mix = lambda a, b, t: a + (b - a) * t[..., None]
    c = lambda *rgb: (np.array(rgb, np.float32) / 255)
    sea = mix(c(9, 30, 66), c(16, 58, 98), ramp(ground, 0.40, 0.55))
    sea = mix(sea, c(48, 120, 132), ramp(ground, 0.535, 0.56))
    land = mix(c(58, 74, 40), c(146, 122, 82), ramp(dry, 0.42, 0.62)) * (0.72 + 0.56 * fine[..., None])
    img = mix(sea, land, ramp(ground, 0.557, 0.562))

    def cloud(du, dw):
        x, y = u + du, w + dw
        bend = fbm(x / 330 + 2, y / 330 + 11, 55, 4) - 0.5
        big = fbm(x / 240 + bend * 2.6, y / 330 - bend * 2.0, 61, 8, 0.58)
        puffs = fbm(x / 34 + bend * 3, y / 34, 77, 5, 0.6)
        return np.clip(ramp(big, 0.50, 0.68) * (0.35 + 0.9 * ramp(puffs, 0.30, 0.62)) + 0.5 * ramp(puffs, 0.60, 0.78) * ramp(big, 0.40, 0.52), 0, 1)
    img = img * (1 - 0.45 * cloud(7, 5))[..., None]
    cl = cloud(0, 0)
    img = mix(img, np.array((0.93, 0.94, 0.95), np.float32), cl ** 0.8)
    r = np.sqrt(u * u + w * w)
    img = mix(img, c(120, 160, 206), 0.10 + 0.72 * ramp(r, 260, 960))
    return np.clip(img, 0, 1)


def earth():
    from PIL import Image
    path = os.path.join(TEX_DIR, "Earth_color.jpg")
    Image.fromarray((earth_image()[::-1] * 255).astype(np.uint8)).save(path, quality=82)
    n = 96
    line = (np.arange(n + 1) / n - 0.5) * SPAN
    x, y = np.meshgrid(line, line, indexing='ij')
    z = -(RADIUS - np.sqrt(RADIUS ** 2 - x ** 2 - y ** 2))
    mesh = bpy.data.meshes.new("earth")
    faces = [(a, a + n + 1, a + n + 2, a + 1) for i in range(n) for a in range(i * (n + 1), i * (n + 1) + n)]
    mesh.from_pydata(np.stack([x, y, z], -1).reshape(-1, 3).tolist(), [], faces)
    uv = mesh.uv_layers.new(name="UVMap")
    idx = np.empty(len(mesh.loops), np.int64)
    mesh.loops.foreach_get("vertex_index", idx)
    co = np.stack([x.ravel(), y.ravel()], -1)[idx] / SPAN + 0.5
    uv.data.foreach_set("uv", co.astype(np.float32).ravel())
    mesh.shade_smooth()
    old = bpy.data.images.get("Earth_color")
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.load(path)
    img.name = "Earth_color"
    img.filepath = "//textures/Earth_color.jpg"
    swap("Prop_Earth", mesh, [material("Earth", (255, 255, 255), 0.75, image=img)])


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=BLEND)
    smoke()
    station()
    earth()
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("Saved", BLEND)


if __name__ == "__main__":
    main()
