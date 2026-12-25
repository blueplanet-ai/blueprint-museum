"""
Build the 1903 Wright Flyer from the Smithsonian's scan, straightened and lightened.

    python scripts/build_model.py <work folder>      (after straighten.py and lighten.py)

Struts, fittings, castings, propellers and wires are the scan's own shapes. The cloth is a clean
grid laid over the scanned skins, so it can bend. The ribs, spars, flywheel, crankshaft, pistons,
chains, engine sprockets, rail, truck and sand are made here, sized from the scan and the photos.
Metres; X forward, Y to the pilot's left, Z up, origin on top of the launching rail.
Writes wright_flyer.blend; then run animate.py, export_web.py and the thumbnails.
"""

import math
import os
import sys

import bpy
import bmesh  # noqa: I001  (needs bpy first)
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapes as S  # noqa: E402

MODEL_DIR = os.path.dirname(HERE)
WORK = sys.argv[1]
RAW, LIGHT = np.load(os.path.join(WORK, "parts.npz")), np.load(os.path.join(WORK, "light.npz"))
RNG = np.random.default_rng(1903)

# ---- measured on the scan ----
RIBS = [-5.74, -5.30, -5.00, -4.69, -4.39, -4.08, -3.78, -3.47, -3.17, -2.87, -2.56, -2.25, -1.94, -1.64, -1.33,
        -1.02, -0.72, -0.42, -0.13, 0.14, 0.42, 0.73, 1.04, 1.35, 1.66, 1.97, 2.27, 2.54, 2.84, 3.15, 3.46, 3.76,
        4.07, 4.36, 4.67, 4.98, 5.28, 5.67]
ELEVATOR_RIBS = [-1.31, -0.985, -0.655, -0.325, 0.005, 0.335, 0.665, 0.995, 1.325]
RUDDER_RIBS = [0.54, 0.885, 1.23, 1.575, 1.92]
WING_JOINT, TIP = 2.44, 6.10
RUDDER_PIVOT, RUDDER_YAW = (-3.98, 0.04, 0), math.radians(10.55)     # the scan was caught mid-turn
ELEVATOR_PITCH = math.radians(14.9)                                  # and nose-up
HINGE = {"Lower": (1.73, 0, 0.777), "Upper": (1.75, 0, 1.379), "Link": (1.755, 0, 1.066)}
CRANK = np.array([-1.29, -0.6195, 0.8497])
SHAFT = np.array([1, 0, -0.02]) / math.hypot(1, 0.02)                # the airframe sits a degree nose-down
PROP_L, PROP_R = np.array([-1.285, 1.5768, 1.5673]), np.array([-1.3245, -1.609, 1.5698])
PROP_AXIS = np.array([1, 0, -0.0083])
CYLINDERS = (-0.795, -0.925, -1.055, -1.185)
THROW, ROD = 0.0508, 0.254
SAND = -0.0915


def crank_at(x):
    return CRANK + SHAFT * ((x - CRANK[0]) / SHAFT[0])


# ---------------------------------------------------------------- materials

def save_image(name, rgb):
    """rgb: (h, w, 3) in 0..1 display values. Kept as JPEG so the web file stays small."""
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(rgb[::-1], 0, 1)
    img.pixels.foreach_set(px.ravel())
    path = os.path.join(WORK, name + ".jpg")
    img.filepath_raw, img.file_format = path, 'JPEG'
    img.save(quality=88)
    bpy.data.images.remove(img)
    out = bpy.data.images.load(path)
    out.name = name
    out.pack()
    return out


