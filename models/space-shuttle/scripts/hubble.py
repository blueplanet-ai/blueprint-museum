"""
The Hubble Space Telescope as Discovery carried it on STS-31 in April 1990, with its first pair of
solar wings and its door still shut.

    python scripts/hubble.py          (with the `bpy` module), or
    blender -b space_shuttle.blend --python-exit-code 1 -P scripts/hubble.py

build_model.py calls build() for a full rebuild. Run on its own, this script swaps a new telescope into the
saved .blend; run animate.py afterwards, which moves it.

The sizes are NASA's published ones: 13.3 m long, an 8 m front tube about 3 m wide, a 1.5 m ring of equipment
bays, a rear section 3.5 m long and 4.3 m wide, and wings of 12.1 by 2.4 m. Where the small parts sit was read
from NASA's photos of the flight and checked against the free Hubble model in NASA's 3D Resources.

The telescope's own axes: X toward its door, Y along its wing masts, Z along its antenna booms. At rest in the
bay they match the orbiter's. Angles around the hull start at +Z and turn toward +Y.

    Prop_Hubble                    the body
      Prop_Hubble_Wing_Left/Right      mast and drum: folded along the tube at rest, swings out 90 degrees
        Prop_Hubble_Blanket_Left/Right     solar cells, scaled along Z as they unroll from the drum
      Prop_Hubble_Antenna_Top/Bottom   boom and dish: folded along the tube at rest, swings out 90 degrees
"""

import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

MODEL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(MODEL_DIR, "space_shuttle.blend")
TEX_DIR = os.path.join(MODEL_DIR, "textures")

# Stations along X, in metres from the middle of the telescope
AFT, SHROUD, RING, SHELL, FRONT = -6.60, -3.10, -1.55, 2.45, 6.55
TUBE_R, SHIELD_R, WIDE_R = 1.50, 1.54, 2.14

WING_HINGE = Vector((-1.15, 1.74, 0.0))  # port side; starboard mirrors it
DRUM_START, DRUM_LENGTH = 0.42, 2.5  # along the mast, from the hinge
WING_LENGTH, WING_WIDTH = 12.1, 2.4
ANTENNA_HINGE = Vector((-0.80, 0.0, 1.66))
BOOM = 4.6
DISH_R = 0.65

GRAPPLE_ANGLE = -45.0  # the fixture the arm holds, toward starboard
GRAPPLE_X = -0.35
GRAPPLE_TOP = TUBE_R + 0.22  # how far out its face stands

FOIL, PANEL, MIRROR, CELLS, YELLOW, BLACK, WHITE, AMBER, SILVER = range(9)


def around(angle, r, x=0.0):
    a = math.radians(angle)
    return Vector((x, r * math.sin(a), r * math.cos(a)))


GRAPPLE = around(GRAPPLE_ANGLE, GRAPPLE_TOP, GRAPPLE_X)
GRAPPLE_OUT = around(GRAPPLE_ANGLE, 1.0)


# ------------------------------------------------------------------------------------------
# Mesh kit
# ------------------------------------------------------------------------------------------

