"""
Build the Space Shuttle model from scratch and save it as space_shuttle.blend.

    blender -b --python-exit-code 1 -P scripts/build_model.py
    (or, with the `bpy` Python module: python scripts/build_model.py)

The orbiter's shape comes from tables measured on the Smithsonian's 3D scan of Discovery
(nose_scan.json, body_scan.json, wing_scan.json) and the numbers in shapes.py. Running it again rebuilds the whole scene, so edit the numbers there
and rerun rather than editing the mesh by hand. animate.py adds the timeline motion afterwards.

Blender axes: X toward the orbiter's nose, Y toward the left (port) wing, Z up. 1 unit = 1 m.
The orbiter stands on its landing gear at the origin; the launch stack is built beside it.
"""

import bisect
import functools
import json
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapes as S  # noqa: E402

MODEL_DIR = os.path.dirname(HERE)
BLEND = os.path.join(MODEL_DIR, "space_shuttle.blend")
NOSE_X = 18.52  # Blender X of the nose tip, so the orbiter is centered on the origin


# ------------------------------------------------------------------------------------------
# Small math helpers
# ------------------------------------------------------------------------------------------

def pchip(table):
    """Smooth, overshoot-free interpolation through (x, y) points (Fritsch-Carlson)."""
    xs = [p[0] for p in table]
    ys = [p[1] for p in table]
    n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1 = 2 * (xs[i + 1] - xs[i]) + (xs[i] - xs[i - 1])
            w2 = (xs[i + 1] - xs[i]) + 2 * (xs[i] - xs[i - 1])
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        if x <= xs[0]:
            return ys[0] + m[0] * (x - xs[0]) if n > 1 and False else ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(j for j in range(n - 1) if xs[j] <= x)
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1
        h10 = t ** 3 - 2 * t ** 2 + t
        h01 = -2 * t ** 3 + 3 * t ** 2
        h11 = t ** 3 - t ** 2
        return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1]
    return f