def noise(h, w, cells_h, cells_w):
    """Smooth tiling noise, 0..1."""
    g = RNG.random((cells_h, cells_w))
    y, x = np.arange(h) * cells_h / h, np.arange(w) * cells_w / w
    y0, x0 = y.astype(int), x.astype(int)
    fy, fx = (y - y0)[:, None], (x - x0)[None]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = g[y0][:, x0], g[y0][:, (x0 + 1) % cells_w]
    c, d = g[(y0 + 1) % cells_h][:, x0], g[(y0 + 1) % cells_h][:, (x0 + 1) % cells_w]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def hexa(s):
    return np.array([int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def wood_image():
    h, w = 512, 1024
    grain = 0.55 * noise(h, w, 90, 5) + 0.3 * noise(h, w, 200, 9) + 0.15 * noise(h, w, 24, 3)
    streak = np.clip((noise(h, w, 60, 4) - 0.68) * 3, 0, 1)
    k = (0.88 + 0.24 * grain - 0.12 * streak)[..., None]
    return save_image("wood", hexa("#c4874a") * k + np.array([0, 0.01, 0.02]) * (1 - k))


def cloth_image(name, span, ribs, bars, w=2048, h=512):
    """Unbleached muslin with the ribs and spars showing faintly through it, sewn on the bias."""
    lo, hi = span
    s = lo + (np.arange(w) + 0.5) / w * (hi - lo)
    c = 1 - (np.arange(h) + 0.5) / h                       # the leading edge is at the top of the UV
    shade = np.zeros((h, w))
    for r in ribs:
        shade += 0.075 * np.exp(-((s - r) / 0.013) ** 2)[None] + 0.03 * np.exp(-((s - r) / 0.035) ** 2)[None]
    for at, half, k in bars:
        shade += k * np.exp(-((c - at) / half) ** 4)[:, None]
    blot = 0.06 * (noise(h, w, 6, 24) - 0.5) + 0.035 * (noise(h, w, 40, 160) - 0.5) + 0.02 * (RNG.random((h, w)) - 0.5)
    k = (1 - shade + blot)[..., None]
    return save_image(name, hexa("#e6dfcd") * k + np.array([0.0, -0.008, -0.022]) * shade[..., None] * 4)


def sand_image():
    n = 1024
    g = 0.5 * noise(n, n, 9, 9) + 0.3 * noise(n, n, 40, 40) + 0.2 * noise(n, n, 180, 180)
    k = (0.86 + 0.22 * g + 0.10 * (RNG.random((n, n)) - 0.5))[..., None]
    return save_image("sand", hexa("#b8a47c") * k)


MATS = {}


def material(name, color, rough, metal=0.0, image=None, double=False):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*linear(hexa(color)), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if image:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = image
        m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
    m.use_backface_culling = not double
    MATS[name] = m


def materials():
    wood = wood_image()
    material("Wood", "#c4874a", 0.5, image=wood)
    bars = [(0.0, 0.028, 0.05), (0.62, 0.022, 0.08)]
    material("Muslin_Upper", "#e6dfcd", 0.92, image=cloth_image("muslin_upper", (-6.2, 6.1), RIBS, bars, 4096))
    material("Muslin_Tail", "#e6dfcd", 0.92, image=cloth_image("muslin_tail", (-1.83, 1.83), ELEVATOR_RIBS,
                                                               [(0.0, 0.03, 0.05), (0.62, 0.022, 0.07)], 1024, 256))
    material("Muslin_Rudder", "#e6dfcd", 0.92, image=cloth_image("muslin_rudder", (0.18, 2.32), RUDDER_RIBS,
                                                                 [(0.0, 0.05, 0.05)], 1024, 256))
    material("Black_Enamel", "#17181b", 0.28)
    material("Black_Iron", "#26272a", 0.55, 0.4)
    material("Steel", "#8b8d8f", 0.42, 0.9)
    material("Flywheel_Steel", "#7d7a7c", 0.5, 0.85)
    material("Chain_Steel", "#9a8f88", 0.45, 0.7)
    material("Wire", "#8d9093", 0.4, 0.8)
    material("Propeller_Paint", "#b9bfbb", 0.45, 0.25)
    material("Rubber_Black", "#1d1d1f", 0.6)
    material("Rubber_Yellow", "#c99a2e", 0.6)
    material("Rubber_Tan", "#c08a5c", 0.65)
    material("Brass", "#a98a4a", 0.38, 0.85)
    material("Cradle_Cloth", "#b38c40", 0.9)
    material("Aluminium", "#a9abad", 0.4, 0.85)
    material("Rail_Wood", "#b98a55", 0.75, image=wood)
    material("Sand", "#cdb892", 1.0, image=sand_image())


# ---------------------------------------------------------------- objects

COL = None


def put(name, v, f, mat, uv=None, smooth=35, parent=None):
    """Make an object. uv: one per vertex, or None for wood grain laid along each piece."""
    m = bpy.data.meshes.new(name)
    m.from_pydata(np.asarray(v, float).tolist(), [], [list(map(int, q)) for q in f])
    m.validate()
    if not name.startswith("Env_") and any(len(q) > 3 for q in f):    # shapes made here: turn every face outwards
        b = bmesh.new()
        b.from_mesh(m)
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        b.to_mesh(m)
        b.free()
    m.materials.append(MATS[mat])
    if uv is not None:
        lay = m.uv_layers.new(name="UVMap")
        idx = np.empty(len(m.loops), int)
        m.loops.foreach_get("vertex_index", idx)
        lay.data.foreach_set("uv", np.asarray(uv, float)[idx].ravel())
    if smooth:
        m.polygons.foreach_set("use_smooth", np.ones(len(m.polygons), bool))
        if smooth < 180:
            m.set_sharp_from_angle(angle=math.radians(smooth))
    o = bpy.data.objects.new(name, m)
    COL.objects.link(o)
    if parent:
        o.parent = bpy.data.objects[parent]
        o.matrix_parent_inverse = o.parent.matrix_world.inverted()
    return o


def grain(v):
    """Wood grain runs along the piece: u along its longest direction, v across it."""
    c = v - v.mean(0)
    _, _, ax = np.linalg.svd(c[:: max(1, len(c) // 2000)], full_matrices=False)
    k = RNG.random(2)
    p = c @ ax.T
    return np.c_[p[:, 0] / 1.1 + k[0], (p[:, 1] + 0.7 * p[:, 2]) / 0.16 + k[1]]


def put_wood(name, meshes, parent=None, smooth=35):
    uv = np.concatenate([grain(np.asarray(v, float)) for v, _ in meshes])
    v, f = S.join(meshes)
    return put(name, v, f, "Wood", uv, smooth, parent)


def hinge(name, loc, parent=None, tilt=0.0):
    """An empty that parts turn on; tilt leans its X axis nose-down to line up with a shaft."""
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.1
    COL.objects.link(e)
    e.location = loc
    e.rotation_euler[1] = tilt
    if parent:
        e.parent = bpy.data.objects[parent]
        e.location = np.asarray(loc, float) - np.array(e.parent.matrix_world.translation)
    bpy.context.view_layer.update()
    return e


KEYS = {k.split("|")[0]: k[:-1] for k in LIGHT.files if k.endswith("V")}
LABEL = {i: k.split("|")[1] for i, k in KEYS.items()}
used = set()


def light(i):
    used.add(i)
    return LIGHT[KEYS[i] + "V"].astype(float), LIGHT[KEYS[i] + "F"]


def reach(i):
    v = LIGHT[KEYS[i] + "V"]
    return v.min(0), v.max(0)


def warp(v):
    """How far each point of a wing moves at full roll right: nothing at the front spar or inboard."""
    out = np.clip((np.abs(v[:, 1]) - WING_JOINT) / (TIP - WING_JOINT), 0, None)
    back = np.clip((-0.42 - v[:, 0]) / 1.98, 0, None)
    return -np.sign(v[:, 1]) * out * back * 0.19


def warpable(o, extra=None):
    """Shape key: 1 rolls right (left wing's back edge down, right wing's up), -1 rolls left."""
    v = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    o.shape_key_add(name="Basis")
    k = o.shape_key_add(name="Warp")
    w = v.copy()
    w[:, 2] += warp(v)
    if extra is not None:
        w += extra(v)
    k.data.foreach_set("co", w.ravel())
    k.slider_min, k.slider_max = -1, 1
    k.value = 0


# ---------------------------------------------------------------- parts

def stations(lo, hi, step, tip=0.32, tight=9):
    """Even steps along a surface, closing up where the tips round off."""
    q = 1 - np.cos(np.linspace(0, math.pi / 2, tight))
    ends = tip * q
    return np.r_[lo + 0.004 + ends[:-1], np.arange(lo + tip, hi - tip, step), (hi - 0.004 - ends)[::-1]]


def inner(top, bottom, inset):
    """The wooden frame's outline, just inside the cloth."""
    mid = (top[:, 1] + bottom[:, 1]) / 2
    half = np.maximum((top[:, 1] - bottom[:, 1]) / 2 - inset, 0.002)
    return np.c_[top[:, 0], mid + half], np.c_[bottom[:, 0], mid - half]


def wing(name, key):
    v, f = RAW[key + "V"].astype(float), RAW[key + "F"]
    cut = S.Cutter(v, f)
    lo, hi = v[:, 1].min(), v[:, 1].max()
    s = stations(lo, hi, 0.04)
    top, bottom = S.cloth(cut, s)
    gv, gf, uv = S.cloth_mesh(top, bottom, s)
    uv = np.c_[(uv[:, 0] + 6.2) / 12.3, 1 - uv[:, 1]]
    o = put(f"Wing_Fabric_{name}", gv, gf, "Muslin_Upper", uv, 180)
    warpable(o)

    # Ribs: two bent ash strips with small blocks between them, from the front spar to the back edge
    share = np.linspace(0.03, 0.98, 24)
    meshes = []
    for r in [x for x in RIBS if lo + 0.2 < x < hi - 0.2]:
        t, b = inner(*cut.profile(r, np.r_[0, share, 1]), 0.0065)
        t, b = t[1:-1], b[1:-1]
        for line, sign in ((t, -1), (b, 1)):
            mid = np.c_[line[:, 0], np.full(len(line), r), line[:, 1] + sign * 0.003]
            meshes.append(S.sweep(mid, [(-0.012, -0.003), (0.012, -0.003), (0.012, 0.003), (-0.012, 0.003)]))
        for k in (4, 7, 10, 13, 17, 19, 21):
            if t[k, 1] - b[k, 1] > 0.016:
                c = t[k, 0]
                meshes.append(S.box((c - 0.03, r - 0.006, b[k, 1] + 0.005), (c + 0.03, r + 0.006, t[k, 1] - 0.005)))
    warpable(put_wood(f"Wing_Ribs_{name}", meshes))

    # Spars: the front one is the rounded leading edge; the rear one sits under the rear struts
    front, rear, wire = [], [], []
    for y in np.r_[lo + 0.45, np.arange(-5.7, 5.71, 0.3), hi - 0.45]:
        prof_t, prof_b = cut.profile(y, [0, 0.016, 0.63, 0.985, 1])
        front.append((prof_t[0, 0] - 0.036, y, (prof_t[1, 1] + prof_b[1, 1]) / 2))
        rear.append((prof_t[2, 0], y, (prof_t[2, 1] + prof_b[2, 1]) / 2))
        wire.append((prof_t[4, 0] + 0.006, y, prof_t[4, 1]))
    nose = [(0.018, -0.013), (0.018, 0.013), (-0.008, 0.013), (-0.016, 0.008), (-0.020, 0), (-0.016, -0.008), (-0.008, -0.013)]
    nose = [(-a, b) for a, b in nose][::-1]
    if np.cross([0, 0, 1.0], [0, 1.0, 0])[0] > 0:            # which way the sweep's side axis points
        nose = [(-a, b) for a, b in nose][::-1]
    spar = [(-0.024, -0.014), (0.024, -0.014), (0.024, 0.014), (-0.024, 0.014)]
    warpable(put_wood(f"Wing_Spars_{name}", [S.sweep(front, nose), S.sweep(rear, spar)]))
    v2, f2 = S.tube(wire, 0.0018, 5)
    warpable(put(f"Wing_Edge_Wire_{name}", v2, f2, "Wire"))


def elevator():
    for name, key in (("Lower", "192|Elevator_Surfaces|"), ("Upper", "193|Elevator_Surfaces|")):
        v = S.turn(RAW[key + "V"].astype(float), (0, 1, 0), ELEVATOR_PITCH, HINGE[name])
        cut = S.Cutter(v, RAW[key + "F"])
        lo, hi = v[:, 1].min(), v[:, 1].max()
        s = stations(lo, hi, 0.055, 0.5, 12)
        top, bottom = S.cloth(cut, s, 18)
        gv, gf, uv = S.cloth_mesh(top, bottom, s)
        hinge(f"Hinge_Elevator_{name}", HINGE[name], "Flyer")
        put(f"Elevator_{name}_Fabric", gv, gf, "Muslin_Tail", np.c_[(uv[:, 0] + 1.83) / 3.66, 1 - uv[:, 1]], 180,
            f"Hinge_Elevator_{name}")
        meshes = []
        for r in ELEVATOR_RIBS:
            t, _ = cut.profile(r, np.linspace(0, 1, 14))
            meshes.append(S.sweep(np.c_[t[1:-1, 0], np.full(12, r), t[1:-1, 1] - 0.004],
                                  [(-0.009, -0.002), (0.009, -0.002), (0.009, 0.002), (-0.009, 0.002)]))
        for k, back, r in ((0.02, -0.010, 0.0062), (0.62, 0, 0.0028), (0.985, 0.008, 0.0035)):
            line = []
            for y in np.linspace(lo + 0.3, hi - 0.3, 40):
                t, b = cut.profile(y, [0, k, 1])
                line.append((t[1, 0] + back, y, (t[1, 1] + b[1, 1]) / 2))
            meshes.append(S.tube(line, r, 7))
        put_wood(f"Elevator_{name}_Frame", meshes, f"Hinge_Elevator_{name}")
    hinge("Hinge_Elevator_Link", HINGE["Link"], "Flyer")
    link = np.array(HINGE["Link"])

    # The posts join the swinging link to both surfaces, so each end follows its own part
    ends = {"Rear": np.array([1.352, 0, 0.92]), "Front": np.array([1.915, 0, 1.13])}
    long = {"Rear": 0.30, "Front": 0.30}

    def follow(v, which, angle):
        away = np.abs(v[:, 2] - ends[which][2])
        far = v[away > away.max() - 0.02].mean(0)[None]            # where this post meets the surface
        t = np.clip(away / long[which], 0, 1)[:, None]
        near = S.turn(ends[which][None], (0, 1, 0), angle, link) - ends[which]
        end = S.turn(far, (0, 1, 0), angle, HINGE["Upper" if far[0, 2] > ends[which][2] else "Lower"]) - far
        return v + near * (1 - t) + end * t
    groups = {"Link": [], "Rear": [], "Front": []}
    steel = {"Link": [], "Rear": [], "Front": []}
    for i in KEYS:
        lo, hi = reach(i)
        c, size = (lo + hi) / 2, (hi - lo).max()
        if LABEL[i] == "Elevator_Strut_Brackets":
            if i in ("027", "028", "033", "034", "043", "044"):
                continue                                              # on the fixed posts
            which = "Rear" if c[0] < 1.6 else "Front"
        elif LABEL[i] == "Frame" and c[0] > 1.3 and hi[0] > 1.33 and lo[0] > 1.3 and i not in FIXED_FRONT:
            which = "Rear" if hi[0] < 1.4 else "Front" if lo[0] > 1.895 and hi[2] - lo[2] > 0.1 else "Link"
        else:
            continue
        scan, f = light(i)
        v = scan
        if which == "Link":
            v = S.turn(v, (0, 1, 0), ELEVATOR_PITCH, link)
        else:
            v = follow(v, which, ELEVATOR_PITCH)
        (groups if size > 0.09 and LABEL[i] == "Frame" else steel)[which].append(((v, f), scan))
    for k in groups:
        hang = "Hinge_Elevator_Link" if k == "Link" else None
        made = [(put_wood(f"Elevator_Struts_{k}", [m for m, _ in groups[k]], hang), groups[k])]
        if steel[k]:
            made.append((put(f"Elevator_Fittings_{k}", *S.join([m for m, _ in steel[k]]), "Black_Iron", parent=hang), steel[k]))
        for o, pieces in made if k != "Link" else []:
            # Shape keys: the posts with the elevator 13 degrees down and up
            o.shape_key_add(name="Basis")
            for name, a in (("Down", 13), ("Up", -13)):
                key = o.shape_key_add(name=name)
                key.data.foreach_set("co", np.concatenate([follow(q, k, ELEVATOR_PITCH + math.radians(a)) for _, q in pieces]).ravel())


FIXED_FRONT = ("119", "126", "127", "128", "129", "141", "142", "143", "082", "182")


def rudder():
    hinge("Hinge_Rudder", RUDDER_PIVOT[:2] + (1.2,), "Flyer")
    straight = lambda v: S.turn(v, (0, 0, 1), RUDDER_YAW, RUDDER_PIVOT)  # noqa: E731
    for name, key in (("Left", "254|Rudder_Air_Surfaces|"), ("Right", "255|Rudder_Air_Surfaces|")):
        v = straight(RAW[key + "V"].astype(float))[:, [0, 2, 1]]
        cut = S.Cutter(v, RAW[key + "F"])
        lo, hi = v[:, 1].min(), v[:, 1].max()
        s = stations(lo, hi, 0.07, 0.35, 10)
        top, bottom = S.cloth(cut, s, 14)
        gv, gf, uv = S.cloth_mesh(top, bottom, s)
        put(f"Rudder_{name}_Fabric", gv[:, [0, 2, 1]], gf, "Muslin_Rudder",
            np.c_[(uv[:, 0] - 0.18) / 2.14, 1 - uv[:, 1]], 180, "Hinge_Rudder")
        meshes = []
        for r in RUDDER_RIBS:
            t, b = cut.profile(r, np.linspace(0, 1, 8))
            m = (t + b) / 2
            meshes.append(S.sweep(np.c_[m[1:-1, 0], m[1:-1, 1], np.full(6, r)],
                                  [(-0.0015, -0.009), (0.0015, -0.009), (0.0015, 0.009), (-0.0015, 0.009)]))
        for k, back in ((0.02, -0.004), (0.98, 0.004)):
            line = []
            for z in np.linspace(lo + 0.35, hi - 0.35, 24):
                t, b = cut.profile(z, [0, k, 1])
                line.append((t[1, 0] + back, (t[1, 1] + b[1, 1]) / 2, z))
            meshes.append(S.tube(line, 0.0045, 7))
        put_wood(f"Rudder_{name}_Frame", meshes, "Hinge_Rudder")
    wood, iron = [], []
    for i in KEYS:
        if LABEL[i] == "Rudder_Strut_and_Support_Assy" and i not in ("262", "263"):
            lo, hi = reach(i)
            v, f = light(i)
            (wood if (hi - lo).max() > 0.1 else iron).append((straight(v), f))
    put_wood("Rudder_Struts", wood, "Hinge_Rudder")
    put("Rudder_Fittings", *S.join(iron), "Black_Iron", parent="Hinge_Rudder")
    put_wood("Frame_Rudder_Supports", [light("262"), light("263")])
    put("Frame_Rudder_Pivot", *light("279"), "Black_Iron")


def structure():
    # Struts between the wings, with their hook-and-eye fittings
    wood, iron = [], []
    for i in KEYS:
        if LABEL[i] == "Wing_Struts":
            lo, hi = reach(i)
            v, f = light(i)
            if hi[2] - lo[2] < 0.8:
                iron.append((v, f))
                continue
            z = v[f][:, :, 2].mean(1)                       # the hooks at both ends are part of the scan piece
            iron.append(split(v, f, (z < lo[2] + 0.05) | (z > hi[2] - 0.05)))
            wood.append(strut(i))
    warpable(put_wood("Wing_Struts_Spruce", wood))
    warpable(put("Wing_Strut_Fittings", *S.join(iron), "Black_Iron"))

    # Bracing wires; the rudder lines ease back to centre with the rudder
    warpable(put("Wires_Bracing", *S.join([light("276"), light("277"), light("278")]), "Wire", smooth=60))
    warpable(put("Wires_Warp_Control", *S.join([light(i) for i in ("010", "011", "012", "013", "016", "017")]), "Wire", smooth=60))
    lines = []
    for i in ("014", "015"):
        v, f = light(i)
        k = np.clip((-1.8 - v[:, :1]) / 2.0, 0, 1)
        lines.append((v * (1 - k) + S.turn(v, (0, 0, 1), RUDDER_YAW, RUDDER_PIVOT) * k, f))
    o = put("Wires_Rudder_Control", *S.join(lines), "Wire", smooth=60)
    warpable(o, lambda v: rudder_pull(v))

    # Skids, outriggers and booms
    wood, iron = [], []
    for i in KEYS:
        if LABEL[i] == "Frame" and i not in used and i not in ("142", "126", "127", "128", "141"):
            lo, hi = reach(i)
            size = (hi - lo).max()
            (iron if size < 0.075 else wood).append((i, light(i)))
    skids = [m for i, m in wood if i in ("083", "084", "085")]
    put_wood("Frame_Skids", skids)
    put_wood("Frame_Rudder_Booms", [m for i, m in wood if i == "125"])
    put_wood("Frame_Outriggers", [m for i, m in wood if i not in ("083", "084", "085", "125")])
    put("Frame_Fittings", *S.join([m for _, m in iron]), "Black_Iron")
    put("Frame_Elevator_Fittings", *S.join([light(i) for i in ("027", "028", "033", "034", "043", "044")]), "Black_Iron")
    put("Frame_Front_Roller", *S.join([light(i) for i in ("126", "127", "128", "141")]), "Steel")


def rudder_pull(v):
    """The rudder lines follow the rudder: 12 degrees at full roll."""
    k = np.clip((-1.8 - v[:, :1]) / 2.0, 0, 1)
    return (S.turn(v, (0, 0, 1), math.radians(12), RUDDER_PIVOT) - v) * k


def controls():
    # The hip cradle slides sideways; the pad is on the uprights and seat, the board under it is bare
    hinge("Slide_Cradle", (-0.87, 0.505, 0.72), "Flyer")
    v, f = light("229")
    z = v[f].mean(1)
    base = z[:, 2] < 0.70
    outer = (z[:, 1] < 0.21) | (z[:, 1] > 0.80)
    pick = base | outer
    for name, keep, mat in (("Controls_Cradle_Board", pick, "Wood"), ("Controls_Cradle_Pad", ~pick, "Cradle_Cloth")):
        idx, new = np.unique(f[keep], return_inverse=True)
        if mat == "Wood":
            put_wood(name, [(v[idx], new.reshape(-1, 3))], "Slide_Cradle")
        else:
            put(name, v[idx], new.reshape(-1, 3), mat, parent="Slide_Cradle")
    put("Controls_Cradle_Irons", *S.join([light("230"), light("232")]), "Black_Iron", parent="Slide_Cradle")
    put_wood("Controls_Foot_Rest", [light("231")])
    put("Controls_Bellcranks", *S.join([light(i) for i in ("219", "228", "233", "324")]), "Black_Iron")
    # Elevator lever, its cross shaft and the two drums
    lo, hi = reach("020")
    axis = ((lo + hi) / 2)
    hinge("Hinge_Elevator_Lever", axis, "Flyer")
    put_wood("Controls_Elevator_Lever", [light("023")], "Hinge_Elevator_Lever")
    put_wood("Controls_Elevator_Shaft", [light("020"), light("024")], "Hinge_Elevator_Lever")
    put("Controls_Elevator_Shaft_Fittings", *S.join([light(i) for i in ("021", "022", "025", "026")]), "Black_Iron")
    put_wood("Elevator_Drum", [light("142")], "Hinge_Elevator_Link")
    put("Wires_Elevator_Control", *S.join([light("018"), light("019")]), "Wire", smooth=60)


def above_wing(p):
    """Height of points over the lower wing's upper face."""
    maps = np.load(os.path.join(WORK, "wings.npz"))
    i = np.clip(np.rint(-p[:, 1] / 0.0254 - maps["x"][0]).astype(int), 0, len(maps["x"]) - 1)
    j = np.clip(np.rint(p[:, 0] / 0.0254 - maps["y"][0]).astype(int), 0, len(maps["y"]) - 1)
    return p[:, 2] - (np.nan_to_num(maps["lower_top"][i, j], nan=-164.0) + 188.2) * 0.0254


def strut(i):
    """A wing strut lofted through sections of the scan, so that its taper stays smooth."""
    v = RAW[KEYS[i] + "V"].astype(float)
    cut = S.Cutter(v[:, [0, 2, 1]], RAW[KEYS[i] + "F"])
    lo, hi = v[:, 2].min() + 0.05, v[:, 2].max() - 0.05
    a = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    rings = []
    for z in np.linspace(lo, hi, 11):
        seg = cut.cut(z).reshape(-1, 2)
        mid, half = (seg.min(0) + seg.max(0)) / 2, np.ptp(seg, axis=0) / 2
        round_ = np.c_[np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.55, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.55]
        rings.append(np.c_[mid + round_ * half, np.full(len(a), z)])
    m = len(a)
    f = [[k * m + j, k * m + (j + 1) % m, (k + 1) * m + (j + 1) % m, (k + 1) * m + j] for k in range(len(rings) - 1) for j in range(m)]
    return np.concatenate(rings), f + [list(range(m)), list(range((len(rings) - 1) * m, len(rings) * m))]


def split(v, f, keep):
    idx, new = np.unique(f[keep], return_inverse=True)
    return v[idx], new.reshape(-1, 3)


def engine():
    put("Engine_Case", *light("048"), "Black_Enamel", smooth=40)
    used.update(("068", "069", "194", "195"))               # crank, flywheel and cam gear are rebuilt to turn
    put("Engine_Case_Bands", *S.join([light("079"), light("080")]), "Black_Enamel")
    put("Engine_Valve_Springs", *S.join([light(f"{i:03d}") for i in range(49, 57)] + [light("062"), light("066")]), "Steel")
    put("Engine_Valve_Boxes", *S.join([light(f"{i:03d}") for i in (*range(57, 62), 63, 64, 65, 67)]), "Black_Iron")
    put("Engine_Hose_Top", *light("047"), "Rubber_Yellow", smooth=60)
    put("Engine_Hose_Back", *light("045"), "Rubber_Black", smooth=60)
    put("Engine_Hose_Lower", *light("235"), "Rubber_Black", smooth=60)
    put("Engine_Pipe", *light("046"), "Black_Iron", smooth=60)
    put("Engine_Small_Parts", *S.join([light(f"{i:03d}") for i in (71, 72, 73, 74, 75, 76, 77, 78, 81)]), "Black_Iron")
    v, f = light("220")
    skid = above_wing(v[f].mean(1)) < 0.034
    put_wood("Engine_Magneto_Skids", [split(v, f, skid)])
    put("Engine_Magneto", *S.join([split(v, f, ~skid)] + [light(str(i)) for i in range(221, 228)]), "Black_Iron")

    # Camshaft and its sprocket, turned by the thin chain on the front of the engine
    lo, hi = reach("068")
    cam = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2])
    hinge("Spin_Cam", cam, "Flyer", math.atan(0.02))
    cv, cf = light("070")
    put("Engine_Camshaft", cv, cf, "Steel", parent="Spin_Cam")
    c2 = np.array([-0.7025, cam[1], cam[2]])
    put("Engine_Cam_Sprocket", *S.sprocket(18, 0.0335, 0.039, 0.004, 0.008, c2, SHAFT), "Chain_Steel", parent="Spin_Cam")

    # Flywheel, a solid disc with a heavy rim; crank, rods and pistons
    hinge("Spin_Crank", CRANK, "Flyer", math.atan(0.02))
    fw = [(-0.028, 0.012), (-0.028, 0.034), (-0.012, 0.036), (-0.010, 0.060), (-0.012, 0.150), (-0.026, 0.158), (-0.028, 0.188),
          (-0.024, 0.193), (0.024, 0.193), (0.028, 0.188), (0.026, 0.158), (0.010, 0.150), (0.008, 0.060), (0.012, 0.036),
          (0.020, 0.034), (0.020, 0.012)]
    put("Engine_Flywheel", *S.lathe(fw[::-1], crank_at(-1.292), SHAFT, 96), "Flywheel_Steel", parent="Spin_Crank", smooth=30)
    crank = []
    for a, b in ((-1.47, -1.215), (-1.155, -1.085), (-1.025, -0.955), (-0.895, -0.825), (-0.765, -0.690)):
        crank.append(S.lathe([(a, 0.0005), (a, 0.0145), (b, 0.0145), (b, 0.0005)][::-1], crank_at(0) * [0, 1, 1], SHAFT, 18))
    for n, x in enumerate(CYLINDERS):
        side = -1 if n in (0, 3) else 1                     # the outer two rise as the inner two fall
        pin = np.array([0, -side * THROW, 0])
        crank.append(S.lathe([(x - 0.020, 0.0005), (x - 0.020, 0.0135), (x + 0.020, 0.0135), (x + 0.020, 0.0005)][::-1],
                             crank_at(0) * [0, 1, 1] + pin, SHAFT, 16))
        for u in (x - 0.026, x + 0.026):
            c = crank_at(u)
            a, b = sorted((c[1], c[1] + pin[1]))
            crank.append(S.box((u - 0.007, a - 0.019, c[2] - 0.019), (u + 0.007, b + 0.019, c[2] + 0.019)))
        # rod and piston, drawn where the pin starts (outer pistons out, inner pistons back)
        c = crank_at(x)
        big = c + pin
        small = np.array([x, c[1] - side * THROW + ROD, c[2]])
        hinge(f"Slide_Piston_{n + 1}", small, "Flyer")
        hinge(f"Swing_Rod_{n + 1}", big, "Flyer")
        axis_y = np.array([0, 1.0, 0])
        put(f"Engine_Piston_{n + 1}", *S.lathe([(-0.045, 0.043), (-0.045, 0.0495), (0.050, 0.0495), (0.050, 0.001), (0.043, 0.001),
                                                (0.043, 0.043)][::-1], small, axis_y, 32), "Aluminium", parent=f"Slide_Piston_{n + 1}")
        rod = [S.tube([big + axis_y * 0.018, small - axis_y * 0.010], 0.0085, 10),
               S.lathe([(-0.017, 0.0138), (-0.017, 0.024), (0.017, 0.024), (0.017, 0.0138)][::-1], big, (1, 0, 0), 20),
               S.lathe([(-0.014, 0.001), (-0.014, 0.014), (0.014, 0.014), (0.014, 0.001)][::-1], small, (1, 0, 0), 16)]
        put(f"Engine_Rod_{n + 1}", *S.join(rod), "Steel", parent=f"Swing_Rod_{n + 1}")
    put("Engine_Crankshaft", *S.join(crank), "Steel", parent="Spin_Crank")
    # Cylinder barrels, cut open along the top so that the pistons show when the cover is off
    half = []
    for x in CYLINDERS:
        a = np.linspace(math.pi, 2 * math.pi, 21)
        ring = [(0.0545 * math.cos(q), 0.0545 * math.sin(q)) for q in a] + [(0.0510 * math.cos(q), 0.0510 * math.sin(q)) for q in a[::-1]]
        z = crank_at(x)[2]
        v = np.array([(x + u, y, z + w) for y in (-0.375, -0.225) for u, w in ring])
        m = len(ring)
        half.append((v, [[i, (i + 1) % m, m + (i + 1) % m, m + i] for i in range(m)]
                     + [[k + i, k + i + 1, k + m - 2 - i, k + m - 1 - i] for k in (0, m) for i in range(20)]))
    put("Engine_Cylinders", *S.join(half), "Black_Iron")
    return cam, c2


def link(pitch, width, height):
    """One chain link: two side plates that nest with the next link, and a roller on its pin."""
    n = 5
    out = []
    a = np.linspace(-math.pi / 2, math.pi / 2, n)
    ring = [(pitch / 2 + height / 2 * math.cos(q), height / 2 * math.sin(q)) for q in a]
    ring += [(-x, -z) for x, z in ring]
    m = len(ring)
    for side in (-1, 1):
        inner_, outer_ = side * width * 0.30, side * width * 0.46
        v = [(x, inner_ + (outer_ - inner_) * (0.5 + 0.35 * np.sign(x)) + o, z) for o in (-0.0011, 0.0011) for x, z in ring]
        f = [list(range(m))[::-1], list(range(m, 2 * m))] + [[i, (i + 1) % m, m + (i + 1) % m, m + i] for i in range(m)]
        out.append((v, f))
    r = height * 0.31
    v = [(pitch / 2 + r * math.cos(q), y, r * math.sin(q)) for y in (-width * 0.54, width * 0.54) for q in np.arange(6) * S.TAU / 6]
    f = [list(range(6)), list(range(6, 12))[::-1]] + [[i, 6 + i, 6 + (i + 1) % 6, (i + 1) % 6] for i in range(6)]
    out.append((v, f))
    v, f = S.join(out)
    return v, f


def leave(w, c, r, s):
    """Angle at which a chain running round a circle in sense s leaves it for the point w."""
    d = np.asarray(w)[1:] - c[1:]
    return math.atan2(d[1], d[0]) - s * math.acos(r / np.linalg.norm(d))


def arrive(w, c, r, s):
    d = np.asarray(w)[1:] - c[1:]
    return math.atan2(d[1], d[0]) + s * math.acos(r / np.linalg.norm(d))


def arc(c, r, a, b, s, x):
    while s * (b - a) < 0:
        b += s * S.TAU
    q = np.linspace(a, b, 40)
    return np.c_[np.full(40, x), c[1] + r * np.cos(q), c[2] + r * np.sin(q)]


def chain(name, c1, r1, out, c2, r2, sense, back, pitch, width, height, hidden=None, mat="Chain_Steel"):
    """
    A closed chain, running from circle 1 (turning +X) by the points `out` to circle 2 and home by
    `back`. The shape key "Step" moves every link to the next link's place, so running the key from 0
    to 1 over and over looks like a running chain.
    """
    a2, b2 = arrive(out[-1], c2, r2, sense), leave(back[0], c2, r2, sense)
    a1, b1 = arrive(back[-1], c1, r1, 1), leave(out[0], c1, r1, 1)
    path = np.concatenate([arc(c1, r1, a1, b1, 1, c1[0]), out, arc(c2, r2, a2, b2, sense, c2[0]), back])
    path = np.r_[path, path[:1]]
    length = S.along(path, [0])[1]
    n = round(length / pitch)
    p = length / n
    pins, _ = S.along(path, np.arange(n + 2) * p % length)
    lv, lf = link(pitch, width, height)

    def place(i):
        a, b = pins[i % n], pins[(i + 1) % n]
        t = (b - a) / np.linalg.norm(b - a)
        side = np.array([1.0, 0, 0]) - t * t[0]
        side /= np.linalg.norm(side)
        return (a + b) / 2 + lv @ np.stack([t, side, np.cross(t, side)])
    base, moved, faces, k = [], [], [], 0
    for i in range(n):
        q = (pins[i] + pins[(i + 1) % n]) / 2
        if hidden and hidden(q):
            continue
        base.append(place(i))
        moved.append(place(i + 1))
        faces += [[j + k for j in g] for g in lf]
        k += len(lv)
    o = put(name, np.concatenate(base), faces, mat, smooth=40)
    o.shape_key_add(name="Basis")
    key = o.shape_key_add(name="Step")
    key.data.foreach_set("co", np.concatenate(moved).ravel())
    print(name, n, "links,", len(base), "in view, pitch", round(p * 1000, 2), "mm")
    return n


def drive(cam, cam_sprocket):
    r8, r23 = 0.0254 / 2 / math.sin(math.pi / 8), 0.0254 / 2 / math.sin(math.pi / 23)
    for side, x in (("Left", -1.340), ("Right", -1.363)):
        put(f"Drive_Engine_Sprocket_{side}", *S.sprocket(8, r8 - 0.007, r8 + 0.004, 0.006, 0.013, crank_at(x), SHAFT),
            "Chain_Steel", parent="Spin_Crank", smooth=30)
    e = crank_at(-1.340)
    chain("Drive_Chain_Left", e, r8,
          [(-1.341, -0.30, 0.868), (-1.345, -0.2, 0.896), (-1.346, 0, 0.992), (-1.35, 0.1, 1.035), (-1.313, 0.8, 1.335), (-1.292, 1.2, 1.507)],
          PROP_L, r23, -1,
          [(-1.292, 1.4, 1.427), (-1.304, 1.0, 1.319), (-1.315, 0.6, 1.209), (-1.331, 0.0, 1.043), (-1.336, -0.2, 0.987)],
          0.0254, 0.017, 0.0155,
          lambda q: -0.10 < q[1] < (1.18 if q[2] > 1.22 + 0.34 * (q[1] - 0.4) + 0.02 else 1.34))
    e = crank_at(-1.363)
    chain("Drive_Chain_Right", e, r8,
          [(-1.356, -0.75, 1.0), (-1.348, -1.0, 1.189), (-1.334, -1.3, 1.432)], PROP_R, r23, 1,
          [(-1.329, -1.4, 1.314), (-1.352, -0.9, 0.997)], 0.0254, 0.017, 0.0155,
          lambda q: (-1.27 < q[1] < -0.96) if q[2] > 0.9 - 0.70 * (q[1] + 0.75) + 0.02 else (-1.34 < q[1] < -0.93))
    c1 = crank_at(-0.7025)
    r9, r18 = 0.0127 / 2 / math.sin(math.pi / 9), 0.0127 / 2 / math.sin(math.pi / 18)
    put("Engine_Timing_Sprocket", *S.sprocket(9, r9 - 0.0035, r9 + 0.002, 0.004, 0.012, c1, SHAFT), "Chain_Steel", parent="Spin_Crank")
    d = cam_sprocket[1:] - c1[1:]
    ang = math.atan2(d[1], d[0])
    off = math.asin((r18 - r9) / np.linalg.norm(d))
    # outer tangents: leaving circle 1 below, back over the top
    def tangent(s):
        q = ang + s * (math.pi / 2 + off)
        n = np.array([math.cos(q), math.sin(q)])
        a, b = c1[1:] + n * r9, cam_sprocket[1:] + n * r18
        return [(c1[0], *(a + (b - a) * k)) for k in (0.1, 0.9)]
    chain("Engine_Timing_Chain", c1, r9, tangent(-1), cam_sprocket, r18, 1, tangent(1)[::-1], 0.0127, 0.0075, 0.0085)

    for side, first, c, brace in (("Left", 196, PROP_L, range(199, 219)), ("Right", 240, PROP_R, range(240, 254))):
        hinge(f"Spin_Propeller_{side}", c, "Flyer", math.atan(0.0083))
        blade, gear, shaft = ("196", "198", "201") if side == "Left" else ("241", "242", "250")
        put(f"Propeller_{side}", *light(blade), "Propeller_Paint", parent=f"Spin_Propeller_{side}", smooth=60)
        put(f"Drive_Propeller_Sprocket_{side}", *light(gear), "Chain_Steel", parent=f"Spin_Propeller_{side}", smooth=30)
        put(f"Drive_Shaft_{side}", *S.join([light(shaft), light("200" if side == "Left" else "249")]), "Steel",
            parent=f"Spin_Propeller_{side}")
        used.update(("212", "213", "216", "217"))            # loose links of the scanned chains
        rest = [f"{i:03d}" for i in brace if f"{i:03d}" in KEYS and f"{i:03d}" not in used]
        put(f"Drive_Supports_{side}", *S.join([light(i) for i in rest if i != "211"]), "Black_Enamel", smooth=50)
    put("Drive_Chain_Tubes_Left", *light("211"), "Black_Enamel", smooth=50)
    put("Drive_Chain_Tubes_Right", *light("238"), "Black_Enamel", smooth=50)


def services():
    v, f = light("234")
    foot = above_wing(v[f].mean(1)) < 0.034
    put_wood("Cooling_Foot", [split(v, f, foot)])
    put("Cooling_Radiator", *split(v, f, ~foot), "Black_Enamel", smooth=40)
    put("Cooling_Tank", *light("236"), "Black_Enamel", smooth=40)
    put("Fuel_Tank", *S.join([light("183"), light("187"), light("188")]), "Black_Enamel", smooth=40)
    put("Fuel_Line", *S.join([light("189"), light("186")]), "Rubber_Tan", smooth=60)
    put("Fuel_Valve", *S.join([light("184"), light("185")]), "Black_Iron")
    put("Instruments_Anemometer", *S.join([light(f"{i:03d}") for i in range(0, 9)]), "Steel", smooth=40)
    put("Instruments_Stopwatch", *light("009"), "Brass")


def launch():
    """The Junction Railroad: four 15-foot two-by-fours on edge with a metal strip, and the truck."""
    wood, strip = [], []
    x0 = -3.6
    for k in range(4):
        a = x0 + k * 4.572
        wood.append(S.box((a + 0.004, -0.019, SAND + 0.002), (a + 4.568, 0.019, -0.002)))
        strip.append(S.box((a + 0.004, -0.0135, -0.002), (a + 4.568, 0.0135, 0.0)))
    for x in np.arange(x0 + 0.25, x0 + 18.2, 0.98):
        y = RNG.uniform(-0.04, 0.04)
        wood.append(S.box((x - 0.05, y - 0.32, SAND - 0.03), (x + 0.05, y + 0.32, SAND + 0.006)))
    o = put_wood("Launch_Rail", wood)
    o.data.materials[0] = MATS["Rail_Wood"]
    put("Launch_Rail_Strip", *S.join(strip), "Steel")
    # The truck: a plank across the rail under both skids, on two wheels made from bicycle hubs
    v = np.concatenate([LIGHT[KEYS[i] + "V"] for i in ("083", "084", "085")])
    near = v[(np.abs(v[:, 0] + 0.95) < 0.6) & (np.abs(np.abs(v[:, 1]) - 0.72) < 0.12)]
    top = float(near[:, 2].min()) if len(near) else 0.06
    print("skids sit", round(top * 1000), "mm above the rail")
    x = -0.95
    plank = [S.box((x - 0.12, -0.92, top - 0.024), (x + 0.12, 0.92, top)),
             S.box((x - 0.30, -0.075, top - 0.030), (x + 0.30, -0.045, top)), S.box((x - 0.30, 0.045, top - 0.030), (x + 0.30, 0.075, top))]
    hinge("Slide_Truck", (x, 0, 0))
    put_wood("Launch_Truck", plank, "Slide_Truck")
    hubs = []
    for u in (x - 0.215, x + 0.215):
        hubs.append(S.lathe([(-0.040, 0.004), (-0.040, 0.030), (-0.034, 0.030), (-0.030, 0.0235), (0.030, 0.0235), (0.034, 0.030),
                             (0.040, 0.030), (0.040, 0.004)][::-1], (u, 0, 0.0235), (0, 1, 0), 28))
        hubs.append(S.lathe([(-0.085, 0.0005), (-0.085, 0.005), (0.085, 0.005), (0.085, 0.0005)][::-1], (u, 0, 0.0235), (0, 1, 0), 10))
    put("Launch_Truck_Wheels", *S.join(hubs), "Steel", parent="Slide_Truck")


def sand():
    """A slab of the Kitty Hawk flats: almost level, wind-rippled, with softly rounded corners."""
    x0, x1, y1, corner = -7.4, 17.2, 7.9, 2.2
    nx, ny = 200, 130
    gx, gy = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny), indexing="ij")
    hx, hy = (x1 - x0) / 2, y1
    x, y = gx * hx, gy * hy
    # pull the grid's corners in to round them
    ix, iy = hx - corner, hy - corner
    dx, dy = np.abs(x) - ix, np.abs(y) - iy
    m = (dx > 0) & (dy > 0)
    q = np.maximum(dx, dy) / np.maximum(np.hypot(dx, dy), 1e-9)
    x = np.where(m, np.sign(x) * (ix + dx * q), x)
    y = np.where(m, np.sign(y) * (iy + dy * q), y)
    big = noise(nx, ny, 7, 5) - 0.5
    swell = np.clip((np.abs(y) - 1.0) / 5, 0, 1)
    ripple = np.sin((x * 0.8 + y * 0.35 + 1.3 * big) * 9) * 0.006 * np.clip(np.abs(y) - 0.4, 0, 1)
    z = SAND + 0.13 * big * swell + ripple
    top = np.stack([x + (x0 + x1) / 2, y, z], -1).reshape(-1, 3)
    grid = np.arange(nx * ny).reshape(nx, ny)
    f = np.stack([grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]], -1).reshape(-1, 4).tolist()
    rim = np.r_[grid[:, 0], grid[-1, 1:], grid[-2::-1, -1], grid[0, -2:0:-1]]
    k = len(rim)
    low = top[rim].copy()
    low[:, 2] = SAND - 0.32
    v = np.r_[top, top[rim], low]
    b = len(top)
    f += [[b + i, b + k + i, b + k + (i + 1) % k, b + (i + 1) % k] for i in range(k)]
    uv = np.r_[top[:, :2], np.c_[np.arange(k) * 0.12, np.zeros(k)], np.c_[np.arange(k) * 0.12, np.full(k, 0.32)]] / 3.1
    put("Env_Sand", v, f, "Sand", uv, 50)


def main():
    global COL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    COL = bpy.data.collections.new("Wright Flyer")
    scene.collection.children.link(COL)
    materials()
    hinge("Flyer", (0, 0, 0))
    wing("Upper", "190|upper|")
    wing("Lower", "191|lower|")
    elevator()
    rudder()
    controls()
    cam, sprocket_center = engine()
    drive(cam, sprocket_center)
    services()
    structure()
    launch()
    sand()
    flyer = bpy.data.objects["Flyer"]
    for o in COL.objects:                                # everything that flies hangs on one empty
        if o.parent is None and o is not flyer and not o.name.startswith(("Launch_", "Slide_Truck", "Env_")):
            o.parent = flyer
    left = sorted(set(KEYS) - used)
    print("pieces not used:", [(i, LABEL[i]) for i in left])
    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in COL.objects if o.type == 'MESH'}
    print("triangles:", sum(tris.values()), sorted(tris.items(), key=lambda t: -t[1])[:14])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODEL_DIR, "wright_flyer.blend"), compress=True)


main()