class Kit:
    """Collects solids, with texture coordinates, into one mesh."""

    def __init__(self):
        self.v, self.f, self.m, self.s, self.uv = [], [], [], [], []

    def add(self, verts, faces, mat, smooth=False, uvs=None):
        base = len(self.v)
        self.v += [tuple(p) for p in verts]
        for f in faces:
            self.f.append(tuple(base + i for i in f))
            self.m.append(mat)
            self.s.append(smooth)
            self.uv += [uvs[i] if uvs else (0.5, 0.5) for i in f]

    def hull(self, x0, x1, r0, r1, mat, a0=0.0, a1=360.0, segments=96, span=None):
        """A band of the hull; its texture runs around it (u) and from span[0] to span[1] along X (v)."""
        n = max(2, round(segments * (a1 - a0) / 360))
        lo, hi = span or (x0, x1)
        verts, uvs = [], []
        for x, r in ((x0, r0), (x1, r1)):
            for k in range(n + 1):
                a = a0 + (a1 - a0) * k / n
                verts.append(around(a, r, x))
                uvs.append((1 - a / 360, (x - lo) / (hi - lo)))
        self.add(verts, [(k, n + 1 + k, n + 2 + k, k + 1) for k in range(n)], mat, True, uvs)

    def annulus(self, x, r0, r1, mat, front=True, segments=96):
        """A flat ring facing along X; its texture is laid straight on."""
        verts = [around(360 * k / segments, r, x) for r in (r0, r1) for k in range(segments)]
        faces = []
        for k in range(segments):
            j = (k + 1) % segments
            q = (k, j, segments + j, segments + k)
            faces.append(q[::-1] if front else q)
        uvs = [(0.5 + p.y / (2 * WIDE_R), 0.5 + p.z / (2 * WIDE_R)) for p in verts]
        self.add(verts, faces, mat, False, uvs)

    def box(self, center, size, mat, turn=None):
        c = Vector(center)
        pts = []
        for x in (-.5, .5):
            for y in (-.5, .5):
                for z in (-.5, .5):
                    p = Vector((x * size[0], y * size[1], z * size[2]))
                    pts.append(c + (turn @ p if turn else p))
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            self.add([pts[i] for i in q], [(0, 1, 2, 3)], mat)

    def plate(self, angle, x, width, length, r, thick, mat):
        """A flat box lying on the hull at `angle`: width around it, length along X."""
        turn = Matrix.Rotation(math.radians(-angle), 3, 'X')
        self.box(around(angle, r + thick / 2, x), (length, width, thick), mat, turn)

    def rod(self, path, r, mat, segments=6, closed=False):
        """A round bar through a list of points."""
        path = [Vector(p) for p in path]
        n = len(path)
        rings = []
        side = None
        for i, p in enumerate(path):
            a = path[i - 1] if i or closed else p
            b = path[(i + 1) % n] if i < n - 1 or closed else p
            t = (b - a).normalized()
            side = t.orthogonal() if side is None else side - t * side.dot(t)
            side.normalize()
            up = t.cross(side)
            rings.append([p + r * (math.cos(w) * side + math.sin(w) * up)
                          for w in (2 * math.pi * k / segments for k in range(segments))])
        faces = []
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            for k in range(segments):
                m = (k + 1) % segments
                faces.append((i * segments + k, i * segments + m, j * segments + m, j * segments + k))
        self.add([p for ring in rings for p in ring], faces, mat, True)
        if not closed:
            self.add(rings[0], [tuple(reversed(range(segments)))], mat)
            self.add(rings[-1], [tuple(range(segments))], mat)

    def turned(self, start, axis, profile, mat, segments=20):
        """A turned shape: profile is (distance along the axis, radius); each step is its own band."""
        axis = Vector(axis).normalized()
        e1 = axis.orthogonal().normalized()
        e2 = axis.cross(e1)
        ring = lambda d, r: [Vector(start) + axis * d + r * (math.cos(a) * e1 + math.sin(a) * e2)
                             for a in (2 * math.pi * k / segments for k in range(segments))]
        for (d0, r0), (d1, r1) in zip(profile, profile[1:]):
            self.add(ring(d0, r0) + ring(d1, r1),
                     [(k, (k + 1) % segments, segments + (k + 1) % segments, segments + k) for k in range(segments)], mat, True)
        for (d, r), order in ((profile[0], -1), (profile[-1], 1)):
            if r > 1e-4:
                self.add(ring(d, r), [tuple(range(segments))[::order]], mat)

    def rail(self, path, out, closed=False, posts=None):
        """A yellow handrail on short posts. `out` gives the hull's outward direction at a point."""
        self.rod(path, 0.022, YELLOW, 6, closed)
        for i in posts if posts is not None else range(len(path)):
            p = Vector(path[i])
            self.rod([p, p - out(p) * 0.11], 0.018, YELLOW, 5)

    def arc_rail(self, x, r, a0, a1, posts=6):
        n = max(8, round(abs(a1 - a0) / 5))
        path = [around(a0 + (a1 - a0) * k / n, r + 0.10, x) for k in range(n + (a1 - a0 < 360))]
        step = max(1, round(n / posts))
        self.rail(path, lambda p: Vector((0, p.y, p.z)).normalized(), a1 - a0 >= 360, range(0, len(path), step))

    def long_rail(self, angle, x0, x1, r, posts=4):
        path = [around(angle, r + 0.10, x0 + (x1 - x0) * k / (posts - 1)) for k in range(posts)]
        self.rail(path, lambda p: Vector((0, p.y, p.z)).normalized())

    def object(self, name, mats, parent, location=(0, 0, 0)):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        used = sorted(set(self.m))
        for i in used:
            mesh.materials.append(mats[i])
        mesh.polygons.foreach_set("material_index", [used.index(i) for i in self.m])
        mesh.polygons.foreach_set("use_smooth", self.s)
        mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for uv in self.uv for c in uv])
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.data.collections["Props"].objects.link(obj)
        obj.parent = parent
        obj.location = location
        print(f"{name}: {len(mesh.polygons)} faces")
        return obj


# ------------------------------------------------------------------------------------------
# Textures
# ------------------------------------------------------------------------------------------

def value_noise(x, y, seed, wrap=0):
    """Smooth noise in 0..1; it repeats every `wrap` cells in x, so it can run around the hull."""
    table = np.random.default_rng(seed).random((256, 256), np.float32)
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    col = lambda i: ((xi + i) % wrap if wrap else (xi + i)) & 255
    g = lambda i, j: table[(yi + j) & 255, col(i)]
    return (g(0, 0) * (1 - fx) + g(1, 0) * fx) * (1 - fy) + (g(0, 1) * (1 - fx) + g(1, 1) * fx) * fy