def lerp_table(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def L(x, y, z):
    """Drawing coordinates (aft from nose, port, up) to the orbiter's Blender coordinates."""
    return Vector((NOSE_X - x, y, z))


def srgb(r, g, b):
    def c(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (c(r), c(g), c(b), 1.0)


# ------------------------------------------------------------------------------------------
# Scene and materials
# ------------------------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, 720
    for name in ("Orbiter", "Stack", "Props", "Environment"):
        scene.collection.children.link(bpy.data.collections.new(name))


MATS = {}


def material(name, color, rough=0.7, metal=0.0, emission=None, strength=0.0, alpha=1.0, vcol=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emission:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        m.surface_render_method = 'BLENDED'
    if vcol:
        node = tree.nodes.new('ShaderNodeVertexColor')
        node.layer_name = "Color"
        tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    m.diffuse_color = color
    MATS[name] = m
    return m


def bsdf_of(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def make_materials():
    material("Tile_White", srgb(226, 224, 216), 0.8)  # LRSI and FRSI blankets on the upper surfaces
    material("Tile_Black", srgb(20, 20, 22), 0.85)  # HRSI tiles on the belly and leading areas
    material("RCC_Gray", srgb(72, 72, 74), 0.6)  # reinforced carbon-carbon nose cap and wing edges
    glass = material("Window", srgb(6, 8, 11), 0.12, 0.0, alpha=0.93)  # dark from outside, like the real panes
    bsdf_of(glass).inputs["Specular IOR Level"].default_value = 0.05
    material("Window_Frame", srgb(24, 24, 26), 0.8)
    bell = material("Thruster_Bell", srgb(110, 105, 97), 1.0, vcol=True)  # coated niobium, darker toward the throat
    bsdf_of(bell).inputs["Specular IOR Level"].default_value = 0.0  # or the sky would shine off its deepest wall
    material("Gear_Well", srgb(24, 25, 25), 0.9)
    material("Bay_Liner", srgb(176, 178, 180), 0.75)
    material("Radiator", srgb(214, 220, 228), 0.3, 0.35)
    material("Nozzle", srgb(150, 142, 132), 0.38, 0.8)
    material("Nozzle_Inside", srgb(40, 38, 36), 0.5, 0.6)
    chamber = material("Injector", srgb(14, 13, 12), 1.0)
    bsdf_of(chamber).inputs["Specular IOR Level"].default_value = 0.0
    material("Engine_Metal", srgb(120, 116, 110), 0.45, 0.85)
    material("Engine_Dark", srgb(52, 52, 54), 0.5, 0.5)
    material("Cabin_Wall", srgb(190, 192, 188), 0.8)
    material("Cabin_Panel", srgb(48, 50, 54), 0.6)
    material("Cabin_Screen", srgb(60, 110, 140), 0.3, 0.0, srgb(70, 140, 180), 0.6)
    material("Cabin_Seat", srgb(118, 112, 100), 0.8)
    material("Cabin_Locker", srgb(206, 206, 200), 0.7)
    material("Gear_Metal", srgb(185, 185, 188), 0.25, 0.9)
    finish = material("Gear_Finish", srgb(150, 150, 150), 0.6, vcol=True)  # everything painted on the gear: see PAINTS
    bsdf_of(finish).inputs["Specular IOR Level"].default_value = 0.2
    material("Arm_White", srgb(232, 230, 222), 0.8)
    material("Arm_Joint", srgb(70, 72, 76), 0.5, 0.4)
    material("Tank_Foam", srgb(196, 104, 46), 0.85)  # sprayed-on foam insulation
    material("Tank_Intertank", srgb(168, 96, 52), 0.8)
    material("Tank_Metal", srgb(150, 150, 150), 0.4, 0.7)
    material("Booster_White", srgb(232, 232, 228), 0.6)
    material("Booster_Dark", srgb(58, 58, 60), 0.6, 0.3)
    material("Power_Tank", srgb(205, 205, 200), 0.4, 0.5)
    material("Power_Cell", srgb(120, 124, 130), 0.5, 0.4)
    material("Plume_Core", srgb(255, 230, 190), 0.5, 0.0, srgb(255, 214, 150), 18.0)
    material("Plume_SRB", srgb(255, 200, 120), 0.5, 0.0, srgb(255, 176, 80), 14.0)
    material("Plume_Blue", srgb(150, 170, 255), 0.5, 0.0, srgb(160, 180, 255), 4.0, alpha=0.55)
    material("Smoke", srgb(205, 200, 192), 1.0)
    material("Pad_Concrete", srgb(150, 148, 140), 0.95)
    material("MLP_Steel", srgb(78, 80, 84), 0.7, 0.2)
    material("Trench", srgb(20, 20, 20), 1.0)
    material("Runway", srgb(92, 92, 90), 0.95)
    material("Runway_Paint", srgb(235, 235, 230), 0.8)
    material("Lakebed", srgb(172, 170, 164), 1.0)  # used as the factory apron at Palmdale
    material("Foil_Silver", srgb(205, 205, 210), 0.25, 1.0)
    material("Solar_Blue", srgb(32, 44, 92), 0.25, 0.4)
    material("Solar_Gold", srgb(150, 104, 52), 0.35, 0.5)
    material("ISS_White", srgb(225, 225, 222), 0.6)
    material("Chute", srgb(240, 236, 228), 0.9)
    material("Chute_Orange", srgb(230, 110, 40), 0.9)
    material("Earth", srgb(255, 255, 255), 0.6, vcol=True)
    material("Cone_White", srgb(236, 236, 234), 0.6)


# ------------------------------------------------------------------------------------------
# Mesh helpers
# ------------------------------------------------------------------------------------------

def new_object(name, verts, faces, mats, face_mats=None, collection="Orbiter", parent=None,
               origin=None, smooth_angle=35.0, solidify=0.0, rule=None, cuts=()):
    """Create a mesh object. verts are Blender-space Vectors (in the parent's space).
    origin moves the object's pivot (e.g. a hinge) without moving the geometry."""
    origin = Vector(origin) if origin is not None else Vector((0, 0, 0))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(Vector(v) - origin) for v in verts], [], faces)
    for m in mats:
        mesh.materials.append(MATS[m])
    if face_mats:
        for poly, mi in zip(mesh.polygons, face_mats):
            poly.material_index = mi
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    # Cut along tile-color boundaries first, so the colors change along clean lines.
    for axis, value in cuts:
        co = Vector((NOSE_X - value, 0, 0)) if axis == 'x' else Vector((0, value, 0)) if axis == 'y' else Vector((0, 0, value))
        no = Vector((1, 0, 0)) if axis == 'x' else Vector((0, 1, 0)) if axis == 'y' else Vector((0, 0, 1))
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co - origin, plane_no=no)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if rule is not None:
        for f in bm.faces:
            c = f.calc_center_median() + origin
            n = f.normal
            f.material_index = rule(to_drawing(c), Vector((-n.x, n.y, n.z)))
    limit = math.radians(smooth_angle)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces
            if a.normal.angle(b.normal, 0.0) > limit or a.material_index != b.material_index:
                e.smooth = False
        elif solidify:
            e.smooth = False  # a crisp rim, so the outer face isn't shaded as if it curled over
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.data.collections[collection].objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj.location = origin
    if solidify:
        mod = obj.modifiers.new("Shell", 'SOLIDIFY')
        mod.thickness = solidify
        mod.offset = -1.0
        mod.use_even_offset = True
        mod.use_rim = True
    return obj


def grid_faces(rows, cols, closed=True):
    """Quads joining `rows` rings of `cols` points each."""
    faces = []
    for r in range(rows - 1):
        for c in range(cols if closed else cols - 1):
            c2 = (c + 1) % cols
            faces.append((r * cols + c, r * cols + c2, (r + 1) * cols + c2, (r + 1) * cols + c))
    return faces


def loft(rings, cap_start=True, cap_end=True, closed=True):
    """Verts and faces for a tube through rings of equal length; a ring may be a single point."""
    n = max(len(r) for r in rings)
    verts, faces = [], []
    index = []
    for ring in rings:
        if len(ring) == 1:
            index.append([len(verts)] * n)
            verts.append(ring[0])
        else:
            index.append(list(range(len(verts), len(verts) + n)))
            verts.extend(ring)
    for a, b in zip(index, index[1:]):
        for c in range(n if closed else n - 1):
            c2 = (c + 1) % n
            quad = [a[c], a[c2], b[c2], b[c]]
            uniq = []
            for q in quad:
                if q not in uniq:
                    uniq.append(q)
            if len(uniq) >= 3:
                faces.append(tuple(uniq))
    if closed:
        if cap_start and len(set(index[0])) > 1:
            faces.append(tuple(reversed(index[0])))
        if cap_end and len(set(index[-1])) > 1:
            faces.append(tuple(index[-1]))
    return verts, faces


def lathe(profile, segments=32, base=Vector((0, 0, 0)), axis=Vector((0, 0, 1)), start_cap=True, end_cap=True):
    """Revolve [(r, h), ...] around `axis` through `base`."""
    axis = Vector(axis).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.x) < 0.9 else Vector((0, 1, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    rings = []
    for r, h in profile:
        c = Vector(base) + axis * h
        if r < 1e-6:
            rings.append([c])
        else:
            rings.append([c + (u * math.cos(2 * math.pi * k / segments) + v * math.sin(2 * math.pi * k / segments)) * r
                          for k in range(segments)])
    return loft(rings, start_cap, end_cap)


def box(cx, cy, cz, sx, sy, sz):
    """Axis-aligned box in Blender space: center and full sizes."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    v = [Vector((cx + dx * hx, cy + dy * hy, cz + dz * hz)) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return v, f


def combine(parts):
    """Join several (verts, faces[, material index]) parts into one vert/face/material list."""
    verts, faces, mats = [], [], []
    for part in parts:
        pv, pf = part[0], part[1]
        mi = part[2] if len(part) > 2 else 0
        off = len(verts)
        verts.extend(pv)
        for f in pf:
            faces.append(tuple(i + off for i in f))
            mats.append(mi)
    return verts, faces, mats


def transform(verts, matrix):
    return [matrix @ Vector(v) for v in verts]


def face_centers(verts, faces):
    out = []
    for f in faces:
        c = Vector((0, 0, 0))
        for i in f:
            c += Vector(verts[i])
        out.append(c / len(f))
    return out


def face_normals(verts, faces):
    out = []
    for f in faces:
        a, b, c = (Vector(verts[i]) for i in f[:3])
        n = (b - a).cross(c - a)
        out.append(n.normalized() if n.length > 1e-12 else Vector((0, 0, 1)))
    return out


# ------------------------------------------------------------------------------------------
# Orbiter: fuselage
# ------------------------------------------------------------------------------------------

# Tables measured on the Smithsonian's 3D scan of Discovery (see measure_body.py).
_BODY = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "body_scan.json")))


def body_table(name, row, col):
    """A value from one of body_scan.json's tables, between its rows and columns; beyond them its edge goes on."""
    t = _BODY[name]
    out = []
    for vals, v in ((t["rows"], row), (t["cols"], col)):
        v = min(max(v, vals[0]), vals[-1])
        i = max(0, min(len(vals) - 2, bisect.bisect_right(vals, v) - 1))
        out.append((i, (v - vals[i]) / (vals[i + 1] - vals[i])))
    (i, a), (j, b) = out
    g = t["values"]
    return (g[i][j] * (1 - b) + g[i][j + 1] * b) * (1 - a) + (g[i + 1][j] * (1 - b) + g[i + 1][j + 1] * b) * a


def smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


BODY_AXIS_Z = _BODY["upper"]["axis"][1]


def body_side(x, z):
    """Half width of the body at station x and height z, from the belly up to the bay doors' hinges."""
    if z > BODY_AXIS_Z:
        a = 90.0
        for _ in range(3):  # the table goes by angle
            a = math.degrees(math.atan2(body_table("upper", x, a) * math.sin(math.radians(a)), z - BODY_AXIS_Z))
        w = body_table("upper", x, a) * math.sin(math.radians(a))
    else:
        w = body_table("upper", x, 90.0)
    aft = smoothstep((x - 27.2) / 0.8)
    return w + (body_table("side", x, z) - w) * aft if aft else w


def body_corner(x):
    """(y, z) of the body's lower edge, where its side meets the underside."""
    y = body_side(x, body_table("under", x, 2.6))
    return y, body_table("under", x, y)


def add_panel_attribute(obj, fn):
    """Store fn(vertex) = (distance aft of a hinge line, span position, kind) for texture.py."""
    attr = obj.data.attributes.new("panel", 'FLOAT_VECTOR', 'POINT')
    for v, a in zip(obj.data.vertices, attr.data):
        a.vector = fn(v.co + obj.location)


# The nose and crew cabin, measured on the Smithsonian's scan (see measure_nose.py): distance from
# an axis inside the body to the skin, by station and angle from the top. From NOSE_BLEND to
# NOSE_END it is eased into the body's cross-section there, so the two parts meet exactly.
_NOSE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nose_scan.json")))
NOSE_BLEND, NOSE_END = 7.6, S.STATION_PAYLOAD_BAY[0]


def nose_axis_z(x):
    (x0, z0), (x1, z1) = _NOSE["axis"]
    return z0 + (z1 - z0) * min(max((x - x0) / (x1 - x0), 0.0), 1.0)


def nose_radius(x, angle):
    """Distance from the nose's axis to its skin at station x, `angle` degrees from the top."""
    out = scanned_radius(x, angle)
    if x > NOSE_BLEND:
        # The wing glove's root, about 118 degrees around, stays: the wing takes it over.
        glove = min(1.0, max(0.0, (22.0 - abs(abs(angle) - 122.0)) / 6.0))
        out += end_gap(round(abs(angle), 4)) * smoothstep((x - NOSE_BLEND) / (NOSE_END - NOSE_BLEND)) * (1.0 - glove)
    return out


@functools.lru_cache(maxsize=None)
def end_gap(angle):
    """How far the body's skin stands outside the nose table's at their joint."""
    c = nose_axis_z(NOSE_END)
    outline = [(math.degrees(math.atan2(y, z - c)), math.hypot(y, z - c)) for y, z in body_outline(NOSE_END, 60)]
    return lerp_table(outline, angle) - scanned_radius(NOSE_END, angle)


def scanned_radius(x, angle):
    """Distance from the nose's axis to its skin at station x, `angle` degrees from the top."""
    def weights(vals, v):  # four neighbors and their weights: a smooth (Catmull-Rom) curve through them
        i = max(0, min(len(vals) - 2, bisect.bisect_right(vals, v) - 1))
        t = min(max((v - vals[i]) / (vals[i + 1] - vals[i]), 0.0), 1.0)
        return i, (-0.5 * t + t * t - 0.5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3,
                   0.5 * t + 2 * t * t - 1.5 * t ** 3, -0.5 * t * t + 0.5 * t ** 3)
    xs, angles, r = _NOSE["x"], _NOSE["angle"], _NOSE["r"]
    i, wx = weights(xs, x)
    j, wa = weights(angles, abs(angle))
    last = len(angles) - 1
    mirror = lambda k: -k if k < 0 else 2 * last - k if k > last else k
    return sum(wx[m] * wa[n] * r[min(max(i - 1 + m, 0), len(xs) - 1)][mirror(j - 1 + n)]
               for m in range(4) for n in range(4))


def nose_point(x, angle, inset=0.0):
    """Drawing position (x, y, z) on the nose's skin; positive angles are to port."""
    r, t = nose_radius(x, angle) - inset, math.radians(angle)
    return Vector((x, r * math.sin(t), nose_axis_z(x) + r * math.cos(t)))


def nose_normal(x, angle):
    """Outward normal of the nose's skin there, in drawing axes."""
    a, b = nose_point(x + 0.04, angle) - nose_point(x - 0.04, angle), nose_point(x, angle + 1.5) - nose_point(x, angle - 1.5)
    n = b.cross(a).normalized()
    out = nose_point(x, angle) - Vector((x, 0, nose_axis_z(x)))
    return n if n.dot(out) > 0 else -n


def nose_section(x, n, inset=0.0):
    """Port half of the nose's cross-section as n + 1 (y, z) points, top to belly."""
    return [(max(p.y, 0.0), p.z) for p in (nose_point(x, 180.0 * k / n, inset) for k in range(n + 1))]


def body_roof(x, q=24, inset=0.0):
    """Port half of the roof, the payload bay door's arc, as q + 1 (y, z) points from the top to the hinge line."""
    zh = S.DOOR_HINGE[1] - BODY_AXIS_Z
    wide = body_side(x, S.DOOR_HINGE[1]) / body_side(min(x, 27.2), S.DOOR_HINGE[1])  # the aft body widens
    end = math.degrees(math.atan2(body_side(min(x, 27.2), S.DOOR_HINGE[1]), zh))
    out = []
    for k in range(q + 1):
        a = end * k / q
        r, t = body_table("upper", x, a) - inset, math.radians(a)
        out.append((r * math.sin(t) * wide, BODY_AXIS_Z + r * math.cos(t)))
    out[-1] = (body_side(x, S.DOOR_HINGE[1]) - inset, S.DOOR_HINGE[1])
    return out


def body_outline(x, q=14, inset=0.0):
    """Port half of the body's cross-section aft of the cabin as (y, z) points: the roof, down the side to a
    square lower edge, then in along the belly, which carries on from the wing's underside."""
    yc, zc = body_corner(x)
    zh = S.DOOR_HINGE[1]
    side = [zh + (zc - zh) * k / q for k in range(1, q + 1)]
    belly = [yc * (1 - k / q) for k in range(1, q + 1)]
    return (body_roof(x, q, inset) + [(body_side(x, z) - inset, max(z, zc + inset)) for z in side] +
            [(min(y, yc - inset), body_table("under", x, y) + inset) for y in belly])


def fuselage_profile(x, q=14, inset=0.0):
    """Cross-section at station x as (y, z) points, from the top centerline around the port side,
    under the belly and up the starboard side."""
    port = nose_section(x, 2 * q, inset) if x < NOSE_END - 1e-6 else body_outline(x, q, inset)
    return port + [(-y, z) for (y, z) in reversed(port[1:-1])]


FUSELAGE_CUTS = [('x', 0.55), ('x', 5.0), ('x', 6.2), ('x', 6.6), ('x', 12.9), ('z', 4.0), ('z', 5.95),
                 ('z', 6.25), ('z', 7.25), ('y', 2.0), ('y', -2.0)]


def fuselage_material(c, n):
    """Pick the tile color for a fuselage face from its drawing position (x, y, z) and normal."""
    x, y, z = c
    if x < 0.55:
        return 2  # RCC nose cap
    if n.z < -0.35:
        return 1  # belly
    if x < 6.2 and z < 6.25:
        return 1
    if 6.2 <= x < 12.9 and z < 5.95:
        return 1
    if 5.0 <= x <= 6.6 and z > 7.25 and abs(y) < 2.0:
        return 1  # dark frame around the windshield
    if z < 4.0:
        return 1
    if x > 31.4 and n.x > 0.7:
        return 1  # aft heat shield (n is in drawing axes: +x is aft)
    return 0


def to_drawing(v):
    return Vector((NOSE_X - v.x, v.y, v.z))


def closed_curve(points, spacing=0.03):
    """A smooth closed outline through the middle of each side of a (x, angle) polygon."""
    for _ in range(2):  # Chaikin's corner cutting
        points = [q for a, b in zip(points, points[1:] + points[:1])
                  for q in ((0.8 * a[0] + 0.2 * b[0], 0.8 * a[1] + 0.2 * b[1]),
                            (0.2 * a[0] + 0.8 * b[0], 0.2 * a[1] + 0.8 * b[1]))]
    out = []
    for a, b in zip(points, points[1:] + points[:1]):
        gap = (nose_point(*b) - nose_point(*a)).length
        steps = max(1, round(gap / spacing))
        out += [(a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps) for k in range(steps)]
    return out


def mirrored(outline):
    return [(x, -a) for x, a in reversed(outline)]


def window_outlines():
    """(x, angle) outlines of the cockpit's glass: port panes, their mirror images, the hatch window."""
    port = [closed_curve(w) for w in S.WINDOWS]
    cx, ca, hx, ha = S.HATCH_WINDOW
    hatch = [(cx + hx * math.cos(2 * math.pi * k / 28), ca + ha * math.sin(2 * math.pi * k / 28)) for k in range(28)]
    return port + [mirrored(w) for w in port] + [hatch]


def nose_thrusters():
    """(outline, center, way the nozzle points, depth) of each of the fourteen forward thrusters."""
    out = []
    for (cx, ca), hx, ha, skew, axis, depth in S.NOSE_THRUSTERS:
        ring = []
        for k in range(32):
            t = 2 * math.pi * k / 32
            ring.append((cx + hx * math.cos(t) + skew * ha * math.sin(t), ca + ha * math.sin(t)))
        out.append((ring, (cx, ca), Vector(axis), depth))
        if ca > 0:
            out.append((mirrored(ring), (cx, -ca), Vector((axis[0], -axis[1], axis[2])), depth))
    return out


def well_edge(x):
    """Angle of the nose wheel well's port edge at station x."""
    lo, hi = 100.0, 180.0
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if nose_point(x, mid).y > S.NOSE_WELL["y"] else (lo, mid)
    return lo


def well_stations(n=30):
    x0, x1 = S.NOSE_WELL["x0"], S.NOSE_WELL["x1"]
    return [x0 + (x1 - x0) * k / n for k in range(n + 1)]


def well_outlines():
    """The wheel well's opening in two halves, which meet along the belly's centerline (180 degrees)."""
    xs = well_stations()
    ends = [k / 12 for k in range(1, 12)]
    edges = [well_edge(x) for x in xs]
    half = list(zip(xs, edges))
    half += [(xs[-1], edges[-1] + (180.0 - edges[-1]) * t) for t in ends]
    half += [(x, 180.0) for x in reversed(xs)]
    half += [(xs[0], 180.0 + (edges[0] - 180.0) * t) for t in ends]
    return [half, mirrored(half)]


def in_outline(outline, x, angle):
    hit = False
    for (x0, a0), (x1, a1) in zip(outline, outline[1:] + outline[:1]):
        if (a0 > angle) != (a1 > angle) and x < x0 + (x1 - x0) * (angle - a0) / (a1 - a0):
            hit = not hit
    return hit


def nose_skin():
    """Verts and faces of the forward fuselage: a grid over (x, angle), with the windows, thrusters
    and wheel well cut out of it along their exact outlines."""
    xs = [0.05, 0.075, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    n = math.ceil((NOSE_END - 0.9) / 0.1)
    xs += [0.9 + (NOSE_END - 0.9) * k / n for k in range(1, n + 1)]
    step = 2.0
    angles = [-180.0 + step * k for k in range(int(360 / step) + 1)]
    outlines = window_outlines() + [t[0] for t in nose_thrusters()] + well_outlines()
    boxes = [(min(p[0] for p in o), max(p[0] for p in o), min(p[1] for p in o), max(p[1] for p in o)) for o in outlines]

    def cut(x, a):
        return any(x0 <= x <= x1 and a0 <= a <= a1 and in_outline(o, x, a)
                   for o, (x0, x1, a0, a1) in zip(outlines, boxes))
    # Grid cells an outline passes through, with a margin of one cell, are triangulated again.
    rows, cols = len(xs) - 1, len(angles) - 1
    touched = set()
    for o in outlines:
        for (x0, a0), (x1, a1) in zip(o, o[1:] + o[:1]):
            for t in (0.0, 0.25, 0.5, 0.75):
                i = bisect.bisect_right(xs, x0 + (x1 - x0) * t) - 1
                j = int((a0 + (a1 - a0) * t + 180.0) / step)
                touched |= {(i + di, j + dj) for di in (-1, 0, 1) for dj in (-1, 0, 1)
                            if 0 <= i + di < rows and 0 <= j + dj < cols}
    verts = [L(*nose_point(x, a)) for x in xs for a in angles]
    at = lambda i, j: i * len(angles) + j
    faces = [(at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)) for i in range(rows) for j in range(cols)
             if (i, j) not in touched and not cut((xs[i] + xs[i + 1]) / 2, (angles[j] + angles[j + 1]) / 2)]
    scale = 0.04  # degrees to about meters, so the triangles come out well shaped
    points, index, edges = [], {}, set()

    def point(x, a):
        key = (round(x, 6), round(a, 5))
        if key not in index:
            index[key] = len(points)
            points.append(Vector((x, a * scale)))
        return index[key]
    for i, j in sorted(touched):
        ring = [point(xs[i], angles[j]), point(xs[i], angles[j + 1]), point(xs[i + 1], angles[j + 1]), point(xs[i + 1], angles[j])]
        edges |= {tuple(sorted(e)) for e in zip(ring, ring[1:] + ring[:1])}
    for o in outlines:
        ring = [point(*p) for p in o]
        edges |= {tuple(sorted(e)) for e in zip(ring, ring[1:] + ring[:1])}
    pv, _, pf, *_ = delaunay_2d_cdt(points, sorted(edges), [], 0, 1e-6)
    base = len(verts)
    verts += [L(*nose_point(p.x, p.y / scale)) for p in pv]
    for tri in pf:
        cx, cy = sum(pv[k].x for k in tri) / 3, sum(pv[k].y for k in tri) / 3 / scale
        cell = (bisect.bisect_right(xs, cx) - 1, int((cy + 180.0) / step))
        if cell in touched and not cut(cx, cy):
            faces.append(tuple(base + k for k in tri))
    # A narrow lip reaches back under the next section's skin, so no gap shows at the joint.
    lip = len(verts)
    verts += [L(*(nose_point(NOSE_END, a, 0.012) + Vector((0.04, 0, 0)))) for a in angles]
    faces += [(at(rows, j), at(rows, j + 1), lip + j + 1, lip + j) for j in range(cols)]
    # close the front with the nose tip, and the back with a flat wall
    tip = len(verts)
    verts.append(L(0.038, 0.0, nose_axis_z(0.0)))
    faces += [(tip, at(0, j + 1), at(0, j)) for j in range(cols)]
    faces.append(tuple(lip + j for j in range(cols)))
    return verts, faces


def build_fuselage(root):
    q = 36
    # Forward fuselage: nose to the payload bay's forward bulkhead, closed, with its openings cut.
    v, f = nose_skin()
    new_object("Fuselage_Forward", v, f, ["Tile_White", "Tile_Black", "RCC_Gray"], parent=root, solidify=0.06,
               rule=fuselage_material)

    # Mid fuselage: the payload bay's sides and floor, open on top for the doors.
    x0, x1 = S.STATION_PAYLOAD_BAY
    xs = [x0 + (x1 - x0) * i / 18 for i in range(19)]
    rings = []
    for x in xs:
        lower = body_outline(x, q)[q:]  # from the hinge line down
        rings.append([L(x, y, z) for (y, z) in lower + [(-y, z) for (y, z) in reversed(lower[:-1])]])
    v, f = loft(rings, closed=False)
    new_object("Fuselage_Mid", v, f, ["Tile_White", "Tile_Black", "RCC_Gray"], parent=root, solidify=0.06,
               cuts=FUSELAGE_CUTS, rule=fuselage_material)

    # Aft fuselage: holds the main engines; closed by the back wall, which leans forward toward the top.
    def aft_ring(t):
        ring = []
        for k in range(3 * q + 1):
            x = x1 + 4.0 * t
            for _ in range(6):  # the point's own station depends on how high it is
                y, z = body_outline(x, q)[k]
                x = x1 + (lerp_table(S.BACK_WALL, z) - x1) * t
            ring.append(Vector((x, y, z)))
        return ring
    rings = [aft_ring(k / 14) for k in range(15)]
    v, f = loft([[L(*p) for p in ring] + [L(p.x, -p.y, p.z) for p in reversed(ring[1:-1])] for ring in rings],
                cap_start=False, cap_end=False)
    # The wall is a grid across the opening. It is set back around each engine, behind the heat shields.
    end = rings[-1]
    side, belly = end[:2 * q + 1], end[2 * q:]
    across = [1 - k / q for k in range(q)] + [0.0] + [-(k + 1) / q for k in range(q)]
    rows = [[Vector((p.x, p.y * c, p.z)) for c in across] for p in side[1:]]
    rows.append([Vector((p.x, p.y * g, p.z)) for g, p in [(1, p) for p in belly] + [(-1, p) for p in reversed(belly[:-1])]])
    axes = [engine_frame(exit_x, y, z, pitch, yaw).inverted() for _, y, z, exit_x, pitch, yaw in S.SSME]
    for row in rows[1:-1]:
        for p in row[1:-1]:
            r = min(math.hypot(m.x, m.y) for m in (a @ L(*p) for a in axes))
            p.x -= 0.8 * smoothstep((1.22 - r) / 0.14)
    o = len(v)
    v.append(L(*end[0]))
    v += [L(*p) for row in rows for p in row]
    n = len(across)
    f += [(o, o + 1 + j, o + 2 + j) for j in range(n - 1)]
    f += [tuple(o + 1 + i for i in face) for face in grid_faces(len(rows), n, closed=False)]
    new_object("Fuselage_Aft", v, f, ["Tile_White", "Tile_Black", "RCC_Gray"], parent=root, solidify=0.06,
               cuts=FUSELAGE_CUTS, rule=fuselage_material)

    # Payload bay doors: two halves of the roof arc, hinged at the sills.
    for side, sign in (("Port", 1), ("Starboard", -1)):
        rings = []
        for x in [x0 + (x1 - x0) * i / 18 for i in range(19)]:
            up = body_roof(x, 24)  # from top center to the port hinge
            rings.append([L(x, sign * y, z) for (y, z) in up])
        v, f = loft(rings, closed=False)
        obj = new_object(f"Doors_{side}", v, f, ["Tile_White"], parent=root, solidify=0.05,
                         origin=Vector((NOSE_X - (x0 + x1) / 2, sign * S.DOOR_HINGE[0], S.DOOR_HINGE[1])))
        # Radiator panels line the inside of the forward doors.
        rings = []
        for x in [x0 + 0.2 + (x0 + 9.2 - x0 - 0.2) * i / 8 for i in range(9)]:
            up = body_roof(x, 16, inset=0.08)[3:15]
            rings.append([L(x, sign * y, z) for (y, z) in up])
        v, f = loft(rings, closed=False)
        rad = new_object(f"Doors_{side}_Radiator", v, f, ["Radiator"], parent=obj, solidify=0.03,
                         origin=obj.location.copy())
        rad.location = Vector((0, 0, 0))  # a child of the door, sharing its hinge, so it opens with it


# ------------------------------------------------------------------------------------------
# Orbiter: wings, tail, pods, body flap
# ------------------------------------------------------------------------------------------

# The glove's leading edge, (y, x), eased in by 3 cm where it takes over from the nose's skin.
GLOVE_LE = [(y, x + 0.18 * min(1.0, max(0.0, (3.2 - y) / 0.25))) for y, x in _BODY["leading_edge"]]


def wing_le_x(y):
    if y < 5.9:
        return lerp_table(GLOVE_LE, y)
    return lerp_table(S.WING_LE, y)


def wing_le_y(x):
    """Span position of the leading edge at station x."""
    return lerp_table([(b, a) for a, b in GLOVE_LE], x)


def wing_te_x(y):
    (y0, x0), (y1, x1) = S.WING_TE_ROOT, S.WING_TE_TIP
    if y <= y0:
        return x0
    return x0 + (x1 - x0) * (y - y0) / (y1 - y0)


def elevon_hinge_x(y):
    """Drawing x of the elevon hinge line at span y: the elevons are 2.35 m deep inboard, 1.75 m at the tip."""
    chord = 2.35 - 0.6 * min(1.0, max(0.0, (y - 4.3) / 7.2))
    return wing_te_x(max(y, 2.65)) - chord


# Wing skin heights measured on the Smithsonian's 3D scan of Discovery (see wing_scan.json): upper
# and lower surface z at span y and chord fraction s. Inboard of the table's first row (inside the
# fuselage) the first row carries on.
_WING = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wing_scan.json")))


def wing_surface(y, s):
    """(upper z, lower z) of the wing skin at span y and chord fraction s (0 leading edge, 1 trailing)."""
    ys, ss = _WING["y"], _WING["s"]

    def frac(vals, v):
        v = min(max(v, vals[0]), vals[-1])
        i = max(0, min(len(vals) - 2, bisect.bisect_right(vals, v) - 1))
        return i, (v - vals[i]) / (vals[i + 1] - vals[i])
    i, fy = frac(ys, y)
    j, fs = frac(ss, s)
    out = []
    for key in ("top", "bottom"):
        g = _WING[key]
        a = g[i][j] * (1 - fs) + g[i][j + 1] * fs
        b = g[i + 1][j] * (1 - fs) + g[i + 1][j + 1] * fs
        out.append(a * (1 - fy) + b * fy)
    return tuple(out)


def wing_surface_at(x, y):
    """(upper z, lower z) of the wing skin at station x and span y."""
    yy = max(y, 2.8)
    xl, xt = wing_le_x(yy), wing_te_x(yy)
    outer = wing_surface(y, min(max((x - xl) / (xt - xl), 0.0), 1.0))
    grid = 1.0 - smoothstep((y - 4.3) / 0.7)  # toward the root, the tables of the body and wing together
    if not grid:
        return outer
    inner = body_table("over", x, y), body_table("under", x, y)
    if x < 20.5:  # close the glove's edge: rounded on top, and near the nose drawn out to a chine underneath
        d, sharp = max(wing_le_y(x) - y, 0.0), 1.0 - smoothstep((x - 9.5) / 6.5)
        top, under = (1.0 - min(d / r, 1.0) for r in (0.1, 0.1 + 0.12 * sharp))
        edge = sum(inner) / 2 + 0.06 * sharp
        inner = (edge + (inner[0] - edge) * math.sqrt(1 - top ** 2),
                 edge + (inner[1] - edge) * ((1 - under ** 1.5) * sharp + math.sqrt(1 - under ** 2) * (1 - sharp)))
    return tuple(a + (b - a) * grid for a, b in zip(outer, inner))


ELEVON_SPANS = ((4.3, 7.75), (7.75, 11.45))  # inboard and outboard elevon, span y in meters (texture.py)
RUDDER_Z = S.RUDDER_Z  # rudder/speed brake, height above the ground (texture.py)
RUDDER_HINGE_S = 0.65  # the rudder is the aft 35% of the fin's chord


def chord_stations(s_hinge, m_fwd, m_aft):
    """Chord fractions from the leading edge to the trailing edge with one station exactly on a hinge:
    m_fwd steps ahead of it (closer together near the leading edge), m_aft evenly behind it."""
    fwd = [s_hinge * (1 - math.cos(0.5 * math.pi * i / m_fwd)) for i in range(m_fwd + 1)]
    aft = [s_hinge + (1 - s_hinge) * i / m_aft for i in range(1, m_aft + 1)]
    return fwd + aft


def hinge(name, parent, pivot, axis, children, up=Vector((0, 0, 1))):
    """An empty on a hinge line, its local X along `axis`, that `children` swing with. Rotating its
    X euler turns them about the hinge; animate.py keys that for the Explore moving-part buttons."""
    x = Vector(axis).normalized()
    z = (Vector(up) - x * x.dot(up)).normalized()
    y = z.cross(x)
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = 'SINGLE_ARROW'
    empty.empty_display_size = 0.5
    bpy.data.collections["Orbiter"].objects.link(empty)
    empty.parent = parent
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = pivot
    empty.matrix_basis = m
    for c in children:
        basis = c.matrix_basis.copy()
        c.parent = empty
        c.matrix_parent_inverse = m.inverted()
        c.matrix_basis = basis
    return empty


def open_up(obj, cutters, wall=None):
    """Cut into a closed part: subtract each cutter (verts, faces) and leave the holes open, or close them
    with walls in the part's material number `wall`."""
    for v, f in cutters:
        mesh = bpy.data.meshes.new("cutter")
        mesh.from_pydata([tuple(p) for p in v], [], f)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        for _ in obj.data.materials:
            mesh.materials.append(None)
        mesh.materials.append(MATS["Gear_Well"])
        mesh.polygons.foreach_set("material_index", [len(obj.data.materials)] * len(mesh.polygons))
        cutter = bpy.data.objects.new("cutter", mesh)
        bpy.context.scene.collection.objects.link(cutter)
        cutter.parent = obj.parent
        mod = obj.modifiers.new("Opening", 'BOOLEAN')
        mod.operation, mod.solver, mod.object, mod.material_mode = 'DIFFERENCE', 'EXACT', cutter, 'TRANSFER'
        dg = bpy.context.evaluated_depsgraph_get()
        cut = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
        obj.modifiers.remove(mod)
        old, obj.data = obj.data, cut
        bpy.data.meshes.remove(old)
        bpy.data.objects.remove(cutter)
        bm = bmesh.new()
        bm.from_mesh(cut)
        walls = [face for face in bm.faces if cut.materials[face.material_index] == MATS["Gear_Well"]]
        assert walls, f"nothing cut from {obj.name}"
        for e in {e for face in walls for e in face.edges}:
            e.smooth = False
        if wall is None:
            bmesh.ops.delete(bm, geom=walls, context='FACES')
        else:
            for face in walls:
                face.material_index = wall
        bm.to_mesh(cut)
        bm.free()
        while len(cut.materials) and cut.materials[-1] in (None, MATS["Gear_Well"]):
            cut.materials.pop()


def main_well(sign, z0, z1):
    """Corners of a main wheel well between two heights, as two rings of points."""
    (x0, x1), (y0, y1) = S.MAIN_WELL["x"], S.MAIN_WELL["y"]
    plan = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [[L(x, sign * y, z) for x, y in plan] for z in (z0, z1)]


def build_wing(root, sign, name):
    """The wing, with its two elevons as separate pieces that swing on their hinge line."""
    ys = [2.4, 2.6, 2.7, 2.8, 2.9, 3.0, 3.1, 3.2, 3.3, 3.45, 3.6, 3.75, 3.9, 4.05, 4.18, 4.3, 4.3,
          4.42, 4.55, 4.72, 4.9, 5.1, 5.3, 5.6, 5.9, 6.2, 6.5, 7.0, 7.5, 7.75, 8.0, 8.5, 9.0, 9.5, 10.0, 10.5, 10.85, 11.2, 11.4, 11.45, 11.45, 11.55, 11.68, 11.8,
          S.WING_TIP_Y]
    m_fwd, m_aft = 36, 8
    h = m_fwd  # index of the hinge station
    (in0, in1), (out0, out1) = ELEVON_SPANS
    rows = []  # (y, upper points, lower points) at each station
    for y in ys:
        yy = max(y, 2.8)
        xl, xt = wing_le_x(yy), wing_te_x(yy)
        s_h = min(0.97, max(0.05, (elevon_hinge_x(yy) - xl) / (xt - xl)))
        upper, lower = [], []
        for s in chord_stations(s_h, m_fwd, m_aft):
            x = xl + (xt - xl) * s
            zt, zb = wing_surface_at(x, y)
            # Inside the body it draws back, so the two never share a surface.
            hidden = 0.05 * min(1.0, max(0.0, (body_corner(max(x, NOSE_END))[0] - y) / 0.05))
            zt, zb = max(zt - hidden, zb + 0.01), min(zb + hidden, zt)
            if s == 0.0:
                zt = zb = (zt + zb) / 2  # the leading edge itself
            upper.append(L(x, sign * y, zt))
            lower.append(L(x, sign * y, zb))
        rows.append((y, upper, lower))

    # The wing: across the elevons' span its section stops at the hinge line. The rows at 4.3 and
    # 11.45 come in pairs (full section, then cut section) so the cut faces stand straight.
    rings = []
    cut_from, cut_to = ys.index(in0) + 1, ys.index(out1)  # first and last cut row
    for i, (y, upper, lower) in enumerate(rows):
        if cut_from <= i <= cut_to:
            upper = upper[:h + 1] + [upper[h]] * m_aft
            lower = lower[:h + 1] + [lower[h]] * m_aft
        rings.append(upper + list(reversed(lower[1:-1])))
    v, f = loft(rings)

    def rule(c, n):
        x, y, z = c
        ay = abs(y)
        if ay < 1e-3:
            return 0
        xl = wing_le_x(ay)
        d = x - xl
        if d < 0.3:
            return 2  # RCC leading edge
        if n.z < 0:
            return 1
        if d < 0.95 or (x < 20.5 and wing_le_y(x) - ay < 0.25):
            return 1  # black tiles behind the leading edge
        if ay > S.WING_TIP_Y - 0.15:
            return 1
        return 0
    # The rule runs after the face normals are made to point outward: a mirrored wing's faces are
    # wound the other way, so judging "up" from the raw winding painted one wing's top black.
    mats = ["Tile_White", "Tile_Black", "RCC_Gray"]
    obj = new_object(name, v, f, mats, parent=root, rule=rule)
    front = box(NOSE_X - NOSE_END + 2.0 + 0.01, sign * 3.0, 4.0, 4.0, 2.0, 3.0)  # the nose's skin has the glove ahead of here
    open_up(obj, [front], wall=2)
    open_up(obj, [loft(main_well(sign, 1.5, 3.6))])  # the main wheel well

    # Panel lines for the texture: distance aft of the elevon hinge line, and the span position.
    def elevon(co):
        x, y = NOSE_X - co.x, abs(co.y)
        return (x - elevon_hinge_x(y), y, 1.0)
    add_panel_attribute(obj, elevon)

    # The elevons: closed pieces from the hinge line back to the trailing edge.
    side = "Left" if sign > 0 else "Right"
    for part, (y0, y1) in zip(("Inboard", "Outboard"), ELEVON_SPANS):
        i0 = max(i for i, y in enumerate(ys) if y == y0)
        i1 = min(i for i, y in enumerate(ys) if y == y1)
        sel = rows[i0:i1 + 1]
        v, f = loft([upper[h:] + list(reversed(lower[h:-1])) for _, upper, lower in sel])
        piece = new_object(f"{name}_Elevon_{part}", v, f, mats, parent=root, rule=rule)
        add_panel_attribute(piece, elevon)
        a = (sel[0][1][h] + sel[0][2][h]) / 2
        b = (sel[-1][1][h] + sel[-1][2][h]) / 2
        # local X points toward +Y (port) on both wings, so a positive angle raises the trailing edge
        hinge(f"Elevon_Hinge_{side}_{part}", root, a, (b - a) * sign, [piece])


def build_tail(root):
    """The fin, with the rudder/speed brake as two halves that swing on its hinge line."""
    z0, z1 = RUDDER_Z
    zs = sorted([S.TAIL_ROOT_Z + (S.TAIL_TIP_Z - S.TAIL_ROOT_Z) * i / 24 for i in range(25)] + [z0, z0, z1, z1] +
                [z for z, _ in (S.TAIL_LE + S.TAIL_TE)[1:] if z not in (z0, z1, S.TAIL_TIP_Z, S.TAIL_ROOT_Z)])
    zs = [z for k, z in enumerate(zs) if k == 0 or z - zs[k - 1] > 0.02 or z in (z0, z1)]
    m_fwd, m_aft = 26, 8
    h = m_fwd
    rows = []
    for z in zs:
        xl, xt = lerp_table(S.TAIL_LE, z), lerp_table(S.TAIL_TE, z)
        t, blunt = lerp_table(S.TAIL_HALF_THICKNESS, z), lerp_table(S.TAIL_BLUNT, z)
        side_p, side_s = [], []
        for s in chord_stations(RUDDER_HINGE_S, m_fwd, m_aft):
            x = xl + (xt - xl) * s
            # a double wedge, thickest just ahead of the rudder, with a rounded front and a blunt back
            f = 0.2 + 0.8 * s / 0.62 if s < 0.62 else 1 - (1 - blunt) * (s - 0.62) / 0.38
            nose = min(1.0, s * (xt - xl) / 0.1)
            f *= math.sqrt(1 - (1 - nose) ** 2)
            side_p.append(L(x, t * f, z))
            side_s.append(L(x, -t * f, z))
        rows.append((z, xl, xt, side_p, side_s))
    rings = []
    cut_from, cut_to = zs.index(z0) + 1, zs.index(z1)
    for i, (z, xl, xt, side_p, side_s) in enumerate(rows):
        if cut_from <= i <= cut_to:
            side_p = side_p[:h + 1] + [side_p[h]] * m_aft
            side_s = side_s[:h + 1] + [side_s[h]] * m_aft
        rings.append(side_p + list(reversed(side_s[1:-1])))
    v, f = loft(rings)

    def rule(c, n):
        x, y, z = c
        xl, xt = lerp_table(S.TAIL_LE, z), lerp_table(S.TAIL_TE, z)
        if x - xl < 0.5 or n.x > 0.8 or z > S.TAIL_TIP_Z - 0.2 or xt - x < 0.25:
            return 1
        return 0
    obj = new_object("Tail_Fin", v, f, ["Tile_White", "Tile_Black"], parent=root, rule=rule)

    # Panel lines for the texture: the rudder/speed brake hinge, and its height.
    def rudder(co):
        x, z = NOSE_X - co.x, co.z
        xl, xt = lerp_table(S.TAIL_LE, z), lerp_table(S.TAIL_TE, z)
        return (x - (xt - (1 - RUDDER_HINGE_S) * (xt - xl)), z, 2.0)
    add_panel_attribute(obj, rudder)

    # The two halves, each closed by a flat face on the fin's center plane.
    i0, i1 = zs.index(z0) + 1, zs.index(z1)
    sel = rows[i0 - 1:i1 + 1]
    sel = [sel[0]] + [r for r in sel[1:-1] if z0 < r[0] < z1] + [sel[-1]]
    halves = []
    for side, k in (("Left", 3), ("Right", 4)):
        ringz = [r[k][h:] + [L(r[2], 0, r[0]), L(r[2] - (1 - RUDDER_HINGE_S) * (r[2] - r[1]), 0, r[0])] for r in sel]
        v, f = loft(ringz)
        half = new_object(f"Tail_Rudder_{side}", v, f, ["Tile_White", "Tile_Black"], parent=root, rule=rule)
        add_panel_attribute(half, rudder)
        halves.append(half)
    def hinge_point(z):
        xl, xt = lerp_table(S.TAIL_LE, z), lerp_table(S.TAIL_TE, z)
        return L(xt - (1 - RUDDER_HINGE_S) * (xt - xl), 0, z)
    a, b = hinge_point(z0), hinge_point(z1)
    up = Vector((1, 0, 0))  # the empty's Z: forward, so its Y points to port
    rudder_hinge = hinge("Rudder_Hinge", root, a, b - a, [], up=up)
    for side, half in zip(("Left", "Right"), halves):
        sb = hinge(f"Speedbrake_Hinge_{side}", root, a, b - a, [half], up=up)
        basis = sb.matrix_basis.copy()
        sb.parent = rudder_hinge
        sb.matrix_parent_inverse = rudder_hinge.matrix_basis.inverted()
        sb.matrix_basis = basis


def build_pods(root):
    cy, cz = _BODY["pod"]["axis"]
    x1 = _BODY["pod"]["rows"][-1]
    xs = [27.2 + 0.05 * i for i in range(20)] + [28.2 + (x1 - 28.2) * i / 40 for i in range(41)]
    n = 144

    def pod_ring(x, sign):
        """The pod's outline at x. Its flank inside the body sinks well below the body's skin."""
        body = body_outline(x, 30)
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            r = body_table("pod", x, math.degrees(a) % 360.0 if a < math.radians(355) else 355.0)
            if a > math.radians(355):
                r += (body_table("pod", x, 0.0) - r) * (math.degrees(a) - 355.0) / 5.0
            # Behind the back wall its inner side is a flat face, clear of the engines, from (y 0.68, z 9.0) to (2.65, 6.4).
            slope = 2.6 * math.sin(a) + 1.97 * math.cos(a)
            if slope < 0 and x > 30.9:
                flat = (2.6 * (0.68 - cy) + 1.97 * (9.0 - cz)) / slope
                r += (min(r, flat) - r) * smoothstep((x - 30.9) / 0.6)
            y, z = cy + r * math.sin(a), cz + r * math.cos(a)
            t = math.degrees(math.atan2(max(y, 0.0), z - BODY_AXIS_Z))
            skin = lerp_table([(math.degrees(math.atan2(py, pz - BODY_AXIS_Z)), math.hypot(py, pz - BODY_AXIS_Z))
                               for py, pz in body], t)
            reach = math.hypot(y, z - BODY_AXIS_Z)
            if x < 28.1:  # the pod's nose, measured from the body's axis instead of its own
                reach = min(reach, body_table("pod_nose", x, t))
            reach -= 0.2 * (1 - smoothstep((reach - skin) / 0.05))
            y, z = reach * math.sin(math.radians(t)), BODY_AXIS_Z + reach * math.cos(math.radians(t))
            ring.append(L(x, sign * max(y, 0.3), z))
        return ring

    for side, sign in (("Left", 1), ("Right", -1)):
        v, f = loft([pod_ring(x, sign) for x in xs])
        # black tiles on its back, and on the flat face beside the engines
        new_object(f"OMS_Pod_{side}", v, f, ["Tile_White", "Tile_Black"], parent=root,
                   rule=lambda c, n: int(n.x > 0.7 or (c.x > 31.4 and sign * n.y < 0 and n.z < 0.2)))

        # Aft thruster housing: a square-edged box behind the pod.
        levels = sorted({z for z, _ in S.RCS_AFT_INNER + S.RCS_AFT_OUTER})
        rings = []
        for x, lo, hi in S.RCS_AFT_BOX:
            lift = S.RCS_AFT_LIFT * (x - 32.45)

            def place(table, z):
                z = min(max(z, lo - (lift if lo < 6.8 else 0)), hi)
                return L(x, sign * lerp_table(table, z), z + lift * min(1.0, max(0.0, (7.4 - z) / 0.7)) * (lo < 6.8))
            rings.append([place(S.RCS_AFT_OUTER, z) for z in levels] +
                         [place(S.RCS_AFT_INNER, z) for z in reversed(levels[1:])])
        v, f = loft(rings)
        housing = new_object(f"RCS_Aft_{side}", v, f, ["Tile_White"], parent=root, smooth_angle=22)
        skin = BVHTree.FromPolygons([p.co for p in housing.data.vertices], [tuple(p.vertices) for p in housing.data.polygons])
        bells, cutters = [], []
        for center, way in S.RCS_AFT_THRUSTERS:
            out = Vector((0.0, sign * way[1], way[2])).normalized()
            lip = []
            for k in range(32):
                a = 2 * math.pi * k / 32
                across = Vector((math.cos(a), 0, 0)) + Vector((1, 0, 0)).cross(out) * math.sin(a)
                start = L(center[0], sign * center[1], center[2]) + across * 0.115 + out * 0.6
                lip.append(skin.ray_cast(start, -out, 1.2)[0])
            assert None not in lip, center
            cutters.append(loft([[p + out * 0.2 for p in lip], [p - out * 0.02 for p in lip]]))
            bells.append(sunk_bell(lip, sum(lip, Vector()) / len(lip), -out, 0.30))
        open_up(housing, cutters)
        for x, y, z in S.RCS_AFT_REAR:
            c, aft = L(x, sign * y, z), Vector((-1, 0, 0))
            lip = [c + aft * 0.22 + Vector((0, math.cos(2 * math.pi * k / 32), math.sin(2 * math.pi * k / 32))) * 0.115
                   for k in range(32)]
            bells.append(sunk_bell(lip, c + aft * 0.22, -aft, 0.26))
            shell = [[c + aft * h + (p - c - aft * 0.22) * r for p in lip] for h, r in ((0.22, 1.0), (0.225, 1.08), (0.1, 0.92), (-0.06, 0.62))]
            bells.append(loft(shell, cap_start=False, cap_end=False))
        thruster_object(f"RCS_Aft_Thrusters_{side}", bells, root)


def build_body_flap(root):
    """A wedge that swings on its own rounded front edge, so it never cuts into the body."""
    bf = S.BODY_FLAP
    x0, x1 = bf["x"]
    (zt0, zt1), (zb0, zb1) = bf["top"], bf["bottom"]
    (w0, w1) = bf["half_width"]
    r = (zt0 - zb0) / 2
    axle = (x0 + r, (zt0 + zb0) / 2)
    side = [(axle[0] - r * math.sin(a), axle[1] + r * math.cos(a)) for a in (math.pi * k / 12 for k in range(13))]
    side += [(x1, zb1), (x1, zt1)]  # the port edge's outline, over the front from top to bottom
    half = lambda x: w0 + (w1 - w0) * (x - x0) / (x1 - x0)
    v, f = loft([[L(x, k * half(x), z) for x, z in side] for k in (1.0, 0.5, 0.0, -0.5, -1.0)])
    flap = new_object("BodyFlap", v, f, ["Tile_Black"], parent=root)
    hinge("BodyFlap_Hinge", root, L(axle[0], 0, axle[1]), Vector((0, 1, 0)), [flap])


# ------------------------------------------------------------------------------------------
# Orbiter: engines
# ------------------------------------------------------------------------------------------

def engine_frame(exit_x, y, z, pitch, yaw):
    """Matrix whose +Z axis points out of the nozzle (aft), origin at the nozzle exit center."""
    aft = Vector((-1, 0, 0))  # aft in Blender space
    rot = Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Rotation(math.radians(pitch), 4, 'Y')
    direction = (rot.to_3x3() @ aft).normalized()
    z_axis = direction
    x_axis = Vector((0, 0, 1)).cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis)
    m = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    m.translation = L(exit_x, y, z)
    return m


def bell(profile, wall=0.03, segments=72):
    """An engine bell from its outer (distance from the exit plane, radius) profile: outside, lip and inside."""
    curve = pchip(profile)
    h0 = profile[0][0]
    hs = [h0 - h0 * k / 40 for k in range(41)]
    outer = [(curve(h), h) for h in hs]
    inner = [(max(curve(h) - wall, 0.05), h) for h in hs]
    return lathe(outer + list(reversed(inner)), segments, start_cap=False, end_cap=False)


def dome(pivot, r0, h0, r1, wall=0.02):
    """The heat shield that swings with an engine: a cap centered on the gimbal, from the bell (radius r0
    at h0 from the exit) out to radius r1, so it slides under the fixed shield without a gap."""
    reach = math.hypot(pivot + h0, r0)
    a0, a1 = math.asin(r0 / reach), math.asin(r1 / reach)
    arc = [a0 + (a1 - a0) * k / 10 for k in range(11)]
    out = [(q * math.sin(a), -pivot + q * math.cos(a)) for q, row in ((reach, arc), (reach - wall, arc[::-1])) for a in row]
    return lathe(out, 72, start_cap=False, end_cap=False)


def injector(name, frame, radius, h, root):
    """The dark end of the combustion chamber, seen deep inside a bell."""
    v, f = lathe([(0.0, h), (radius, h), (radius, h - 0.4), (0.0, h - 0.4)], 32)
    return new_object(name, transform(v, frame), f, ["Injector"], parent=root)


def ssme_parts():
    """One main engine in its own frame: +Z out of the nozzle, the exit at Z=0."""
    L_n, rt = 2.95, 0.15  # exit to throat, and the throat's radius
    curve = pchip(S.SSME_BELL)
    nv, nf = bell(S.SSME_BELL)
    parts_extra = [(*dome(S.SSME_PIVOT, curve(-2.42) - 0.02, -2.42, 1.08), 0)]
    # Stiffening hoops and the coolant manifold around the bell
    for h, w in ((-2.05, 0.045), (-1.65, 0.045), (-1.25, 0.045), (-0.85, 0.05), (-0.42, 0.05), (-0.05, 0.05)):
        r = curve(h)
        hv, hf = lathe([(curve(h - w) - 0.01, h - w), (r + 0.045, h - w * 0.6), (r + 0.045, h + w * 0.6),
                        (curve(h + w) - 0.01, h + w)], 72, start_cap=False, end_cap=False)
        parts_extra.append((hv, hf, 0))
    # Main combustion chamber, powerhead and turbopumps forward of the throat
    cv, cf = lathe([(0.0, -L_n - 0.9), (0.28, -L_n - 0.9), (0.3, -L_n - 0.3), (0.2, -L_n + 0.02), (0.0, -L_n + 0.02)], 40)
    pv, pf = lathe([(0.0, -L_n - 1.5), (0.5, -L_n - 1.5), (0.55, -L_n - 0.85), (0.0, -L_n - 0.85)], 40)
    parts = [(nv, nf, 0), (cv, cf, 1), (pv, pf, 1)] + parts_extra
    # Propellant ducts from the turbopumps down to the manifold
    for ang in (20, 140, 260):
        a = math.radians(ang)
        top = Vector((0.45 * math.cos(a), 0.45 * math.sin(a), -L_n - 0.95))
        bot = Vector(((rt + 0.2) * math.cos(a), (rt + 0.2) * math.sin(a), -L_n - 0.05))
        dv, df = cylinder_between(top, bot, 0.07, 12)
        parts.append((dv, df, 2))
    for ang, r, length in ((40, 0.22, 0.9), (200, 0.26, 0.9), (300, 0.17, 0.7)):
        a = math.radians(ang)
        base = Vector((0.62 * math.cos(a), 0.62 * math.sin(a), -L_n - 1.4))
        tv, tf = lathe([(0.0, 0), (r, 0), (r, length), (0.0, length)], 16, base=base)
        parts.append((tv, tf, 2))
    # gimbal bearing
    gv, gf = lathe([(0.0, -L_n - 1.75), (0.22, -L_n - 1.75), (0.22, -L_n - 1.45), (0.0, -L_n - 1.45)], 16)
    parts.append((gv, gf, 2))
    return parts


def build_engines(root):
    for name, y, z, exit_x, pitch, yaw in S.SSME:
        m = engine_frame(exit_x, y, z, pitch, yaw)
        v, f, mi = combine(ssme_parts())
        v = transform(v, m)
        eng = new_object(name, v, f, ["Nozzle", "Engine_Metal", "Engine_Dark"], mi, parent=root, smooth_angle=50)
        # gimbal bearing on top of the powerhead
        hinge(f"Gimbal_{name}", root, m @ Vector((0, 0, -S.SSME_PIVOT)), Vector((0, 1, 0)),
              [eng, injector(f"{name}_Injector", m, 0.21, -2.88, root)])
        # the fixed part of its heat shield, standing on the back wall
        v, f = lathe([(1.35, -3.7), (1.35, -2.9), (1.335, -2.76), (1.22, -2.59), (1.08, -2.47), (1.0, -2.435), (0.92, -2.425),
                      (0.865, -2.455), (0.885, -2.49), (1.0, -2.53), (1.18, -2.65), (1.30, -2.77), (1.32, -2.9), (1.32, -3.7)],
                     72, start_cap=False, end_cap=False)
        new_object(f"Fuselage_Engine_Shield_{name.split('_')[-1]}", transform(v, m), f, ["Nozzle"], parent=root)
    for name, y, z in S.OMS_ENGINES:
        sign = 1 if y > 0 else -1
        m = engine_frame(S.OMS_EXIT_X, y, z, S.OMS_PITCH, -sign * S.OMS_YAW_OUT)
        curve = pchip(S.OMS_BELL)
        parts = [bell(S.OMS_BELL, 0.02, 48), dome(S.OMS_PIVOT, curve(-1.28), -1.28, 0.45)]
        v, f, _ = combine(parts)
        eng = new_object(name, transform(v, m), f, ["Nozzle"], parent=root, smooth_angle=50)
        hinge(f"Gimbal_{name}", root, m @ Vector((0, 0, -S.OMS_PIVOT)), Vector((0, 1, 0)),
              [eng, injector(f"{name}_Injector", m, 0.18, -1.36, root)])
        v, f = lathe([(0.62, -2.4), (0.615, -1.65), (0.59, -1.42), (0.52, -1.32), (0.43, -1.26), (0.36, -1.24), (0.36, -1.28),
                      (0.42, -1.305), (0.5, -1.355), (0.555, -1.43), (0.575, -1.7), (0.57, -2.4)], 48, start_cap=False,
                     end_cap=False)
        new_object(f"OMS_Shield_{'Left' if y > 0 else 'Right'}", transform(v, m), f, ["Nozzle"], parent=root)


# ------------------------------------------------------------------------------------------
# Orbiter: windows, forward RCS, landing gear
# ------------------------------------------------------------------------------------------

def build_windows(root):
    """The cockpit's glass, set back in dark frames that run from the skin to the cabin wall."""
    glass, frames = [], []
    for outline in window_outlines():
        skin = [L(*nose_point(x, a)) for x, a in outline]
        center = sum(skin, Vector()) / len(skin)
        normal = Vector()
        for a, b in zip(skin, skin[1:] + skin[:1]):
            normal += (a - center).cross(b - center)
        normal.normalize()
        if normal.dot(center - Vector((center.x, 0, 6.5))) < 0:
            normal.negate()
        inner = [center + (p - center) * 0.94 - normal * 0.20 for p in skin]
        edge = [center + (p - center) * 0.995 - normal * 0.004 for p in skin]
        k = len(skin)
        frames.append((edge + inner, [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]))
        # one flat pane, just deep enough to clear the skin's curve
        depth = max(0.045, max((center - p).dot(normal) for p in skin) + 0.02)
        pane = [center + (p - center) - normal * ((p - center).dot(normal) + depth) for p in skin]
        glass.append((pane + [center - normal * depth], [(i, (i + 1) % k, k) for i in range(k)]))
    v, f, _ = combine(frames)
    new_object("Window_Frames", v, f, ["Window_Frame"], parent=root)
    v, f, _ = combine(glass)
    new_object("Window_Cockpit", v, f, ["Window"], parent=root, smooth_angle=10)


def sunk_bell(lip, center, inward, depth):
    """A thruster's nozzle sunk into the skin behind its opening `lip`, as (verts, faces)."""
    rings = []
    for t in (0.0, 0.12, 0.3, 0.5, 0.7, 0.86, 1.0):
        ring = []
        for p in lip:
            d = (p - center) * (0.99 if t == 0.0 else 1.0)
            along = inward * d.dot(inward)
            across = d - along
            # the bell narrows to its throat, and the slanted lip levels out on the way down
            ring.append(center + across * (1 - 0.68 * t ** 1.7) + along * (1 - t) + inward * depth * t)
        rings.append(ring)
    throat = sum(rings[-1], Vector()) / len(lip)
    rings.append([throat + inward * 0.05])
    return loft(rings, cap_start=False)


def thruster_object(name, bells, root):
    """One object from many bells. The page casts no shade inside a hole, so the vertex colors carry it:
    tan at the lip, black deep down."""
    v, f, _ = combine(bells)
    obj = new_object(name, v, f, ["Thruster_Bell"], parent=root)
    shade = [0.20, 0.10, 0.045, 0.02, 0.01, 0.005, 0.003]
    grey = []
    for verts, _ in bells:
        if len(verts) % 32 == 1:  # a sunk bell, ending in its throat's single point
            grey += [shade[min(k // 32, len(shade) - 1)] for k in range(len(verts))]
        else:  # the outside of a bell that stands out
            grey += [0.12] * len(verts)
    tree = KDTree(len(v))
    for k, p in enumerate(v):
        tree.insert(p, k)
    tree.balance()
    colors = obj.data.color_attributes.new("Color", 'FLOAT_COLOR', 'POINT')
    for p, c in zip(obj.data.vertices, colors.data):  # by place: the mesh drops doubled points
        g = grey[tree.find(p.co)[1]]
        c.color = (g, g * 0.93, g * 0.82, 1.0)


def build_nose_thrusters(root):
    """The forward thrusters: nozzles sunk into the skin, each cut off flush with it."""
    bells = []
    for outline, (cx, ca), axis, depth in nose_thrusters():
        lip = [L(*nose_point(x, a)) for x, a in outline]
        inward = -Vector((-axis.x, axis.y, axis.z)).normalized()  # from drawing axes to Blender's
        bells.append(sunk_bell(lip, L(*nose_point(cx, ca)), inward, depth))
    thruster_object("RCS_Forward", bells, root)


def build_markers(root):
    """Empty points where the page pins its numbered hotspot markers (exhibit.md `marker`).
    A part's bounding-box center can sit off the part, or behind another part's center."""
    y = 8.0  # on the starboard wing (negative y), the side the page's first view shows
    x = wing_le_x(y) + 0.25
    z = wing_surface_at(x, y)[0]
    points = {
        "Marker_Cockpit": tuple(nose_point(5.62, 14.0)),  # on the windshield
        "Marker_Wing_Leading_Edge": (x, -y, z),
        "Marker_Nose_Thrusters": tuple(nose_point(2.71, -90.5)),  # the starboard thruster ports
        "Marker_OMS_Pod": (28.6, -2.87, 8.7),  # forward on the starboard pod, clear of the engines
        "Marker_Main_Engines": (35.3, -2.8, 5.3),  # beside the starboard engine's nozzle exit
        "Marker_Main_Gear": (23.87, -4.15, 0.85),  # outboard of the starboard wheels
        "Marker_Body_Flap": (35.03, -2.85, 3.15),  # starboard trailing corner, clear of the engines
    }
    for name, (px, py, pz) in points.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.3
        bpy.data.collections["Orbiter"].objects.link(e)
        e.parent = root
        e.location = L(px, py, pz)


def cylinder_between(a, b, r, seg=10):
    a, b = Vector(a), Vector(b)
    return lathe([(0.0, 0), (r, 0), (r, (b - a).length), (0.0, (b - a).length)], seg, base=a, axis=(b - a))


# ------------------------------------------------------------------------------------------
# Orbiter: landing gear, its doors and wells
# ------------------------------------------------------------------------------------------

# The gear's paints. They share one material, and the vertex colors carry the paint and the shade
# (see shade_gear), so the web page draws each part in one go.
PAINTS = {
    "light": srgb(210, 211, 208), "wheel": srgb(214, 214, 210), "grey": srgb(128, 129, 128), "dark": srgb(52, 53, 55),
    "tire": srgb(30, 30, 31), "hose": srgb(24, 24, 25), "liner": srgb(46, 46, 49), "well": srgb(66, 67, 67),
    "green": srgb(124, 121, 66), "rib": srgb(186, 181, 170), "stripe": srgb(150, 94, 82), "brake": srgb(108, 102, 94),
}
PAINT_NAMES = list(PAINTS)
METAL = "metal"  # bare chromed steel, which has its own material


def painted_object(name, parts, parent, origin=(0, 0, 0)):
    """One object from (verts, faces, paint) parts."""
    index = PAINT_NAMES + [METAL]
    v, f, mi = combine([(pv, pf, index.index(paint)) for pv, pf, paint in parts])
    obj = new_object(name, v, f, ["Gear_Finish"] * len(PAINT_NAMES) + ["Gear_Metal"], mi, parent=parent, origin=origin)
    colors = obj.data.color_attributes.new("Color", 'FLOAT_COLOR', 'CORNER')
    for poly in obj.data.polygons:
        c = PAINTS.get(index[poly.material_index], (1, 1, 1, 1))
        for k in poly.loop_indices:
            colors.data[k].color = c
        poly.material_index = int(index[poly.material_index] == METAL)
    used = {poly.material_index for poly in obj.data.polygons}
    obj.data.materials.clear()
    for k, m in enumerate(("Gear_Finish", "Gear_Metal")):
        if k in used:
            obj.data.materials.append(MATS[m])
    if used == {1}:
        for poly in obj.data.polygons:
            poly.material_index = 0
    return obj


def rod(a, b, r, paint="light", seg=16):
    return (*cylinder_between(a, b, r, seg), paint)


def hose(points, r, paint="hose", seg=8):
    """A round tube along a smooth curve through the points."""
    pts = [Vector(p) for p in points]
    path = []
    for k in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(k - 1, 0)], pts[k], pts[k + 1], pts[min(k + 2, len(pts) - 1)]
        for q in range(5):
            t = q / 5
            path.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                               + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    path.append(pts[-1])
    rings = []
    side = None
    for k, p in enumerate(path):
        d = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        side = d.orthogonal().normalized() if side is None else (side - d * side.dot(d)).normalized()
        up = d.cross(side)
        rings.append([p + (side * math.cos(2 * math.pi * q / seg) + up * math.sin(2 * math.pi * q / seg)) * r for q in range(seg)])
    return (*loft(rings), paint)


def bar(a, b, across, width, depth, paint="light", end=None):
    """A rectangular bar from a to b, `width` along `across` and `depth` the other way; `end` gives (width, depth) at b."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = (Vector(across) - d * d.dot(Vector(across))).normalized()
    w = d.cross(u)
    rings = [[p + u * (su * wd / 2) + w * (sw * dp / 2) for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
             for p, (wd, dp) in ((a, (width, depth)), (b, end or (width, depth)))]
    return (*loft(rings), paint)


def pierced_beam(a, b, across, width, depth, paint="light", end=None, holes=4, web=0.3):
    """An I-beam from a to b, `width` along `across`: two flanges joined by a web with lightening holes."""
    a, b = Vector(a), Vector(b)
    length = (b - a).length
    d = (b - a) / length
    u = (Vector(across) - d * d.dot(Vector(across))).normalized()
    w = d.cross(u)
    w1, d1 = end or (width, depth)
    half = lambda t: (width + (w1 - width) * t) / 2
    parts = []
    for side in (-1, 1):
        t0 = min(width, w1) * 0.14
        ends = [p + u * side * (h - t0 / 2) for p, h in ((a, width / 2), (b, w1 / 2))]
        parts.append(bar(ends[0], ends[1], u, t0, depth, paint, (t0, d1)))
    # the web: a strip of cells, each a frame around an eight-sided hole
    thick = web * min(depth, d1) / 2
    v, f = [], []
    for k in range(holes):
        t0, t1 = k / holes, (k + 1) / holes
        corner = [(t0, -1), (t1, -1), (t1, 1), (t0, 1)]
        outer = []
        for (ta, sa), (tb, sb) in zip(corner, corner[1:] + corner[:1]):
            outer += [(ta, sa), ((ta + tb) / 2, (sa + sb) / 2)]
        tm, hm = (t0 + t1) / 2, half((t0 + t1) / 2)
        r = min(hm * 0.62, length / holes * 0.36)
        rings = []
        for out in (thick, -thick):
            ring_o = [a + d * length * t + u * s * half(t) * 0.92 + w * out for t, s in outer]
            ring_i = []
            for t, s in outer:
                q = Vector(((t - tm) * length, s * hm))
                q = q.normalized() * r * (1.12 if abs(s) == 1 and t != tm else 1.0)
                ring_i.append(a + d * (length * tm + q.x) + u * q.y + w * out)
            rings.append((ring_o, ring_i))
        (o0, i0), (o1, i1) = rings
        base = len(v)
        v += o0 + i0 + i1 + o1
        for q in range(8):
            q2 = (q + 1) % 8
            for r0 in (0, 8, 16):
                f.append((base + r0 + q, base + r0 + q2, base + r0 + 8 + q2, base + r0 + 8 + q))
    parts.append((v, f, paint))
    return parts


def gear_wheel(center, out, r, width, rim, holes, main):
    """A tire on its forged wheel; `out` is the way its outer face looks (a unit vector along y)."""
    h = width / 2
    parts = []
    # rounded shoulders, and grooves around the tread
    tire = [(rim, -h * 0.72), (rim + 0.03, -h * 0.90)]
    side = [(0.30, 0.98), (0.55, 1.0), (0.74, 0.93), (0.87, 0.79), (0.955, 0.60), (0.99, 0.40)]
    tire += [(rim + (r - rim) * a, -h * b) for a, b in side]
    for q in (-0.22, 0.0, 0.22):
        tire += [(r, h * q - 0.010), (r - 0.010, h * q - 0.006), (r - 0.010, h * q + 0.006), (r, h * q + 0.010)]
    tire += [(rim + (r - rim) * a, h * b) for a, b in reversed(side)]
    tire += [(rim + 0.03, h * 0.90), (rim, h * 0.72)]
    parts.append((*lathe(tire, 56, base=center, axis=out, start_cap=False, end_cap=False), "tire"))
    # the rim's lip, a dish with a ring of holes, and the hub
    face = h * 0.52
    lip = [(rim + 0.004, h * 0.70), (rim + 0.006, h * 0.86), (rim - 0.012, h * 0.88), (rim - 0.030, h * 0.80), (rim * 0.86, face)]
    parts.append((*lathe(lip, 56, base=center, axis=out, start_cap=False, end_cap=False), "wheel"))
    hub = rim * (0.36 if main else 0.30)
    r1, r2 = rim * 0.52, rim * 0.74  # the holes' inner and outer edges
    u, w = Vector((1, 0, 0)), Vector((0, 0, 1))
    seg = holes * 6
    at = lambda rad, k, z: center + out * z + (u * math.cos(2 * math.pi * k / seg) + w * math.sin(2 * math.pi * k / seg)) * rad
    v, f = [], []
    levels = [(hub, face + 0.02), (r1, face), (r2, face), (rim * 0.86, face)]
    for rad, z in levels:
        v += [at(rad, k, z) for k in range(seg)]
    deep = len(v)
    v += [at(r1, k, face - 0.05) for k in range(seg)] + [at(r2, k, face - 0.05) for k in range(seg)]
    open_at = lambda k: k % 6 in (1, 2, 3)
    for k in range(seg):
        k2 = (k + 1) % seg
        f += [(k, k2, seg + k2, seg + k), (2 * seg + k, 2 * seg + k2, 3 * seg + k2, 3 * seg + k)]
        if not open_at(k):
            f.append((seg + k, seg + k2, 2 * seg + k2, 2 * seg + k))
            continue
        f += [(seg + k, seg + k2, deep + k2, deep + k), (2 * seg + k, 2 * seg + k2, deep + seg + k2, deep + seg + k)]
        if not open_at(k - 1):
            f.append((seg + k, 2 * seg + k, deep + seg + k, deep + k))
        if not open_at(k + 1):
            f.append((seg + k2, 2 * seg + k2, deep + seg + k2, deep + k2))
    parts.append((v, f, "wheel"))
    parts.append((*lathe([(0.0, face - 0.055), (rim * 0.9, face - 0.055)], 40, base=center, axis=out, end_cap=False), "dark"))
    if main:  # a domed hub cap
        cap = [(hub, face + 0.02), (hub, face + 0.055), (hub * 0.9, face + 0.075), (hub * 0.55, face + 0.09), (0.0, face + 0.095)]
    else:  # an open hub around the axle nut
        cap = [(hub, face + 0.02), (hub * 0.92, face + 0.035), (hub * 0.62, face + 0.035), (hub * 0.55, face + 0.005), (0.0, face + 0.005)]
        parts.append((*lathe([(hub * 0.42, face), (hub * 0.42, face + 0.03), (0.0, face + 0.03)], 6, base=center, axis=out), "dark"))
    parts.append((*lathe(cap, 32, base=center, axis=out, start_cap=False), "wheel"))
    for k in range(holes * 2):  # the bolts that hold the wheel's two halves together
        a = 2 * math.pi * (k + 0.5) / (holes * 2)
        p = center + (u * math.cos(a) + w * math.sin(a)) * rim * 0.80
        parts.append(rod(p + out * (face - 0.005), p + out * (face + 0.014), rim * 0.035, "grey", 6))
    # the inner side: a plain dish
    parts.append((*lathe([(rim + 0.004, -h * 0.72), (rim - 0.02, -h * 0.80), (rim * 0.88, -h * 0.55), (0.05, -h * 0.55)], 40,
                         base=center, axis=out, start_cap=False), "wheel"))
    return parts


def torque_link(root_at, tip_at, half_root, half_tip):
    """Half of a torque link: an open A-frame from its pin's line (half width `half_root`) to the apex."""
    y = Vector((0, 1, 0))
    mid = root_at.lerp(tip_at, 0.55)
    parts = [rod(root_at - y * (half_root + 0.02), root_at + y * (half_root + 0.02), 0.028, "grey", 12),
             rod(tip_at - y * (half_tip + 0.02), tip_at + y * (half_tip + 0.02), 0.024, "grey", 12)]
    for s in (-1, 1):
        parts.append(bar(root_at + y * s * half_root, tip_at + y * s * half_tip, y, 0.035, 0.055, "light", (0.032, 0.045)))
    half = half_root + (half_tip - half_root) * 0.55
    parts.append(bar(mid - y * half, mid + y * half, tip_at - root_at, 0.05, 0.03))
    return parts


def gear_links(name, g, leg, at):
    """The torque link's two halves, hung from the leg; animate.py folds them as the leg gets shorter."""
    top, bottom, length = g["torque"]
    (x0, z0), (_, z1) = top, bottom
    apex = (x0 + math.sqrt(length ** 2 - ((z0 - z1) / 2) ** 2), (z0 + z1) / 2)
    pivot = at(*g["pivot"])
    w = 0.10 if g is S.MAIN_GEAR else 0.075
    for part, a, b in (("Upper", top, apex), ("Lower", bottom, apex)):
        a, b = at(a[0], 0, a[1]), at(b[0], 0, b[1])
        painted_object(f"{name}_Torque_{part}", torque_link(a - pivot, b - pivot, w, 0.03), leg, origin=a - pivot)


def build_main_gear(root, side, sign):
    g = S.MAIN_GEAR
    name = f"Gear_Main_{side}"
    at = lambda x, out, z=None: L(x, sign * (g["y"] + (out if z is not None else 0.0)), out if z is None else z)
    px, pz = g["pivot"]
    pivot = at(px, pz)
    y = Vector((0, sign, 0))
    fwd, up = Vector((1, 0, 0)), Vector((0, 0, 1))
    hw = g["half_width"]

    # The leg: a forging that opens into a V, up to the two pins it swings on.
    parts = []
    rings = []
    for z, hx, hy in ((1.50, 0.125, 0.125), (1.60, 0.13, 0.13), (1.64, 0.118, 0.12), (1.85, 0.115, 0.128), (2.0, 0.112, 0.165),
                      (2.14, 0.108, 0.225), (2.24, 0.10, 0.245)):
        ring = []
        for k in range(28):
            a = 2 * math.pi * k / 28
            c, s_ = math.cos(a), math.sin(a)
            ring.append(at(px - hx * math.copysign(abs(c) ** 0.7, c), hy * math.copysign(abs(s_) ** 0.7, s_), z))
        rings.append(ring)
    parts.append((*loft(rings), "light"))
    for s in (-1, 1):
        parts += pierced_beam(at(px, s * 0.085, 1.92), at(px, s * (hw - 0.03), pz), y, 0.10, 0.17, end=(0.19, 0.17), holes=6, web=0.35)
        parts.append(rod(at(px, s * (hw - 0.09), pz), at(px, s * (hw + 0.05), pz), 0.095, seg=24))
        parts.append(rod(at(px, s * (hw + 0.05), pz), at(px, s * (hw + 0.10), pz), 0.05, METAL, 20))
    parts.append(rod(at(px, -hw, pz), at(px, hw, pz), 0.042, seg=18))
    parts.append(rod(at(px - 0.05, -hw * 0.83, pz - 0.20), at(px - 0.05, hw * 0.83, pz - 0.20), 0.045, seg=18))
    parts.append((*lathe([(0.105, 0.0), (0.142, 0.0), (0.142, 0.05), (0.13, 0.06)], 32, base=at(px, 1.47), end_cap=False), "grey"))
    parts.append((*lathe([(0.099, -0.03), (0.115, -0.03), (0.115, 0.01)], 32, base=at(px, 1.47), start_cap=False, end_cap=False), "hose"))
    bx, bz = g["brace"][2]
    for out in (-0.065, 0.065):  # the lug the drag brace pulls on
        parts.append(bar(at(px - 0.08, out, bz), at(bx - 0.05, out, bz), y, 0.035, 0.15, "light", (0.035, 0.09)))
    parts.append(rod(at(bx, -0.095, bz), at(bx, 0.095, bz), 0.03, METAL, 14))
    (lx, lz), _ = g["lock"]
    for out in (-0.05, 0.05):
        parts.append(bar(at(px - 0.03, out, lz), at(lx - 0.02, out, lz), y, 0.022, 0.08))
    tx, tz = g["torque"][0]
    parts.append(bar(at(px + 0.08, -0.05, tz), at(px + 0.08, 0.05, tz), fwd, 0.10, 0.07))
    # the spring strut on the front, inboard
    parts += [rod(at(px - 0.15, -0.12, 1.86), at(px - 0.15, -0.12, 2.42), 0.034), rod(at(px - 0.15, -0.12, 2.42), at(px - 0.15, -0.12, 2.80), 0.02, METAL, 12)]
    parts += [bar(at(px - 0.05, -0.12, z), at(px - 0.17, -0.12, z), up, 0.06, 0.05) for z in (1.86, 2.80)]
    # brake lines and wiring down the back
    for out, r, back in ((0.10, 0.016, 0.135), (0.065, 0.011, 0.14), (-0.08, 0.013, 0.135)):
        parts.append(hose([at(px + 0.10, out * 2.6, pz - 0.05), at(px + back, out * 1.7, 2.5), at(px + back + 0.01, out, 2.05), at(px + back, out, 1.52)], r))
    parts += [bar(at(px + 0.13, -0.10, z), at(px + 0.13, 0.12, z), up, 0.03, 0.055, "grey") for z in (1.68, 1.95)]
    leg = painted_object(name, parts, root, origin=pivot)

    # What slides: the piston, the axle, brakes and wheels. Its parts are placed from the leg's pivot.
    axle = at(px, g["axle_z"]) - pivot
    here = lambda x, out, z: at(x, out, z) - pivot
    parts = [rod(here(px, 0, 2.15), here(px, 0, 1.30), 0.098, METAL, 32)]
    parts.append((*lathe([(0.0, 1.34), (0.122, 1.34), (0.128, 1.30), (0.128, 1.22), (0.112, 1.19), (0.112, 1.02), (0.135, 0.97),
                          (0.135, 0.74), (0.10, 0.70), (0.0, 0.70)], 32, base=here(px, 0, 0)), "light"))
    parts.append((*lathe([(0.12, 0.0), (0.133, 0.0), (0.133, 0.03), (0.12, 0.03)], 32, base=here(px, 0, 1.10), start_cap=False, end_cap=False), "dark"))
    parts.append(rod(axle - y * 0.60, axle + y * 0.60, 0.062, "grey", 20))
    parts.append(rod(axle - y * 0.20, axle + y * 0.20, 0.10, "light", 24))
    bx, bz = g["torque"][1]
    parts.append(bar(here(px + 0.09, -0.05, bz), here(px + 0.09, 0.05, bz), fwd, 0.09, 0.07))
    for s in (-1, 1):
        out = y * s
        # the brake: a pressure plate with eight pistons, then a stack of discs that reaches into the wheel
        stack = [(0.0, 0.155), (0.20, 0.155), (0.235, 0.165), (0.235, 0.195), (0.20, 0.198)]
        parts.append((*lathe(stack, 40, base=axle, axis=out), "light"))
        for k in range(4):
            z = 0.200 + 0.030 * k
            parts.append((*lathe([(0.12, z), (0.225, z), (0.225, z + 0.017), (0.12, z + 0.017)], 40, base=axle, axis=out), "brake" if k % 2 else "dark"))
            parts.append((*lathe([(0.205, z + 0.017), (0.205, z + 0.030)], 40, base=axle, axis=out, start_cap=False, end_cap=False), "hose"))
        for k in range(8):
            a = 2 * math.pi * (k + 0.5) / 8
            c = axle + (fwd * math.cos(a) + up * math.sin(a)) * 0.175
            parts.append(rod(c + out * 0.115, c + out * 0.157, 0.030, "grey", 12))
        parts.append(hose([here(px + 0.13, s * 0.09, 1.28), here(px + 0.20, s * 0.13, 1.16), here(px + 0.17, s * 0.145, 1.03),
                           here(px + 0.12, s * 0.135, 0.99)], 0.013))
        parts.append(hose([here(px + 0.09, s * 0.12, 1.24), here(px + 0.15, s * 0.17, 1.12), here(px + 0.05, s * 0.15, 1.03)], 0.010))
        parts += gear_wheel(axle + out * g["wheel_y"], out, g["wheel_r"], g["wheel_w"], 0.300, 10, True)
    painted_object(f"{name}_Piston", parts, leg)
    gear_links(name, g, leg, at)

    # The drag brace: a V from the top of the well to its knee, then a pierced beam to the leg.
    (ux, uz), (kx, kz), (ax, az) = g["brace"]
    parts = [rod(at(ux, -hw - 0.04, uz), at(ux, hw + 0.04, uz), 0.045, seg=18)]
    for s in (-1, 1):
        parts += pierced_beam(at(ux, s * (hw - 0.03), uz), at(kx - 0.07, s * 0.075, kz + 0.10), y, 0.13, 0.10, end=(0.10, 0.09), holes=6)
        parts.append(rod(at(ux, s * (hw - 0.08), uz), at(ux, s * (hw + 0.02), uz), 0.075, seg=20))
        parts.append(bar(at(kx - 0.09, s * 0.075, kz + 0.12), at(kx, s * 0.075, kz), y, 0.04, 0.11))
        parts.append(rod(at(kx, s * 0.055, kz), at(kx, s * 0.10, kz), 0.055, seg=18))
    t = 0.72  # a cross piece above the knee
    cx, cz, cw = ux + (kx - ux) * t, uz + (kz - uz) * t, hw + (0.075 - hw) * t
    parts.append(bar(at(cx, -cw, cz), at(cx, cw, cz), fwd, 0.07, 0.05))
    painted_object(f"{name}_Brace_Upper", parts, root, origin=at(ux, uz))
    parts = pierced_beam(at(kx + 0.02, kz - 0.03), at(ax - 0.02, az + 0.03), fwd + up, 0.10, 0.075, end=(0.085, 0.06), holes=8)
    parts.append(rod(at(kx, -0.05, kz), at(kx, 0.05, kz), 0.05, seg=18))
    parts.append(rod(at(ax, -0.045, az), at(ax, 0.045, az), 0.045, seg=18))
    painted_object(f"{name}_Brace_Lower", parts, root, origin=at(kx, kz))

    # The lock link between the knee and the leg.
    (lx, lz), length = g["lock"]
    knee, end = at(kx, kz), at(lx, lz)
    mid = fold(knee, end, length, length, up)
    for part, a, b in (("Front", knee, mid), ("Back", end, mid)):
        parts = [bar(a, b, y, 0.05, 0.055), rod(a - y * 0.035, a + y * 0.035, 0.038, seg=14), rod(b - y * 0.035, b + y * 0.035, 0.034, "grey", 14)]
        painted_object(f"{name}_Lock_{part}", parts, root, origin=a)


def build_nose_gear(root):
    g = S.NOSE_GEAR
    name = "Gear_Nose"
    at = lambda x, out, z=None: L(x, out if z is not None else 0.0, out if z is None else z)
    px, pz = g["pivot"]
    pivot = at(px, pz)
    y, fwd, up = Vector((0, 1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))
    hw = g["half_width"]

    # The leg: the strut's housing, side braces up to its pins, and the steering collar.
    parts = [(*lathe([(0.0, 3.70), (0.075, 3.70), (0.088, 3.68), (0.088, 3.50), (0.082, 3.48), (0.082, 3.02), (0.10, 3.0), (0.10, 2.93),
                      (0.118, 2.91), (0.118, 2.80), (0.105, 2.79), (0.105, 2.72), (0.12, 2.71), (0.12, 2.65), (0.09, 2.64)], 32,
                     base=at(px, 0), end_cap=False), "light")]
    parts.append((*lathe([(0.086, 2.62), (0.10, 2.62), (0.10, 2.65)], 32, base=at(px, 0), start_cap=False, end_cap=False), "hose"))
    for s in (-1, 1):
        parts.append(rod(at(px, s * 0.06, 2.98), at(px, s * (hw - 0.02), pz - 0.02), 0.034, seg=16))
        parts.append(rod(at(px, s * 0.07, 3.36), at(px, s * (hw - 0.03), pz), 0.024, seg=12))
        parts.append(rod(at(px, s * (hw - 0.07), pz), at(px, s * (hw + 0.02), pz), 0.062, seg=20))
        parts.append(rod(at(px, s * (hw + 0.02), pz), at(px, s * (hw + 0.06), pz), 0.035, METAL, 16))
        # the steering actuators, either side of the collar
        parts.append(rod(at(px - 0.17, s * 0.135, 2.755), at(px + 0.10, s * 0.135, 2.755), 0.036, seg=16))
        parts.append(rod(at(px - 0.23, s * 0.135, 2.755), at(px - 0.17, s * 0.135, 2.755), 0.018, METAL, 12))
        parts.append(bar(at(px - 0.03, s * 0.06, 2.755), at(px - 0.03, s * 0.15, 2.755), up, 0.07, 0.10, "grey"))
    parts.append(rod(at(px, -hw, pz), at(px, hw, pz), 0.040, seg=18))
    # the taxi light's bracket and a valve box on the starboard side
    parts.append((*box(NOSE_X - px + 0.33, -0.15, 2.76, 0.18, 0.11, 0.14), "light"))
    parts.append(bar(at(px - 0.08, -0.12, 2.80), at(px - 0.25, -0.15, 2.78), up, 0.07, 0.03, "grey"))
    parts.append((*box(NOSE_X - px - 0.14, -0.02, 2.88, 0.09, 0.15, 0.13), "grey"))
    bx, bz = g["brace"][2]
    for out in (-0.055, 0.055):
        parts.append(bar(at(px - 0.06, out, bz), at(bx - 0.035, out, bz), y, 0.026, 0.11, "light", (0.026, 0.07)))
    parts.append(rod(at(bx, -0.075, bz), at(bx, 0.075, bz), 0.024, METAL, 12))
    tx, tz = g["torque"][0]
    parts.append(bar(at(px + 0.09, -0.05, tz), at(px + 0.09, 0.05, tz), fwd, 0.09, 0.06))
    for out, r in ((0.05, 0.012), (-0.045, 0.010), (0.075, 0.008)):
        parts.append(hose([at(px + 0.06, out * 3, 3.66), at(px + 0.10, out * 1.4, 3.40), at(px + 0.105, out, 3.10), at(px + 0.135, out, 2.92)], r))
    leg = painted_object(name, parts, root, origin=pivot)

    here = lambda x, out, z: at(x, out, z) - pivot
    axle = here(px, 0, g["axle_z"])
    parts = [rod(here(px, 0, 3.40), here(px, 0, 2.60), 0.080, METAL, 32)]
    parts.append((*lathe([(0.0, 2.62), (0.084, 2.62), (0.084, 2.42), (0.105, 2.36), (0.112, 2.33), (0.112, 2.24), (0.085, 2.20), (0.0, 2.20)], 32,
                         base=here(px, 0, 0)), "light"))
    parts.append(rod(axle - y * 0.16, axle + y * 0.16, 0.058, "light", 20))
    parts.append(rod(axle - y * 0.34, axle + y * 0.34, 0.040, "grey", 16))
    bx, bz = g["torque"][1]
    parts.append(bar(here(px + 0.09, -0.05, bz), here(px + 0.09, 0.05, bz), fwd, 0.10, 0.06))
    parts.append(rod(here(px - 0.10, 0, 2.27), here(px - 0.17, 0, 2.26), 0.028, "grey", 12))  # the towing lug
    for s in (-1, 1):
        parts += gear_wheel(axle + y * s * g["wheel_y"], y * s, g["wheel_r"], g["wheel_w"], 0.215, 8, False)
    painted_object(f"{name}_Piston", parts, leg)
    gear_links(name, g, leg, at)

    (ux, uz), (kx, kz), (ax, az) = g["brace"]
    parts = [rod(at(ux, -hw + 0.03, uz), at(ux, hw - 0.03, uz), 0.040, seg=18)]
    for s in (-1, 1):
        parts.append(bar(at(ux, s * (hw - 0.07), uz), at(kx, s * 0.055, kz), y, 0.06, 0.085, end=(0.045, 0.075)))
        parts.append(rod(at(kx, s * 0.035, kz), at(kx, s * 0.075, kz), 0.042, seg=16))
        parts.append(rod(at(ux, s * (hw - 0.12), uz), at(ux, s * (hw - 0.04), uz), 0.060, seg=18))
    t = 0.75
    cx, cz, cw = ux + (kx - ux) * t, uz + (kz - uz) * t, (hw - 0.07) + (0.055 - hw + 0.07) * t
    parts.append(bar(at(cx, -cw, cz), at(cx, cw, cz), fwd, 0.05, 0.04))
    painted_object(f"{name}_Brace_Upper", parts, root, origin=at(ux, uz))
    parts = pierced_beam(at(kx, kz), at(ax, az), fwd + up, 0.07, 0.055, end=(0.06, 0.05), holes=5)
    parts.append(rod(at(kx, -0.032, kz), at(kx, 0.032, kz), 0.040, seg=16))
    parts.append(rod(at(ax, -0.035, az), at(ax, 0.035, az), 0.036, seg=16))
    painted_object(f"{name}_Brace_Lower", parts, root, origin=at(kx, kz))


def fold(a, b, la, lb, toward):
    """The knee of two links, `la` long from a and `lb` long from b, on the side that `toward` points to."""
    d = b - a
    dist = min(d.length, la + lb)
    along = d.normalized()
    t = (la ** 2 - lb ** 2 + dist ** 2) / (2 * dist)
    side = (toward - along * toward.dot(along)).normalized()
    return a + along * t + side * math.sqrt(max(la ** 2 - t ** 2, 0.0))


def hung_door(root, name, mount_name, rows, pivots, thickness):
    """A door cut from the skin, as rows of points. It hangs from a mount on the line between the two
    `pivots` that slopes with the belly, so it can swing about it."""
    front, back = pivots
    mount = bpy.data.objects.new(mount_name, None)
    mount.empty_display_size = 0.2
    bpy.data.collections["Orbiter"].objects.link(mount)
    mount.parent = root
    mount.location = (front + back) / 2
    mount.rotation_euler = (0, -math.atan2(front.z - back.z, front.x - back.x), 0)
    to_mount = (Matrix.Translation(mount.location) @ mount.rotation_euler.to_matrix().to_4x4()).inverted()
    dv = [to_mount @ p for row in rows for p in row]
    door = new_object(name, dv, grid_faces(len(rows), len(rows[0]), closed=False), ["Tile_Black"], parent=mount,
                      solidify=thickness)
    orient_outward(door)
    return door, to_mount


def door_lining(door, to_mount, rows, edge, panel, frame, lines, extra=()):
    """The door's inner face: a lining a little above the skin with frames along `lines`, each a list of
    (share of the length, share of the width) points and a paint. `edge` is the lining's margin, in meters."""
    n, m = len(rows) - 1, len(rows[0]) - 1

    def spot(u, v, h):
        i, j = min(int(u * n), n - 1), min(int(v * m), m - 1)
        s, t = u * n - i, v * m - j
        p = rows[i][j].lerp(rows[i][j + 1], t).lerp(rows[i + 1][j].lerp(rows[i + 1][j + 1], t), s)
        du, dv = rows[i + 1][j] - rows[i][j], rows[i][j + 1] - rows[i][j]
        normal = du.cross(dv).normalized()
        return to_mount @ (p + normal * math.copysign(h, normal.z))
    length = sum((b[m // 2] - a[m // 2]).length for a, b in zip(rows, rows[1:]))
    width = sum((b - a).length for a, b in zip(rows[n // 2], rows[n // 2][1:]))
    eu, ev = edge / length, edge / width
    parts = []
    nu, nv = 14, 6
    rings = []
    for h in (0.03, panel):
        rings.append([spot(eu + (1 - 2 * eu) * i / nu, ev + (1 - 2 * ev) * j / nv, h) for i in range(nu + 1) for j in range(nv + 1)])
    top = grid_faces(nu + 1, nv + 1, closed=False)
    count = len(rings[0])
    rim = [j for j in range(nv + 1)] + [i * (nv + 1) + nv for i in range(1, nu + 1)] + \
        [nu * (nv + 1) + j for j in range(nv - 1, -1, -1)] + [i * (nv + 1) for i in range(nu - 1, 0, -1)]
    faces = [tuple(q + count for q in f) for f in top] + top
    faces += [(a, b, b + count, a + count) for a, b in zip(rim, rim[1:] + rim[:1])]
    parts.append((rings[0] + rings[1], faces, "liner"))
    for points, wide, paint in lines:
        dense = []
        for (u0, v0), (u1, v1) in zip(points, points[1:]):
            k = max(1, int(max(abs(u1 - u0) * n, abs(v1 - v0) * m)))
            dense += [(u0 + (u1 - u0) * q / k, v0 + (v1 - v0) * q / k) for q in range(k)]
        dense.append(points[-1])
        rings = []
        for k, (u, v) in enumerate(dense):
            a, b = dense[max(k - 1, 0)], dense[min(k + 1, len(dense) - 1)]
            du, dv = (b[0] - a[0]) * length, (b[1] - a[1]) * width
            q = math.hypot(du, dv)
            su, sv = -dv / q * wide / 2 / length, du / q * wide / 2 / width
            rings.append([spot(u + su, v + sv, panel - 0.01), spot(u + su, v + sv, frame), spot(u - su, v - sv, frame), spot(u - su, v - sv, panel - 0.01)])
        parts.append((*loft(rings), paint))
    for u, v, su, sv, h, paint in extra:  # fittings: boxes on the lining
        c = [spot(u + a * su / length / 2, v + b * sv / width / 2, z) for z in (panel - 0.01, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        parts.append(([*c], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], paint))
    return parts, spot


def build_main_door(root, side, sign):
    """The main gear's door. It hangs from goosenecks on a hinge line outboard of its edge and above it."""
    gap = 0.012
    (x0, x1), (y0, y1) = S.MAIN_WELL["x"], S.MAIN_WELL["y"]
    rows = []
    for k in range(21):
        x = x0 + gap + (x1 - x0 - 2 * gap) * k / 20
        ys = [y1 - gap - (y1 - y0 - 2 * gap) * j / 10 for j in range(11)]
        rows.append([L(x, sign * y, wing_surface_at(x, y)[1]) for y in ys])
    out, up = S.MAIN_DOOR_HINGE
    off = Vector((0, sign * out, up))
    door, to_mount = hung_door(root, f"Gear_Door_Main_{side}", f"Gear_Door_Main_Mount_{side}", rows,
                               (rows[0][0] + off, rows[-1][0] + off), 0.05)
    v0, v1 = 0.035, 0.965
    lines = [([(0.014, v0), (0.986, v0), (0.986, v1), (0.014, v1), (0.014, v0)], 0.035, "green")]
    lines += [([(u, v0), (u, v1)], 0.028, "green") for u in (0.17, 0.44, 0.71, 0.88)]
    lines += [([(0.17, 0.5), (0.44, 0.5)], 0.024, "green"), ([(0.17, 0.32), (0.27, 0.46), (0.36, 0.46), (0.44, 0.30)], 0.022, "green")]
    fittings = [(u, 0.978, 0.05, 0.05, 0.105, "dark") for u in (0.03, 0.25, 0.5, 0.75, 0.97)]  # latches along the free edge
    rod_x, _, rod_in = S.MAIN_DOOR_ROD
    ru, rv = (rod_x - x0) / (x1 - x0), rod_in / (y1 - y0)
    fittings.append((ru, rv, 0.09, 0.08, 0.13, "light"))
    parts, spot = door_lining(door, to_mount, rows, 0.02, 0.065, 0.085, lines, fittings)
    for u in (0.125, 0.46, 0.83):  # goosenecks from the lining around the well's edge to the hinge line
        x = x0 + (x1 - x0) * u
        hinge = to_mount @ (rows[0][0].lerp(rows[-1][0], u) + off)
        p = [spot(u, 0.13, 0.07), spot(u, 0.05, 0.12), spot(u, 0.02, 0.20)]
        p.append((p[2] + hinge) / 2 + Vector((0, 0, 0.05)))
        p.append(hinge)
        for a, b in zip(p, p[1:]):
            parts.append(bar(a, b, (1, 0, 0), 0.06, 0.045, "green"))
        parts.append(rod(hinge - Vector((0.05, 0, 0)), hinge + Vector((0.05, 0, 0)), 0.03, "grey", 12))
    painted_object(f"Gear_Door_Main_Lining_{side}", parts, door)
    # the rod that pulls the door shut: a cylinder in the well and a rod on the door, which animate.py aims at each other
    ry, rz = S.MAIN_DOOR_ROD[1]
    inside = L(rod_x, sign * ry, rz)
    on_door = to_mount.inverted() @ spot(ru, rv, 0.13)
    way = (on_door - inside).normalized()
    painted_object(f"Gear_Door_Main_Cylinder_{side}", [rod(inside, inside + way * 0.42, 0.030), rod(inside - way * 0.03, inside + way * 0.04, 0.042, "grey", 12)],
                   root, origin=inside)
    e = bpy.data.objects.new(f"Gear_Door_Main_Rod_End_{side}", None)  # where the rod holds the door
    e.empty_display_size = 0.05
    bpy.data.collections["Orbiter"].objects.link(e)
    e.parent, e.location = door, spot(ru, rv, 0.13)
    painted_object(f"Gear_Door_Main_Rod_{side}", [rod(on_door, on_door - way * 0.58, 0.018, METAL, 12), rod(on_door, on_door - way * 0.05, 0.030, "grey", 12)],
                   root, origin=on_door)


def build_main_well(root, side, sign):
    """The well: walls and a ceiling, open at the bottom, with frames, pipes and the brace's brackets."""
    (x0, x1), (y0, y1) = S.MAIN_WELL["x"], S.MAIN_WELL["y"]
    top_z = S.MAIN_WELL["top_z"]
    floor = lambda x, y: wing_surface_at(x, y)[1]
    lid = lambda x, y: min(top_z, wing_surface_at(x, y)[0] - 0.08)  # under the wing's top
    at = lambda x, y, z: L(x, sign * y, z)
    low, _ = main_well(sign, 2.0, top_z)
    rim = [a.lerp(b, t) for a, b in zip(low, low[1:] + low[:1]) for t in [k / 8 for k in range(8)]]
    levels = []
    for t in (0.0, 0.12, 0.35, 0.65, 1.0):
        ring = []
        for p in rim:
            x, y = NOSE_X - p.x, abs(p.y)
            z0 = floor(x, y) + 0.005
            ring.append(Vector((p.x, p.y, z0 + (lid(x, y) - z0) * t)))
        levels.append(ring)
    parts = [(*loft(levels, cap_start=False, cap_end=False), "well")]
    grid = [(x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * j / 8) for i in range(9) for j in range(9)]
    parts.append(([at(x, y, lid(x, y)) for x, y in grid], grid_faces(9, 9, closed=False), "well"))
    # the opening's frame, in green primer
    e = 0.022
    corners = [(x0 + e, y0 + e), (x1 - e, y0 + e), (x1 - e, y1 - e), (x0 + e, y1 - e)]
    for (xa, ya), (xb, yb) in zip(corners, corners[1:] + corners[:1]):
        for k in range(6):
            xs, ys = [xa + (xb - xa) * q / 6 for q in (k, k + 1)], [ya + (yb - ya) * q / 6 for q in (k, k + 1)]
            parts.append(bar(at(xs[0], ys[0], floor(xs[0], ys[0]) + 0.05), at(xs[1], ys[1], floor(xs[1], ys[1]) + 0.05), (0, 0, 1), 0.07, 0.03, "green"))
    # upright frames on both side walls, and their beams across the ceiling
    for k in range(1, 8):
        x = x0 + (x1 - x0) * k / 8
        for y in (y0 + 0.02, y1 - 0.02):
            parts.append(bar(at(x, y, floor(x, y) + 0.08), at(x, y, lid(x, y) - 0.02), (1, 0, 0), 0.05, 0.035, "grey"))
        if k not in (2, 3, 4):  # the stowed wheels fill the height here
            parts.append(bar(at(x, y0 + 0.02, lid(x, y0) - 0.01), at(x, y1 - 0.02, lid(x, y1) - 0.01), (1, 0, 0), 0.05, 0.02, "grey"))
    for y, dz, r, paint in ((y0 + 0.055, 0.30, 0.016, "light"), (y0 + 0.055, 0.36, 0.012, "light"), (y0 + 0.055, 0.44, 0.02, "hose"),
                            (y1 - 0.055, 0.40, 0.014, "light"), (y1 - 0.055, 0.47, 0.02, "hose")):
        parts.append(hose([at(x, y, floor(x, y) + dz) for x in (x0 + 0.05, x0 + 1.0, x0 + 2.0, x0 + 2.9, x1 - 0.05)], r, paint))
    for x, y, sx, sy, sz, paint in ((23.2, y0 + 0.10, 0.45, 0.16, 0.25, "grey"), (23.55, y1 - 0.10, 0.30, 0.15, 0.20, "dark"),
                                    (22.55, y0 + 0.09, 0.30, 0.13, 0.20, "light"), (24.16, 3.1, 0.18, 0.40, 0.22, "dark"), (24.18, 3.85, 0.14, 0.30, 0.3, "grey")):
        parts.append((*box(NOSE_X - x, sign * y, lid(x, y) - 0.24, sx, sy, sz), paint))
    g = S.MAIN_GEAR
    for (px, pz), half in ((g["pivot"], g["half_width"] + 0.09), (g["brace"][0], g["half_width"] + 0.05)):  # what the pins turn in
        for s in (-1, 1):
            y = g["y"] + s * half
            wall = y0 if s < 0 else y1
            parts.append(bar(at(px, y, pz), at(px, wall, pz), (0, 0, 1), 0.16, 0.16, "light", (0.26, 0.24)))
    painted_object(f"Fuselage_Main_Wheel_Well_{side}", parts, root)


def build_nose_doors(root):
    # The nose doors are the piece of skin that the wheel well's opening leaves out, in two halves.
    xs = well_stations()
    for side, sign in (("Left", 1), ("Right", -1)):
        rows = []
        for x in [xs[0] + 0.012] + xs[1:-1] + [xs[-1] - 0.012]:
            edge = well_edge(x)
            across = [edge + 0.5 + (179.6 - edge - 0.5) * k / 8 for k in range(9)]
            rows.append([L(*nose_point(x, sign * a)) for a in across])
        door, to_mount = hung_door(root, f"Gear_Door_Nose_{side}", f"Gear_Door_Nose_Mount_{side}", rows, (rows[0][0], rows[-1][0]), 0.045)
        lines = [([(0.012, 0.05), (0.988, 0.05), (0.988, 0.90), (0.012, 0.90), (0.012, 0.05)], 0.075, "rib")]
        lines += [([(0.02, 0.42), (0.98, 0.42)], 0.065, "rib")]
        lines += [([(u, 0.05), (u, 0.90)], 0.035, "rib") for u in (0.17, 0.34, 0.51, 0.68, 0.85)]
        count = 40  # the striped seal along the edge where the doors meet
        lines += [([(k / count, 0.965), ((k + 1) / count, 0.965)], 0.03, "stripe" if k % 2 else "rib") for k in range(count)]
        parts, spot = door_lining(door, to_mount, rows, 0.02, 0.06, 0.085, lines)
        for u in (0.09, 0.42, 0.72):  # the hinge arms
            parts.append(bar(spot(u, 0.62, 0.08), spot(u, 0.10, 0.17), (1, 0, 0), 0.05, 0.05, "light", (0.06, 0.07)))
            parts.append(bar(spot(u, 0.10, 0.17), spot(u, 0.04, 0.07), (1, 0, 0), 0.06, 0.07, "light"))
        painted_object(f"Gear_Door_Nose_Lining_{side}", parts, door)


def build_nose_well(root):
    """Walls up from the opening's edge to a flat ceiling, with frames, pipes and the brace's brackets."""
    w = S.NOSE_WELL
    xs = well_stations()
    rim = [(x, nose_point(x, well_edge(x))) for x in xs]
    port = [L(*p) for _, p in rim]
    ends = [[L(*nose_point(x, a)) for a in [well_edge(x) + (180.0 - well_edge(x)) * k / 6 for k in range(1, 7)]]
            for x in (xs[-1], xs[0])]
    flip = lambda p: Vector((p.x, -p.y, p.z))
    ring = port + ends[0] + [flip(p) for p in reversed(ends[0][:-1])] + [flip(p) for p in reversed(port)]
    ring += [flip(p) for p in ends[1]] + list(reversed(ends[1][:-1]))
    levels = [[Vector((p.x, p.y, p.z + (w["top_z"] - p.z) * t)) for p in ring] for t in (0.0, 0.12, 0.35, 0.65, 1.0)]
    parts = [(*loft(levels, cap_start=False), "well")]
    x0, x1, half, top = w["x0"], w["x1"], w["y"], w["top_z"]
    for k in range(1, 9):
        x = x0 + (x1 - x0) * k / 9
        low = nose_point(x, well_edge(x)).z
        for s in (-1, 1):
            parts.append(bar(L(x, s * (half - 0.02), low + 0.06), L(x, s * (half - 0.02), top - 0.02), (1, 0, 0), 0.045, 0.035, "grey"))
        parts.append(bar(L(x, -half, top - 0.03), L(x, half, top - 0.03), (1, 0, 0), 0.05, 0.06, "grey"))
    for a, b in zip(rim, rim[1:]):  # the opening's frame
        for s in (-1, 1):
            parts.append(bar(L(a[0], s * (a[1].y - 0.015), a[1].z + 0.035), L(b[0], s * (b[1].y - 0.015), b[1].z + 0.035), (0, 0, 1), 0.05, 0.025, "rib"))
    for s, y, z, r, paint in ((1, 0.055, 4.55, 0.016, "light"), (1, 0.055, 4.62, 0.012, "light"), (-1, 0.055, 4.50, 0.02, "hose"), (-1, 0.055, 4.58, 0.014, "light")):
        parts.append(hose([L(x, s * (half - y), z) for x in (x0 + 0.03, 1.8, 2.8, x1 - 0.03)], r, paint))
    for x, y, z, sx, sy, sz, paint in ((3.0, 0.40, 4.78, 0.5, 0.3, 0.26, "grey"), (3.05, -0.38, 4.80, 0.4, 0.32, 0.22, "dark"), (2.0, 0.0, 4.85, 0.3, 0.5, 0.14, "grey"),
                                       (1.02, 0.25, 4.55, 0.16, 0.3, 0.35, "dark"), (1.02, -0.22, 4.60, 0.14, 0.34, 0.3, "grey")):
        parts.append((*box(NOSE_X - x, y, z, sx, sy, sz), paint))
    g = S.NOSE_GEAR
    for (px, pz), pin in ((g["pivot"], g["half_width"] + 0.05), (g["brace"][0], g["half_width"] - 0.02)):
        for s in (-1, 1):
            parts.append(bar(L(px, s * pin, pz), L(px, s * half, pz), (0, 0, 1), 0.12, 0.12, "light", (0.22, 0.20)))
    painted_object("Fuselage_Nose_Wheel_Well", parts, root)


def shade_gear():
    """Darken the gear's vertex colors where little of the sky is in view, since the web page casts no soft shade."""
    bpy.context.view_layer.update()
    # with the doors hanging open, as they are whenever the gear shows
    doors = [(bpy.data.objects[f"Gear_Door_{w}_{s}"], a) for w, a in (("Main", 96), ("Nose", 88)) for s in ("Left", "Right")]
    for door, angle in doors:
        door.rotation_euler.x = math.radians(angle if door.name.endswith("Left") else -angle)
    dg = bpy.context.evaluated_depsgraph_get()
    painted = [o for o in bpy.data.objects if o.type == 'MESH' and any(m and m.name == "Gear_Finish" for m in o.data.materials)]
    around = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(("Gear_", "Fuselage_", "Wing_"))]
    verts, faces = [], []
    for o in around:
        e = o.evaluated_get(dg)
        mesh = e.to_mesh()
        base = len(verts)
        verts += [e.matrix_world @ v.co for v in mesh.vertices]
        faces += [tuple(base + i for i in p.vertices) for p in mesh.polygons]
        e.to_mesh_clear()
    tree = BVHTree.FromPolygons(verts, faces)
    ways = []
    for k in range(20):  # evenly spread over a dome, more of them near its top
        z = math.sqrt((k + 0.5) / 20)
        a = k * 2.399963
        ways.append(Vector((math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z)))
    for o in painted:
        m = o.matrix_world
        turn = m.to_3x3().normalized()
        colors = o.data.color_attributes["Color"].data
        known = {}
        for k, loop in enumerate(o.data.loops):
            n = (turn @ o.data.corner_normals[k].vector).normalized()
            key = (loop.vertex_index, round(n.x, 1), round(n.y, 1), round(n.z, 1))
            if key not in known:
                p = m @ o.data.vertices[loop.vertex_index].co + n * 0.012
                spin = n.to_track_quat('Z', 'X').to_matrix()
                seen = sum(1.0 if (hit := tree.ray_cast(p, spin @ w, 1.6)[3]) is None else 0.35 * min(hit / 1.6, 1.0) for w in ways) / len(ways)
                known[key] = 0.10 + 0.90 * seen ** 0.8
            c = colors[k].color
            colors[k].color = (c[0] * known[key], c[1] * known[key], c[2] * known[key], 1.0)
    for door, _ in doors:
        door.rotation_euler.x = 0.0


def build_gear(root):
    """Landing gear, each leg with its pivot at the top so it can swing up into its well."""
    for side, sign in (("Left", 1), ("Right", -1)):
        build_main_gear(root, side, sign)
        build_main_well(root, side, sign)
        build_main_door(root, side, sign)
    build_nose_gear(root)
    build_nose_doors(root)
    build_nose_well(root)
    shade_gear()


def orient_outward(obj):
    """Make an open sheet's normals point down (out of the belly), so its thickness grows inward."""
    mesh = obj.data
    if sum((p.normal.z * p.area for p in mesh.polygons), 0.0) > 0:
        mesh.flip_normals()


# ------------------------------------------------------------------------------------------
# Orbiter: crew cabin
# ------------------------------------------------------------------------------------------

def build_cabin(root):
    x0, x1 = S.STATION_CREW_MODULE
    xs = [x0 + (x1 - x0) * i / 60 for i in range(61)]
    rings = []
    for x in xs:
        prof = fuselage_profile(x, 45, inset=0.32)
        rings.append([L(x, y, max(z, 3.75)) for (y, z) in prof])
    v, f = loft(rings)
    # Leave the wall open behind the windows.
    panes = []
    for o in window_outlines():
        cx, ca = (sum(p[i] for p in o) / len(o) for i in (0, 1))
        panes.append([(cx + (x - cx) * 1.05, ca + (a - ca) * 1.05) for x, a in o])

    def behind_glass(c):
        x = NOSE_X - c.x
        a = math.degrees(math.atan2(c.y, c.z - nose_axis_z(x)))
        return any(in_outline(o, x, a) for o in panes)
    f = [face for face, c in zip(f, face_centers(v, f)) if len(face) > 4 or not behind_glass(c)]
    new_object("Cabin_Pressure_Shell", v, f, ["Cabin_Wall"], parent=root, solidify=0.04)

    def deck(z, xa, xb, inset=0.4):
        pts = []
        for x in (xa, xb):
            prof = fuselage_profile(x, 14, inset=inset)
            ys = [abs(y) for (y, zz) in prof if abs(zz - z) < 0.35]
            w = min(ys) if ys else 1.5
            pts.append((x, w))
        (xa, wa), (xb, wb) = pts
        return [L(xa, wa, z), L(xa, -wa, z), L(xb, -wb, z), L(xb, wb, z)]

    parts = []
    for z, xa, xb in ((6.62, 5.1, 8.55), (4.45, 4.25, 8.55)):
        q = deck(z, xa, xb)
        q2 = [p + Vector((0, 0, -0.08)) for p in q]
        parts.append((q + q2, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], 0))
    v, f, mi = combine(parts)
    new_object("Cabin_Decks", v, f, ["Cabin_Wall"], mi, parent=root)

    # Flight deck: forward instrument panel, glareshield, overhead panel, aft station, four seats.
    parts = []
    pv, pf = box(NOSE_X - 5.95, 0, 7.05, 0.35, 2.4, 0.8)
    parts.append((pv, pf, 0))
    pv, pf = box(NOSE_X - 5.76, 0, 7.05, 0.04, 2.1, 0.6)
    parts.append((pv, pf, 1))
    pv, pf = box(NOSE_X - 7.2, 0, 8.05, 0.9, 1.5, 0.12)
    parts.append((pv, pf, 0))
    pv, pf = box(NOSE_X - 8.35, 0, 7.4, 0.35, 3.0, 1.5)
    parts.append((pv, pf, 0))
    pv, pf = box(NOSE_X - 8.15, 0.55, 7.55, 0.04, 0.8, 0.6)
    parts.append((pv, pf, 1))
    pv, pf = box(NOSE_X - 8.15, -0.55, 7.55, 0.04, 0.8, 0.6)
    parts.append((pv, pf, 1))
    v, f, mi = combine(parts)
    new_object("Cabin_Flight_Deck_Panels", v, f, ["Cabin_Panel", "Cabin_Screen"], mi, parent=root)

    def seat(x, y, z):
        sv, sf = box(NOSE_X - x, y, z + 0.45, 0.6, 0.6, 0.12)
        bv, bf = box(NOSE_X - x - 0.32, y, z + 0.9, 0.12, 0.6, 0.95)
        hv, hf = box(NOSE_X - x - 0.3, y, z + 1.45, 0.14, 0.34, 0.25)
        lv, lf = box(NOSE_X - x, y, z + 0.2, 0.3, 0.3, 0.42)
        return [(sv, sf), (bv, bf), (hv, hf), (lv, lf)]
    parts = []
    for (x, y, z) in ((6.0, 0.6, 6.62), (6.0, -0.6, 6.62), (7.15, 0.6, 6.62), (7.15, -0.6, 6.62),
                      (6.6, 1.35, 4.45), (6.6, 0.55, 4.45), (6.6, -0.25, 4.45)):
        parts.extend(seat(x, y, z))
    v, f, mi = combine(parts)
    new_object("Cabin_Seats", v, f, ["Cabin_Seat"], parent=root)

    # Middeck: wall of stowage lockers, avionics bays, the ladder between decks.
    parts = []
    lv, lf = box(NOSE_X - 4.75, 0, 5.4, 0.55, 2.4, 1.85)
    parts.append((lv, lf, 0))
    for r in range(4):
        for c in range(5):
            dv, df = box(NOSE_X - 4.465, -0.96 + c * 0.48, 4.72 + r * 0.45, 0.03, 0.42, 0.38)
            parts.append((dv, df, 1))
    for sgn in (1, -1):
        av, af = box(NOSE_X - 4.9, sgn * 1.55, 5.3, 0.8, 0.5, 1.6)
        parts.append((av, af, 2))
    for k in range(9):
        z = 4.6 + k * 0.23
        rv, rf = box(NOSE_X - 7.75, 1.0, z, 0.05, 0.45, 0.04)
        parts.append((rv, rf, 2))
    for dy in (0.78, 1.22):
        rv, rf = box(NOSE_X - 7.75, dy, 5.55, 0.05, 0.05, 2.1)
        parts.append((rv, rf, 2))
    # galley and sleep stations along the starboard side
    gv, gf = box(NOSE_X - 7.6, -1.35, 5.4, 1.1, 0.6, 1.8)
    parts.append((gv, gf, 0))
    v, f, mi = combine(parts)
    new_object("Cabin_Middeck", v, f, ["Cabin_Locker", "Cabin_Panel", "Engine_Dark"], mi, parent=root)


# ------------------------------------------------------------------------------------------
# Payload bay contents, power system, robot arm
# ------------------------------------------------------------------------------------------

def build_bay(root):
    x0, x1 = S.STATION_PAYLOAD_BAY
    # Bay liner: the lower half of the 15 ft payload envelope.
    rings = []
    for x in [x0 + (x1 - x0) * i / 12 for i in range(13)]:
        ring = []
        for k in range(17):
            a = math.pi * k / 16
            ring.append(L(x, 2.36 * math.cos(a), 6.4 - 2.3 * math.sin(a)))
        rings.append(ring)
    v, f = loft(rings, closed=False)
    new_object("PayloadBay_Liner", v, f, ["Bay_Liner"], parent=root, solidify=0.04)
    # Forward and aft bulkheads of the bay.
    for x, nm in ((x0 + 0.05, "Forward"), (x1 - 0.05, "Aft")):
        ring = [L(x, y, z) for (y, z) in fuselage_profile(x, 14, inset=0.07)]
        c = L(x, 0, 6.0)
        v = ring + [c]
        f = [(i, (i + 1) % len(ring), len(ring)) for i in range(len(ring))]
        new_object(f"PayloadBay_Bulkhead_{nm}", v, f, ["Bay_Liner"], parent=root, solidify=0.05)

    # Orbiter docking system: external airlock with the docking ring on top.
    base = L(x0 + 1.25, 0, 4.4)
    parts = []
    av, af = lathe([(0.0, 0), (0.8, 0), (0.85, 0.1), (0.85, 2.0), (0.8, 2.1), (0.0, 2.1)], 32, base=base)
    parts.append((av, af, 0))
    tv, tf = lathe([(0.0, 2.1), (0.55, 2.1), (0.55, 2.55), (0.0, 2.55)], 24, base=base)
    parts.append((tv, tf, 1))
    rv, rf = lathe([(0.0, 2.55), (0.8, 2.55), (0.8, 2.85), (0.0, 2.85)], 32, base=base)
    parts.append((rv, rf, 1))
    sv, sf = box(base.x, 0, base.z + 0.6, 2.2, 4.0, 0.25)
    parts.append((sv, sf, 1))
    v, f, mi = combine(parts)
    new_object("PayloadBay_Docking_System", v, f, ["Cabin_Locker", "Engine_Metal"], mi, parent=root)

    # Power: fuel cells and cryogenic oxygen and hydrogen tanks under the bay floor.
    parts = []
    for k, dy in enumerate((-1.2, 0.0, 1.2)):
        cv, cf = box(NOSE_X - 9.6, dy, 3.65, 1.0, 0.36, 0.38)
        parts.append((cv, cf, 1))
    for k in range(5):
        x = 13.2 + 2.0 * k
        for dy, r, mat in ((0.75, 0.42, 0), (-0.75, 0.55, 0)):
            sv, sf = lathe([(r * math.sin(math.pi * i / 10), -r * math.cos(math.pi * i / 10)) for i in range(11)],
                           16, base=L(x, dy, 3.6 if r < 0.5 else 3.72))
            parts.append((sv, sf, mat))
    v, f, mi = combine(parts)
    new_object("Power_Fuel_Cells_And_Tanks", v, f, ["Power_Tank", "Power_Cell"], mi, parent=root)


def build_arm(root):
    """Canadarm, stowed along the port sill. Each segment pivots at its joint."""
    sx, sy, sz = S.ARM_SHOULDER
    shoulder = L(sx, sy, sz)
    r = S.ARM_RADIUS
    # base pedestal (fixed)
    v, f = box(shoulder.x, shoulder.y, shoulder.z - 0.3, 0.45, 0.45, 0.6)
    base = new_object("Arm_Base", v, f, ["Arm_Joint"], parent=root)
    # Each segment points along -X (aft) when stowed, built in its parent's frame at its joint.
    def segment(name, length, parent, origin, joint_r=0.24):
        parts = []
        jv, jf = lathe([(0.0, -joint_r), (joint_r, -joint_r), (joint_r, joint_r), (0.0, joint_r)], 16,
                       base=Vector((0, 0, 0)), axis=Vector((0, 1, 0)))
        parts.append((jv, jf, 1))
        bv, bf = lathe([(0.0, 0.0), (r, 0.0), (r, length), (0.0, length)], 16, base=Vector((0, 0, 0)),
                       axis=Vector((-1, 0, 0)))
        parts.append((bv, bf, 0))
        v, f, mi = combine(parts)
        obj = new_object(name, [p + origin for p in v], f, ["Arm_White", "Arm_Joint"], mi, parent=parent,
                         origin=origin)
        return obj
    upper = segment("Arm_Upper_Boom", S.ARM_UPPER, base, shoulder - base.location)
    upper.location = shoulder - base.location
    lower = segment("Arm_Lower_Boom", S.ARM_LOWER, upper, Vector((-S.ARM_UPPER, 0, 0)))
    wrist = segment("Arm_Wrist", S.ARM_WRIST - 0.6, lower, Vector((-S.ARM_LOWER, 0, 0)), joint_r=0.2)
    ev, ef = lathe([(0.0, 0), (0.24, 0), (0.24, 0.6), (0.0, 0.6)], 16, base=Vector((-(S.ARM_WRIST - 0.6), 0, 0)),
                   axis=Vector((-1, 0, 0)))
    v = [p for p in ev]
    end = new_object("Arm_End_Effector", v, ef, ["Arm_Joint"], parent=wrist)
    end.location = Vector((0, 0, 0))
    return base, upper, lower, wrist


# ------------------------------------------------------------------------------------------
# Launch stack: external tank and solid rocket boosters (built standing, in world space)
# ------------------------------------------------------------------------------------------

PAD_DECK_Z = 7.6  # top of the mobile launcher platform


def stack_layout():
    """World positions for the stack on the pad: the tank's axis is the Z axis at X=0."""
    belly_x = -(S.ET_RADIUS + S.ORBITER_BELLY_GAP)
    orbiter_x = belly_x + 2.55  # orbiter root X when standing, so its belly (z=2.55) faces the tank
    srb_base = PAD_DECK_Z
    et_base = srb_base + S.ET_BOTTOM_ABOVE_SRB
    tail = srb_base + S.ORBITER_TAIL_ABOVE_SRB
    orbiter_z = tail + 37.04 - NOSE_X  # nose (x=0) at the top
    return {"orbiter": (orbiter_x, 0.0, orbiter_z), "et_base": et_base, "srb_base": srb_base}


def build_tank(layout):
    zb = layout["et_base"]
    R = S.ET_RADIUS
    prof = []
    # aft dome
    for i in range(9):
        a = math.pi / 2 * i / 8
        prof.append((R * math.sin(a), 1.5 * (1 - math.cos(a))))
    lh2_top = 29.6
    prof.append((R, lh2_top))
    inter_top = lh2_top + 6.9
    prof.append((R, inter_top))
    # LOX tank: a short barrel, then a tangent ogive up to the nose cone and its lightning rod
    barrel_top = inter_top + 0.9
    prof.append((R, barrel_top))
    og_len = S.ET_LENGTH - 1.3 - barrel_top
    rho = (R * R + og_len * og_len) / (2 * R)
    for i in range(1, 17):
        h = og_len * i / 16
        r = math.sqrt(rho * rho - h * h) + R - rho
        prof.append((max(r, 0.35), barrel_top + h))
    prof.append((0.28, S.ET_LENGTH - 0.9))
    prof.append((0.04, S.ET_LENGTH))
    prof.append((0.0, S.ET_LENGTH))
    v, f = lathe([(0.0, 0.0)] + prof, 48, base=Vector((0, 0, zb)))

    def rule(c, n):
        h = c.z - zb
        return 1 if lh2_top < h < inter_top else 0
    mats = [rule(c, n) for c, n in zip(face_centers(v, f), face_normals(v, f))]
    tank = new_object("Tank_External", v, f, ["Tank_Foam", "Tank_Intertank"], mats, collection="Stack")
    # Intertank ribs
    parts = []
    for k in range(36):
        a = 2 * math.pi * k / 36
        p0 = Vector((math.cos(a) * (R + 0.03), math.sin(a) * (R + 0.03), zb + lh2_top + 0.2))
        rv, rf = cylinder_between(p0, p0 + Vector((0, 0, 6.5)), 0.05, 6)
        parts.append((rv, rf, 0))
    # LOX feedline and cable tray down the starboard side, and the orbiter attach struts
    a = math.radians(225)
    p = Vector((math.cos(a) * (R + 0.35), math.sin(a) * (R + 0.35), 0))
    fv, ff = cylinder_between(Vector((p.x, p.y, zb + 1.0)), Vector((p.x, p.y, zb + inter_top)), 0.22, 12)
    parts.append((fv, ff, 1))
    a = math.radians(140)
    p = Vector((math.cos(a) * (R + 0.15), math.sin(a) * (R + 0.15), 0))
    tv, tf = box(p.x, p.y, zb + 18, 0.25, 0.4, 32)
    parts.append((tv, tf, 1))
    belly_x = -(R + S.ORBITER_BELLY_GAP)
    for (z0, dy) in ((zb + 40.5, 0.9), (zb + 40.5, -0.9), (zb + 3.2, 2.4), (zb + 3.2, -2.4)):
        sv, sf = cylinder_between(Vector((-R + 0.1, dy * 0.5, z0)), Vector((belly_x + 0.05, dy, z0 + (1.2 if z0 > zb + 10 else -0.6))), 0.12, 8)
        parts.append((sv, sf, 2))
    v, f, mi = combine(parts)
    new_object("Tank_Fittings", v, f, ["Tank_Intertank", "Tank_Foam", "Tank_Metal"], mi, collection="Stack", parent=tank)
    return tank


def build_booster(layout, side, sign):
    z0 = layout["srb_base"]
    R = S.SRB_RADIUS
    prof = [(0.0, 0.0), (1.9, 0.0), (1.75, 0.7), (1.35, 1.5), (1.1, 1.9),  # nozzle
            (2.6, 1.9), (2.6, 2.1), (R + 0.05, 4.6), (R, 4.7),  # aft skirt
            (R, 39.4), (R * 0.97, 40.4), (1.6, 41.6), (1.15, 42.4)]  # forward skirt and frustum
    for i in range(1, 9):
        t = i / 8
        prof.append((1.15 * math.cos(t * math.pi / 2) ** 0.8, 42.4 + 3.1 * math.sin(t * math.pi / 2)))
    prof[-1] = (0.0, S.SRB_LENGTH)
    v, f = lathe(prof, 40, base=Vector((0, sign * S.SRB_OFFSET_Y, z0)))

    def rule(c, n):
        h = c.z - z0
        if h < 1.95:
            return 1
        return 0
    mats = [rule(c, n) for c, n in zip(face_centers(v, f), face_normals(v, f))]
    obj = new_object(f"Booster_{side}", v, f, ["Booster_White", "Booster_Dark"], mats, collection="Stack")
    # Field joints and attach rings.
    parts = []
    for h in (8.2, 15.9, 23.6, 31.3, 4.7, 39.4):
        rv, rf = lathe([(0.0, h - 0.1), (R + 0.06, h - 0.1), (R + 0.06, h + 0.1), (0.0, h + 0.1)], 40,
                       base=Vector((0, sign * S.SRB_OFFSET_Y, z0)))
        parts.append((rv, rf, 0))
    v, f, mi = combine(parts)
    new_object(f"Booster_{side}_Rings", v, f, ["Booster_Dark"], mi, collection="Stack", parent=obj)
    return obj


# ------------------------------------------------------------------------------------------
# Props for the timeline (hidden in Explore and Inside)
# ------------------------------------------------------------------------------------------

def plume(name, length, r0, r1, mat, collection, parent=None, base=Vector((0, 0, 0)), axis=Vector((0, 0, -1))):
    prof = [(0.0, 0.0), (r0, 0.0)]
    for i in range(1, 13):
        t = i / 12
        prof.append((r0 + (r1 - r0) * math.sin(t * math.pi / 2) * (1 - 0.9 * t ** 6), length * t))
    prof.append((0.0, length))
    v, f = lathe(prof, 20, base=base, axis=axis)
    return new_object(name, v, f, [mat], collection=collection, parent=parent, smooth_angle=80)


def build_props(layout, root, boosters):
    # SSME plumes: in the orbiter's frame, out of each nozzle.
    for name, y, z, exit_x, pitch, yaw in S.SSME:
        m = engine_frame(exit_x, y, z, pitch, yaw)
        axis = (m.to_3x3() @ Vector((0, 0, 1))).normalized()
        plume(f"Prop_Plume_{name}", 16.0, 1.05, 1.6, "Plume_Blue", "Props", parent=root,
              base=m.translation, axis=axis)
    for b, side in zip(boosters, ("Left", "Right")):
        sign = 1 if side == "Left" else -1
        base = Vector((0, sign * S.SRB_OFFSET_Y, layout["srb_base"]))
        plume(f"Prop_Plume_Booster_{side}", 55.0, 1.7, 4.5, "Plume_SRB", "Props", parent=b, base=base)

    # Mobile launcher platform and the pad around it.
    v, f = box(4.0, 0.0, PAD_DECK_Z / 2, 49.0, 41.0, PAD_DECK_Z)
    parts = [(v, f, 0)]
    for (x, y, sx, sy) in ((0.0, 6.36, 5.5, 5.5), (0.0, -6.36, 5.5, 5.5), (-6.0, 0.0, 6.0, 8.0)):
        tv, tf = box(x, y, PAD_DECK_Z + 0.02, sx, sy, 0.06)
        parts.append((tv, tf, 1))
    for y in (5.0, -5.0):  # tail service masts
        tv, tf = box(-9.5, y, PAD_DECK_Z + 4.6, 2.2, 1.6, 9.2)
        parts.append((tv, tf, 0))
    v, f, mi = combine(parts)
    new_object("Prop_Launch_Platform", v, f, ["MLP_Steel", "Trench"], mi, collection="Props")
    v, f = box(4.0, 0.0, -0.05, 160.0, 140.0, 0.1)
    new_object("Prop_Pad_Surface", v, f, ["Pad_Concrete"], collection="Props")

    # Launch smoke: puffs that billow out from the flame trench.
    rnd = random.Random(7)
    parts = []
    for k in range(26):
        a = rnd.uniform(0, 2 * math.pi)
        d = rnd.uniform(12, 34)
        r = rnd.uniform(4, 8)
        c = Vector((4 + d * math.cos(a) * 1.2, d * math.sin(a), r * 0.6))
        sv, sf = lathe([(r * math.sin(math.pi * i / 8), -r * math.cos(math.pi * i / 8)) for i in range(9)], 12, base=c)
        parts.append((sv, sf, 0))
    v, f, mi = combine(parts)
    new_object("Prop_Launch_Smoke", v, f, ["Smoke"], collection="Props", origin=Vector((4, 0, 0)))

    # Dry lakebed at Edwards for the 1977 approach and landing tests.
    v, f = box(-60, 0, -0.05, 420.0, 160.0, 0.1)
    new_object("Prop_Lakebed", v, f, ["Lakebed"], collection="Props")

    # Drag chute, packed in the base of the tail, streams out after touchdown.
    cx = NOSE_X - 34.25
    chute = []
    canopy = lathe([(0.0, -1.2), (3.2, -0.6), (5.4, 0.8), (6.1, 2.6), (5.8, 3.0), (3.0, 0.9), (0.0, 0.2)], 24,
                   base=Vector((-30.0, 0, 0)), axis=Vector((1, 0, 0)))
    chute.append((canopy[0], canopy[1], 0))
    for k in range(12):
        a = 2 * math.pi * k / 12
        rim = Vector((-27.4, 5.9 * math.cos(a), 5.9 * math.sin(a)))
        lv, lf = cylinder_between(Vector((0, 0, 0)), rim, 0.03, 4)
        chute.append((lv, lf, 1))
    v, f, mi = combine(chute)
    origin = Vector((cx, 0, 10.47))  # the housing under the rudder
    new_object("Prop_Drag_Chute", [p + origin for p in v], f, ["Chute_Orange", "Chute"], mi, collection="Props",
               parent=root, origin=origin)

    # Hubble Space Telescope (three copies: in the bay, on the arm, set free).
    hubble_parts = []
    hv, hf = lathe([(0.0, 0.0), (2.14, 0.0), (2.14, 3.6), (1.56, 4.2), (1.56, 12.6), (1.6, 12.8), (1.6, 13.1),
                    (0.0, 13.1)], 32, axis=Vector((1, 0, 0)), base=Vector((-6.55, 0, 0)))
    hubble_parts.append((hv, hf, 0))
    dv, df = box(-6.55 + 13.15, 0, 1.55, 0.08, 3.1, 3.1)  # aperture door, open
    hubble_parts.append((dv, df, 0))
    hubble = combine(hubble_parts)
    arrays = []
    for sgn in (1, -1):
        mv, mf = cylinder_between(Vector((-1.6, sgn * 1.6, 0)), Vector((-1.6, sgn * 3.1, 0)), 0.06, 6)
        arrays.append((mv, mf, 0))
        pv, pf = box(-1.6, sgn * 9.2, 0, 2.5, 12.0, 0.03)
        arrays.append((pv, pf, 1))
    arrays = combine(arrays)
    out = {}
    for tag in ("Stowed", "Grappled", "Free"):
        out[tag] = new_object(f"Prop_Hubble_{tag}", hubble[0], hubble[1], ["Foil_Silver"], collection="Props", parent=root)
    out["Arrays"] = new_object("Prop_Hubble_Arrays", arrays[0], arrays[1], ["Foil_Silver", "Solar_Blue"], arrays[2],
                               collection="Props", parent=out["Free"])

    # A piece of the International Space Station: docking adapter, node, lab, truss and arrays.
    parts = []
    pv, pf = lathe([(0.0, 0.0), (0.8, 0.0), (0.9, 0.3), (1.35, 1.9), (2.1, 2.2), (0.0, 2.2)], 24)
    parts.append((pv, pf, 0))
    nv, nf = lathe([(0.0, 2.2), (2.2, 2.2), (2.2, 9.4), (0.0, 9.4)], 24)
    parts.append((nv, nf, 0))
    # Destiny lab continues straight up from the node, and the main truss crosses above it,
    # parallel to the orbiter's wings, as when a shuttle was docked at the station's front port.
    lv, lf = lathe([(0.0, 9.4), (2.2, 9.4), (2.2, 17.9), (0.0, 17.9)], 24)
    parts.append((lv, lf, 0))
    sv, sf = box(0.0, 0.0, 19.0, 1.2, 1.2, 2.2)
    parts.append((sv, sf, 1))
    tv, tf = box(0.0, 0, 20.8, 1.6, 84.0, 1.6)
    parts.append((tv, tf, 1))
    # Solar array wings at the truss ends, turned edge-on to the truss as when tracking the Sun.
    for y in (-37.0, -27.0, 27.0, 37.0):
        av, af = box(0.0, y, 20.8, 0.05, 9.0, 30.0)
        parts.append((av, af, 2))
        mv, mf = box(0.0, y, 20.8, 0.3, 0.3, 30.6)
        parts.append((mv, mf, 1))
    v, f, mi = combine(parts)
    out["ISS"] = new_object("Prop_Space_Station", v, f, ["ISS_White", "MLP_Steel", "Solar_Gold"], mi, collection="Props",
                            parent=root)

    # Earth below, a curved cap with oceans, land and clouds as vertex colors.
    rnd = random.Random(3)
    R = 3000.0
    n = 180
    verts, faces = [], []
    for i in range(n + 1):
        for j in range(n + 1):
            u = (i / n - 0.5) * 1600
            w = (j / n - 0.5) * 1600
            d = math.hypot(u, w)
            verts.append(Vector((u, w, -(R - math.sqrt(R * R - d * d)))))
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j
            faces.append((a, a + n + 1, a + n + 2, a + 1))
    mesh = bpy.data.meshes.new("Prop_Earth")
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    col = mesh.color_attributes.new("Color", 'BYTE_COLOR', 'POINT')
    for k, v in enumerate(verts):
        p = Vector((v.x / 260, v.y / 260, 0.3))
        land = noise.fractal(p, 0.6, 2.0, 5) + 0.15
        cloud = noise.fractal(Vector((v.x / 90, v.y / 140, 4.0)), 0.7, 2.0, 4)
        if land > 0.35:
            c = (0.12, 0.13, 0.06)
        else:
            c = (0.008, 0.05, 0.16)
        if cloud > 0.25:
            t = min(1.0, (cloud - 0.25) * 2.5)
            c = tuple(a * (1 - t) + 0.85 * t for a in c)
        col.data[k].color = (*c, 1.0)
    mesh.materials.append(MATS["Earth"])
    for p in mesh.polygons:
        p.use_smooth = True
    earth = bpy.data.objects.new("Prop_Earth", mesh)
    earth.location = (20.0, 0.0, 0.0)
    bpy.data.collections["Props"].objects.link(earth)
    out["Earth"] = earth
    return out


def build_environment():
    v, f = box(-60.0, 0, -0.06, 700.0, 60.0, 0.12)
    new_object("Env_Runway", v, f, ["Runway"], collection="Environment")
    parts = []
    for k in range(-14, 6):
        dv, df = box(k * 24.0, 0, 0.005, 12.0, 0.9, 0.02)
        parts.append((dv, df, 0))
    for y in (28.5, -28.5):
        dv, df = box(-60.0, y, 0.005, 700.0, 0.9, 0.02)
        parts.append((dv, df, 0))
    v, f, mi = combine(parts)
    new_object("Env_Runway_Markings", v, f, ["Runway_Paint"], collection="Environment")


# ------------------------------------------------------------------------------------------

def main():
    reset_scene()
    make_materials()
    root = bpy.data.objects.new("Orbiter", None)
    root.empty_display_type = 'ARROWS'
    bpy.data.collections["Orbiter"].objects.link(root)

    build_fuselage(root)
    build_wing(root, 1, "Wing_Left")
    build_wing(root, -1, "Wing_Right")
    build_tail(root)
    build_pods(root)
    build_body_flap(root)
    build_engines(root)
    build_windows(root)
    build_nose_thrusters(root)
    build_markers(root)
    build_gear(root)
    build_cabin(root)
    build_bay(root)
    build_arm(root)

    layout = stack_layout()
    build_tank(layout)
    boosters = [build_booster(layout, "Left", 1), build_booster(layout, "Right", -1)]
    build_props(layout, root, boosters)
    build_environment()

    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("Saved", BLEND)


if __name__ == "__main__":
    main()