def line(d, half, soft):
    """1 within `half` of d = 0, fading out over `soft`."""
    return np.clip((half + soft - np.abs(d)) / soft, 0, 1)


def near(v, stations):
    """Signed distance from v to the closest of `stations`."""
    d = v[..., None] - np.asarray(stations, np.float32)
    return np.take_along_axis(d, np.abs(d).argmin(-1)[..., None], -1)[..., 0]


def normal_map(height, dx, dy):
    """An OpenGL-style normal map from a height in metres; dx and dy are the metres per pixel."""
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * dx)
    gy = np.gradient(height, dy, axis=0)
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


def save(name, img, quality=84):
    """Row 0 of `img` is the bottom of the texture."""
    from PIL import Image
    path = os.path.join(TEX_DIR, name + ".jpg")
    Image.fromarray((np.clip(img[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=quality)
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    out = bpy.data.images.load(path)
    out.name = name
    out.filepath = f"//textures/{name}.jpg"
    if name.endswith("_normal"):
        out.colorspace_settings.name = 'Non-Color'
    return out


def rgb(*c):
    return np.array(c, np.float32) / 255


def foil_images(w=2048, h=1536):
    """The front tube's thermal blankets: loose foil, gathered at the seams between its panels."""
    around_m, length = 2 * math.pi * TUBE_R, FRONT - RING
    s, x = np.meshgrid((np.arange(w, dtype=np.float32) + 0.5) / w * around_m, (np.arange(h, dtype=np.float32) + 0.5) / h * length)
    rings = [0.0, 0.75, 1.75, 2.85, 4.0, 5.1, 6.2, 7.3, length]
    sectors = around_m / 8
    row = np.searchsorted(rings, x) - 1
    ds, dr = (s / sectors + 0.5) % 1 - 0.5, near(x, rings)
    ds = ds * sectors
    height = np.zeros_like(s)
    # Folds at four sizes. Taking the distance from the middle of the noise gives sharp creases and flat faces.
    warp_s = (value_noise(s / around_m * 14, x * 1.5, 1, 14) - 0.5) * 0.35
    warp_x = (value_noise(s / around_m * 14, x * 1.5, 2, 14) - 0.5) * 0.35
    for i, (cells_s, per_x, amp) in enumerate(((22, 1.1, 0.050), (40, 2.6, 0.030), (90, 5.0, 0.013), (170, 13.0, 0.005))):
        n = value_noise((s + warp_s) / around_m * cells_s, (x + warp_x) * per_x + row * 7.3, 10 + i, cells_s)
        height += amp * np.abs(n - 0.5) * 2
    # Pleats that run around the tube, tight on some panels and faint on others, as in the flight photos
    sector = np.floor(s / sectors + 0.5).astype(int) % 8
    tight = np.random.default_rng(9).uniform(0.15, 1.0, (len(rings) + 1, 8)).astype(np.float32)[row, sector]
    bend = (value_noise(s / around_m * 30, x * 0.8, 51, 30) - 0.5) * 0.5
    for i, (cells_s, per_x, amp) in enumerate(((16, 7.0, 0.016), (34, 15.0, 0.0085), (60, 31.0, 0.0035))):
        n = value_noise(s / around_m * cells_s, (x + bend) * per_x + row * 5.1, 60 + i, cells_s)
        height += amp * tight * np.abs(n - 0.5) * 2
    # Tucks run away from the seams, where the foil is pulled in
    pull = np.exp(-np.abs(dr) / 0.16)
    height += 0.011 * pull * np.abs(value_noise(s / around_m * 260, row * 3.7, 30, 260) - 0.5) * 2
    seam = np.maximum(line(dr, 0.012, 0.01), line(ds, 0.010, 0.008))
    height -= 0.014 * np.maximum(line(dr, 0.0, 0.10), line(ds, 0.0, 0.08))
    shade = np.random.default_rng(5).uniform(0.86, 1.0, (len(rings) + 1, 8)).astype(np.float32)[row, sector]
    fold = np.clip((height - height.mean()) / (height.std() * 4) + 0.5, 0, 1)
    img = rgb(214, 215, 216) * (shade * (0.80 + 0.26 * fold))[..., None]
    img = img * (1 - 0.35 * seam[..., None])
    tape = line(np.abs(dr) - 0.035, 0.013, 0.004)[..., None]
    img = img * (1 - tape) + rgb(232, 233, 235) * tape
    return save("Hubble_Foil_color", img), save("Hubble_Foil_normal", normal_map(height, around_m / w, length / h))


def panel_images(w=2048, h=1024):
    """The rear section and equipment ring: smooth taped panels with seams and rows of rivets."""
    around_m, length = 2 * math.pi * WIDE_R, RING - AFT
    s, x = np.meshgrid((np.arange(w, dtype=np.float32) + 0.5) / w * around_m, (np.arange(h, dtype=np.float32) + 0.5) / h * length)
    shroud = SHROUD - AFT
    rings = [0.0, 0.62, 1.32, 2.02, 2.76, shroud, length]
    sectors = around_m / 12
    ds, dr = ((s / sectors) % 1), near(x, rings)
    ds = np.where(ds > 0.5, ds - 1, ds) * sectors
    row, sector = np.searchsorted(rings, x) - 1, np.floor(s / sectors).astype(int) % 12
    # Rivets every 6 cm on both sides of each seam
    dots_r = line(np.hypot(np.abs(dr) - 0.045, (s / 0.06 % 1 - 0.5) * 0.06), 0.006, 0.005)
    dots_s = line(np.hypot(np.abs(ds) - 0.045, (x / 0.06 % 1 - 0.5) * 0.06), 0.006, 0.005)
    rivets = np.maximum(dots_r, dots_s)
    seam = np.maximum(line(dr, 0.007, 0.006), line(ds, 0.006, 0.006))
    ripple = (value_noise(s / around_m * 30, x * 1.3, 41, 30) - 0.5) * 0.010 + (value_noise(s / around_m * 88, x * 5, 42, 88) - 0.5) * 0.0022
    height = ripple - 0.004 * seam + 0.003 * rivets
    shade = np.random.default_rng(8).uniform(0.84, 1.0, (len(rings) + 1, 12)).astype(np.float32)[row, sector]
    img = rgb(166, 172, 184) * shade[..., None]
    img = img * (1 - 0.5 * seam[..., None])
    img = img + (rgb(206, 208, 210) - img) * 0.7 * rivets[..., None]
    return save("Hubble_Panel_color", img), save("Hubble_Panel_normal", normal_map(height, around_m / w, length / h))


def cell_image(w=2048, h=512):
    """One whole wing, end to end: five panels of cells on each side of the drum."""
    u, v = np.meshgrid((np.arange(w, dtype=np.float32) + 0.5) / w * WING_LENGTH, (np.arange(h, dtype=np.float32) + 0.5) / h * WING_WIDTH)
    half = WING_LENGTH / 2
    d = np.abs(u - half)  # metres out from the drum
    start, end = 0.36, half - 0.34
    pitch = (end - start) / 5
    p = (d - start) / pitch
    t = (p % 1) * pitch
    img = np.broadcast_to(rgb(150, 86, 14), (h, w, 3)).copy()
    grain = 1 - 0.20 * np.maximum(line((u / 0.030 % 1 - 0.5) * 0.030, 0.0, 0.007), line((v / 0.040 % 1 - 0.5) * 0.040, 0.0, 0.006))
    img *= (grain * (0.94 + 0.12 * value_noise(u * 1.4, v * 3.0, 71)))[..., None]
    bright = np.zeros_like(u)
    for f in (0.29, 0.71):  # the two long joints
        bright = np.maximum(bright, line(v - f * WING_WIDTH, 0.007, 0.005))
    dash = (t / 0.10 % 1) < 0.6
    for f in (0.145, 0.43, 0.57, 0.855):
        reach = (t > pitch * 0.35) if f == 0.43 else (t < pitch * 0.62) if f == 0.57 else True
        bright = np.maximum(bright, 0.8 * line(v - f * WING_WIDTH, 0.008, 0.004) * dash * reach)
    for f, lo, hi in ((0.35, 0.29, 0.43), (0.62, 0.57, 0.71)):
        bright = np.maximum(bright, line(t - f * pitch, 0.006, 0.004) * (v > lo * WING_WIDTH) * (v < hi * WING_WIDTH))
    edge = np.minimum(t, pitch - t)
    bright = np.maximum(bright, line(edge, 0.016, 0.006))
    bright = np.maximum(bright, line(np.minimum(v, WING_WIDTH - v), 0.016, 0.006))
    blank = ((d < start) & (d > 0.24)) | (d > end)
    bright = np.where(blank, 0.92, np.where(d <= 0.24, 0.0, bright))
    img = img * (1 - bright[..., None]) + rgb(224, 146, 20) * bright[..., None]
    return save("Hubble_Cells_color", img, 88)


def materials():
    """In the order of FOIL, PANEL, ... above."""
    def make(name, color, rough, metal, image=None, normal=None, bump=1.0):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        tree = m.node_tree
        tree.nodes.clear()
        bsdf = tree.nodes.new('ShaderNodeBsdfPrincipled')
        out = tree.nodes.new('ShaderNodeOutputMaterial')
        tree.links.new(bsdf.outputs[0], out.inputs['Surface'])
        bsdf.inputs['Base Color'].default_value = (*[(c / 255) ** 2.2 for c in color], 1)
        bsdf.inputs['Roughness'].default_value = rough
        bsdf.inputs['Metallic'].default_value = metal
        if image:
            n = tree.nodes.new('ShaderNodeTexImage')
            n.image = image
            tree.links.new(n.outputs['Color'], bsdf.inputs['Base Color'])
        if normal:
            n = tree.nodes.new('ShaderNodeTexImage')
            n.image = normal
            nm = tree.nodes.new('ShaderNodeNormalMap')
            nm.inputs['Strength'].default_value = bump
            tree.links.new(n.outputs['Color'], nm.inputs['Color'])
            tree.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
        return m
    foil, foil_n = foil_images()
    panel, panel_n = panel_images()
    return [
        make("Hubble_Foil", (214, 215, 216), 0.22, 1.0, foil, foil_n),
        make("Hubble_Panel", (166, 172, 184), 0.20, 1.0, panel, panel_n),
        make("Hubble_Mirror", (206, 212, 222), 0.24, 0.85),
        make("Hubble_Cells", (150, 86, 14), 0.42, 0.25, cell_image()),
        make("Hubble_Yellow", (236, 172, 14), 0.5, 0.0),
        make("Hubble_Black", (24, 25, 26), 0.6, 0.2),
        make("Hubble_White", (216, 215, 208), 0.6, 0.0),
        make("Hubble_Amber", (150, 84, 34), 0.35, 0.4),
        make("Hubble_Silver", (190, 192, 196), 0.3, 0.9),
    ]


# ------------------------------------------------------------------------------------------
# The telescope
# ------------------------------------------------------------------------------------------

def body(k):
    tube = (RING, FRONT)
    wide = (AFT, RING)
    # Front tube: the forward shell, then the slightly wider light shield
    k.hull(RING, SHELL, TUBE_R, TUBE_R, FOIL, span=tube)
    k.hull(SHELL, SHELL + 0.05, TUBE_R, SHIELD_R, FOIL, span=tube)
    k.hull(SHELL + 0.05, FRONT, SHIELD_R, SHIELD_R, FOIL, span=tube)
    k.hull(FRONT, FRONT + 0.001, SHIELD_R, 0.05, BLACK, segments=48)  # behind the door
    for x in (-0.8, 0.2, 1.3, SHELL, 3.55, 4.65, 5.75, FRONT - 0.03):  # stiffening rings under the foil's seams
        r = TUBE_R if x < SHELL else SHIELD_R
        k.hull(x - 0.03, x, r, r + 0.022, SILVER)
        k.hull(x, x + 0.03, r + 0.022, r, SILVER)

    # The ring of equipment bays: twelve flat-faced boxes with framed doors
    flat = WIDE_R * math.cos(math.radians(15))
    k.annulus(RING, TUBE_R, flat, SILVER)
    for i in range(12):
        a = 30 * i
        width = 2 * WIDE_R * math.sin(math.radians(15))
        corners = [around(a + da, WIDE_R, x) for x in (SHROUD, RING) for da in (-15, 15)]
        uv = [(1 - (a % 360 + da) / 360, (x - AFT) / (RING - AFT)) for x in (SHROUD, RING) for da in (-15, 15)]
        k.add(corners, [(0, 2, 3, 1)], PANEL, False, uv)
        mid = (SHROUD + RING) / 2
        tall = RING - SHROUD
        for side in (-1, 1):  # door frame
            turn = Matrix.Rotation(math.radians(-a), 3, 'X')
            k.box(turn @ Vector((mid, side * (width / 2 - 0.05), flat + 0.02)), (tall - 0.06, 0.05, 0.04), SILVER, turn)
            k.box(turn @ Vector((mid + side * (tall / 2 - 0.06), 0, flat + 0.02)), (0.05, width - 0.06, 0.04), SILVER, turn)
        if i % 3:
            turn = Matrix.Rotation(math.radians(-a), 3, 'X')
            for side in (-1, 1):  # latches
                for dx in (-0.38, 0.0, 0.38):
                    k.box(turn @ Vector((mid + dx, side * (width / 2 - 0.10), flat + 0.03)), (0.10, 0.04, 0.05), YELLOW, turn)
        if i in (1, 2, 5, 7, 10):  # radiating plates on some of the doors
            turn = Matrix.Rotation(math.radians(-a), 3, 'X')
            k.box(turn @ Vector((mid, 0, flat + 0.012)), (tall * 0.62, width * 0.60, 0.024), MIRROR, turn)

    # Rear section, its rim and its end wall
    k.hull(AFT + 0.06, SHROUD, WIDE_R, WIDE_R, PANEL, span=wide)
    k.hull(AFT, AFT + 0.06, WIDE_R - 0.05, WIDE_R, SILVER)
    k.annulus(AFT, 0.0, WIDE_R - 0.05, SILVER, front=False)
    for x in (AFT + 0.62, AFT + 2.76, SHROUD):
        k.hull(x - 0.025, x, WIDE_R, WIDE_R + 0.02, SILVER)
        k.hull(x, x + 0.025, WIDE_R + 0.02, WIDE_R, SILVER)
    for i in range(3):  # stiffeners on the end wall
        a = 120 * i
        turn = Matrix.Rotation(math.radians(-a), 3, 'X')
        k.box(turn @ Vector((AFT - 0.03, 0, 1.05)), (0.06, 0.07, 1.95), YELLOW, turn)
    k.turned((AFT, 0, 0), (-1, 0, 0), [(0, 0.34), (0.10, 0.34), (0.10, 0.26)], BLACK, 28)
    for a in (60, 180, 300):  # vents
        k.box(around(a, 1.35, AFT - 0.02), (0.04, 0.62, 0.42), BLACK, Matrix.Rotation(math.radians(-a), 3, 'X'))
    # Instrument doors on the rear section, and the camera's curved radiator
    for a in (52, 128, 232, 308):
        for dx in (-0.80, 0.80):
            k.arc_rail(AFT + 1.75 + dx, WIDE_R - 0.05, a - 9, a + 9, 2)
        k.hull(AFT + 0.72, AFT + 2.66, WIDE_R + 0.012, WIDE_R + 0.012, PANEL, a - 14, a + 14, span=wide)
    k.hull(SHROUD - 0.78, SHROUD - 0.10, WIDE_R + 0.05, WIDE_R + 0.05, MIRROR, 157, 203)
    # Star tracker openings: round, dark and nearly flush
    for a in (-22, 0, 22):
        k.turned(around(a, WIDE_R - 0.06, AFT + 1.0), around(a, 1.0), [(0, 0.27), (0.085, 0.27), (0.085, 0.22)], SILVER, 28)
        k.turned(around(a, WIDE_R - 0.06, AFT + 1.0), around(a, 1.0), [(0, 0.225), (0.08, 0.225)], BLACK, 28)

    # The door, shut: a half circle on the antenna side and a straight hinge edge on the other
    edge = [(1.60 * math.sin(math.radians(a)), 1.60 * math.cos(math.radians(a))) for a in range(-90, 91, 6)]
    edge += [(1.56, -0.7), (1.44, -1.60), (-1.44, -1.60), (-1.56, -0.7)]
    x0, x1 = FRONT + 0.03, FRONT + 0.08
    n = len(edge)
    for x, order in ((x0, 1), (x1, -1)):
        k.add([(x, y, z) for y, z in edge], [tuple(range(n))[::order]], MIRROR)
    k.add([(x, y, z) for x in (x0, x1) for y, z in edge], [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], SILVER)
    for z in (-1.05, -0.35, 0.35, 1.05):  # the door's stiffening seams
        half = min(1.5, math.sqrt(1.58 ** 2 - z * z)) - 0.04
        k.box((x1 + 0.002, 0, z), (0.004, 2 * half, 0.012), SILVER)
    k.box((x1 + 0.002, 0, -0.1), (0.004, 0.012, 2.8), SILVER)
    k.rod([(FRONT + 0.05, -1.40, -1.62), (FRONT + 0.05, 1.40, -1.62)], 0.045, WHITE, 10)
    for y in (-1.15, 0, 1.15):
        k.box((FRONT - 0.06, y, -1.60), (0.24, 0.16, 0.12), SILVER)
    for a in (0, 62, -62):  # latches
        k.plate(a, FRONT - 0.02, 0.20, 0.26, SHIELD_R, 0.12, SILVER)
        k.plate(a, FRONT + 0.02, 0.09, 0.14, SHIELD_R + 0.10, 0.05, YELLOW)

    # Handrails
    for a in (-24, 24, 156, 204):
        k.long_rail(a, RING + 0.55, 1.2, TUBE_R)
        k.long_rail(a, 1.45, SHELL - 0.1, TUBE_R, 3)
        k.long_rail(a, SHELL + 0.25, FRONT - 0.5, SHIELD_R, 6)
    for a0, a1 in ((22, 68), (112, 158), (202, 248), (292, 338)):
        k.arc_rail(4.95, SHIELD_R, a0, a1, 4)
        k.arc_rail(1.75, TUBE_R, a0, a1, 4)
    k.arc_rail(RING + 0.02, WIDE_R - 0.08, 0, 360, 24)
    k.arc_rail(AFT + 0.05, WIDE_R - 0.08, 0, 360, 24)
    for a0 in (15, 105, 195, 285):
        k.arc_rail(SHROUD, WIDE_R - 0.08, a0, a0 + 60, 5)
    for a in (30, 75, 105, 150, 210, 255, 285, 330):
        k.long_rail(a, AFT + 0.35, AFT + 1.3, WIDE_R - 0.08, 3)
        k.long_rail(a, AFT + 1.75, AFT + 2.6, WIDE_R - 0.08, 3)

    # Struts that brace the ring against the tube, and the pins that sat in the bay's latches
    for a in (62, 118, 242, 298):
        k.rod([around(a, WIDE_R - 0.16, RING), around(a + (6 if a in (62, 242) else -6), TUBE_R + 0.03, RING + 1.9)], 0.045, WHITE, 8)
        k.turned(around(a, TUBE_R - 0.02, RING + 1.9), around(a, 1.0), [(0, 0.12), (0.07, 0.12)], SILVER, 12)
    for a in (90, 270):
        k.turned(around(a, WIDE_R - 0.10, SHROUD + 0.42), around(a, 1.0), [(0, 0.12), (0.08, 0.12), (0.08, 0.07), (0.15, 0.07)], WHITE, 14)
    k.turned(around(180, WIDE_R - 0.10, SHROUD + 0.42), around(180, 1.0), [(0, 0.12), (0.08, 0.12), (0.08, 0.07), (0.13, 0.07)], WHITE, 14)
    # Round yellow light covers where the ring meets the rear section
    for a in (81, 279):
        k.turned(around(a, WIDE_R - 0.02, SHROUD - 0.36), around(a, 1.0), [(0, 0.30), (0.05, 0.30)], YELLOW, 24)

    # Two magnetometers on struts near the door
    for a in (90, 270):
        top = around(a, SHIELD_R + 0.46, 5.35)
        for dx, da in ((-0.42, -13), (-0.42, 13), (0.42, -13), (0.42, 13)):
            k.rod([top, around(a + da, SHIELD_R, 5.35 + dx)], 0.016, WHITE, 5)
        k.turned(top, around(a, 1.0), [(-0.05, 0.22), (0.03, 0.22)], YELLOW, 18)
    # Grapple fixtures: a round target with three webs and the pin the arm snares
    for a in (GRAPPLE_ANGLE, -GRAPPLE_ANGLE):
        out = around(a, 1.0)
        at = lambda d, dx=0.0: around(a, TUBE_R + d, GRAPPLE_X + dx)
        k.turned(at(-0.03), out, [(0, 0.15), (0.12, 0.15), (0.12, 0.29), (0.16, 0.29)], BLACK, 24)
        turn = Matrix.Rotation(math.radians(-a), 3, 'X')
        for i in range(3):
            spoke = turn @ Matrix.Rotation(math.radians(120 * i), 3, 'Z')
            k.box(at(0.135) + spoke @ Vector((0.14, 0, 0)), (0.24, 0.035, 0.02), WHITE, spoke)
        k.turned(at(0.13), out, [(0, 0.03), (GRAPPLE_TOP - TUBE_R - 0.13, 0.03)], SILVER, 10)
    # Boxes, sensors and cable trays that break up the tube
    for a, x, w, l, t, mat in ((9, 5.9, 0.30, 0.40, 0.14, WHITE), (172, 5.2, 0.34, 0.26, 0.12, SILVER), (-9, 2.0, 0.16, 0.5, 0.10, SILVER),
                               (188, 1.0, 0.24, 0.5, 0.12, WHITE), (140, 3.4, 0.22, 0.22, 0.10, YELLOW), (320, 3.2, 0.18, 0.18, 0.10, YELLOW),
                               (40, 5.8, 0.18, 0.18, 0.08, YELLOW), (215, 5.8, 0.18, 0.18, 0.08, YELLOW)):
        k.plate(a, x, w, l, TUBE_R if x < SHELL else SHIELD_R, t, mat)
    for a in (71, 109, 251, 289):
        for x0, x1, r in ((RING + 0.6, SHELL - 0.05, TUBE_R), (SHELL + 0.1, FRONT - 0.35, SHIELD_R)):
            k.plate(a, (x0 + x1) / 2, 0.07, x1 - x0, r, 0.05, SILVER)
    # Mounts that carry the masts and booms
    for a in (90, 270):
        k.plate(a, WING_HINGE.x, 0.42, 0.42, TUBE_R - 0.02, 0.16, SILVER)
    for a in (0, 180):
        k.plate(a, ANTENNA_HINGE.x, 0.30, 0.34, TUBE_R - 0.02, 0.10, SILVER)


def wing(k):
    """Mast and drum, folded forward along +X with the hinge at the origin."""
    k.turned((0, 0, -0.14), (0, 0, 1), [(0, 0.11), (0.28, 0.11)], SILVER, 16)
    k.rod([(0, 0, 0), (DRUM_START, 0, 0)], 0.055, WHITE, 10)
    k.turned((DRUM_START, 0, 0), (1, 0, 0), [(0, 0.10), (0, 0.15), (0.05, 0.15), (0.05, 0.115), (DRUM_LENGTH - 0.05, 0.115),
                                              (DRUM_LENGTH - 0.05, 0.15), (DRUM_LENGTH, 0.15), (DRUM_LENGTH, 0.05)], AMBER, 18)
    for x in (DRUM_START, DRUM_START + DRUM_LENGTH):  # the motors that push the edge booms out
        k.box((x, 0, 0), (0.09, 0.26, 0.30), SILVER)
    k.box((DRUM_START + DRUM_LENGTH / 2, 0.13, 0), (DRUM_LENGTH - 0.12, 0.02, 0.10), YELLOW)


def blanket(k):
    """The wing's cells, fully unrolled along Z on both sides of the drum."""
    x0 = DRUM_START + (DRUM_LENGTH - WING_WIDTH) / 2 + 0.03
    x1 = x0 + WING_WIDTH - 0.06
    half = WING_LENGTH / 2
    steps = 10
    for side in (0.006, -0.006):
        verts, uvs = [], []
        for i in range(2 * steps + 1):
            z = half * (i / steps - 1)
            for x, v in ((x0, 0.0), (x1, 1.0)):
                verts.append((x, side, z))
                uvs.append((0.5 + z / WING_LENGTH, v))
        faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(2 * steps)]
        k.add(verts, faces if side < 0 else [f[::-1] for f in faces], CELLS, False, uvs)
    for s in (-1, 1):
        k.box(((x0 + x1) / 2, 0, s * half), (x1 - x0 + 0.20, 0.05, 0.05), WHITE)  # spreader bar
        for x in (x0 - 0.09, x1 + 0.09):  # edge booms
            k.box((x, 0, s * half / 2), (0.022, 0.022, half), SILVER)


def antenna(k):
    """Boom and dish, folded forward along +X with the hinge at the origin and the dish facing +Z."""
    k.turned((0, -0.10, 0), (0, 1, 0), [(0, 0.07), (0.20, 0.07)], SILVER, 12)
    k.rod([(0, 0, 0), (BOOM, 0, 0)], 0.045, WHITE, 8)
    for i in range(1, 8):  # cable clamps
        k.turned((BOOM * i / 8, 0, 0), (1, 0, 0), [(-0.02, 0.06), (0.02, 0.06)], SILVER, 8)
    k.box((BOOM - 0.02, 0, 0.05), (0.24, 0.18, 0.18), AMBER)
    k.box((BOOM + 0.10, 0, 0.10), (0.10, 0.28, 0.10), WHITE)
    # A shallow bowl, front and back
    n, rows, depth = 40, 6, 0.24
    base = 0.17
    for offset, order in ((0.0, 1), (0.012, -1)):
        verts, faces = [], []
        for i in range(rows + 1):
            r = DISH_R * max(i, 0.02) / rows
            verts += [(BOOM + r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n), base + offset + depth * (r / DISH_R) ** 2) for j in range(n)]
        for i in range(rows):
            for j in range(n):
                m = (j + 1) % n
                faces.append((i * n + j, i * n + m, (i + 1) * n + m, (i + 1) * n + j)[::-order])
        k.add(verts, faces, BLACK, True)
    k.rod([(BOOM, 0, base), (BOOM, 0, base + 0.34)], 0.018, WHITE, 6)
    k.turned((BOOM, 0, base + 0.30), (0, 0, 1), [(0, 0.05), (0.06, 0.05)], WHITE, 12)


def build(root):
    """Build the telescope under `root`, folded as it rode in the bay. animate.py places and moves it."""
    for o in [o for o in bpy.data.objects if o.name.startswith("Prop_Hubble")]:
        bpy.data.objects.remove(o)
    mats = materials()

    def make(shape, name, parent, location=(0, 0, 0)):
        k = Kit()
        shape(k)
        return k.object(name, mats, parent, location)
    hull = make(body, "Prop_Hubble", root)
    for side, name in ((1, "Left"), (-1, "Right")):
        w = make(wing, f"Prop_Hubble_Wing_{name}", hull, (WING_HINGE.x, side * WING_HINGE.y, 0))
        make(blanket, f"Prop_Hubble_Blanket_{name}", w)
    for side, name in ((1, "Top"), (-1, "Bottom")):
        make(antenna, f"Prop_Hubble_Antenna_{name}", hull, (ANTENNA_HINGE.x, 0, side * ANTENNA_HINGE.z))
    return hull


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=BLEND)
    build(bpy.data.objects["Orbiter"])
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("Saved", BLEND)


if __name__ == "__main__":
    main()
