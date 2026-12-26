"""Makes scan/columbia_scorched.glb: the outside of the real Columbia after reentry, from the Smithsonian's CC0 scan.

    python scripts/scorched.py apollo_exterior-150k-4096.glb      (with the `bpy` module; only needed once)

The scan is in the Smithsonian's open access bucket, under 3d/d8c6457e-4ebc-11ea-b77f-2e728ce88125/resources/.
FIT turns and moves it (in meters) so that its cone and heat shield lie on ours, to about 1.5 cm, with the
hatch on the same side. The museum shows
the hatch on its own, so the opening gets a plate with the look of the cone's other side, and a window. The scan's
normal maps are left out: with this many faces they add little, and phones need the memory for the rocket's skin.
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "scan", "columbia_scorched.glb")
FIT = ((-0.17121106, -0.43556175, 0), (-0.01089895, 0.00800289, 1.15101148))          # rotation vector, offset
FACES = {"shell": 16000, "top": 26000, "filler": 1500}
PICTURE = 2048


def cone(deg, z, lift=0.0):
    """A point on the cone at a height above the heat shield; 0 degrees is the hatch, at -Y."""
    r = (76.2 + (20.5 - 76.2) * (z / 0.0254 - 21.4) / 85.6) * 0.0254
    a = math.radians(deg)
    out = Vector((math.sin(a), -math.cos(a), 0))
    n = (out * 0.838 + Vector((0, 0, 0.545))).normalized()
    return out * r + Vector((0, 0, z)) + n * lift, n


def pixels(image):
    a = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(a)
    return a.reshape(image.size[1], image.size[0], 4)


def hatch_picture(shell, size=256):
    """The cone's surface opposite the hatch, seen square on."""
    me = shell.data
    me.calc_loop_triangles()
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [t.vertices for t in me.loop_triangles])
    uv = me.uv_layers[0].data
    src = pixels(next(n for n in me.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and "diffuse" in n.image.name).image)
    out = np.ones((size, size, 4), np.float32)
    for j in range(size):
        for i in range(size):
            p, n = cone(196 + 34 * (i / size - 0.5), 0.98 + 0.72 * j / size, 0.3)
            hit, _, k, _ = tree.ray_cast(p, -n)
            if k is None:
                continue
            t = me.loop_triangles[k]
            a, b, c = (me.vertices[v].co for v in t.vertices)
            u, v, w = b - a, c - a, hit - a
            d = u.dot(u) * v.dot(v) - u.dot(v) ** 2 or 1e-12
            s, r = (v.dot(v) * w.dot(u) - u.dot(v) * w.dot(v)) / d, (u.dot(u) * w.dot(v) - u.dot(v) * w.dot(u)) / d
            q = uv[t.loops[0]].uv * (1 - s - r) + uv[t.loops[1]].uv * s + uv[t.loops[2]].uv * r
            out[j, i] = src[int(q.y % 1 * src.shape[0]) % src.shape[0], int(q.x % 1 * src.shape[1]) % src.shape[1]]
    out[..., :3] = np.clip(out[..., :3] * (1.42, 1.38, 1.3), 0, 1)                    # the hatch side was scorched less
    im = bpy.data.images.new("scorched_hatch", size, size)
    im.pixels.foreach_set(out.ravel())
    im.pack()
    return im


def surface(name, color=(1, 1, 1), rough=0.8, metal=0.0, image=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if image:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image
        nt.links.new(t.outputs[0], p.inputs["Base Color"])
    return m


def patch(width, z0, z1, lift, mat, n=24):
    """A rounded panel lying on the cone, `width` meters across."""
    v, f, uv = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = 2 * i / n - 1, 2 * j / n - 1
            x, y = x * (1 - 0.06 * y ** 6), y * (1 - 0.06 * x ** 6)
            z = z0 + (z1 - z0) * (y + 1) / 2
            r = math.hypot(*cone(0, z)[0][:2])
            v.append(cone(math.degrees(width / 2 * x / r), z, lift)[0])
    for j in range(n):
        for i in range(n):
            k = j * (n + 1) + i
            f.append((k, k + 1, k + n + 2, k + n + 1))
            uv += [(i / n, j / n), ((i + 1) / n, j / n), ((i + 1) / n, (j + 1) / n), (i / n, (j + 1) / n)]
    me = bpy.data.meshes.new("Hatch")
    me.from_pydata(v, [], f)
    layer = me.uv_layers.new(name="UVMap")
    for q, t in zip(layer.data, uv):
        q.uv = t
    me.materials.append(mat)
    o = bpy.data.objects.new("Hatch", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
    bpy.context.view_layer.update()
    turn = Vector(FIT[0])
    fit = Matrix.Rotation(math.radians(3), 4, "Z") @ Matrix.Translation(FIT[1]) @ Matrix.Rotation(turn.length, 4, turn.normalized()) @ Matrix.Scale(0.01, 4)
    parts = {k: next(o for o in bpy.data.objects if o.type == 'MESH' and k in o.name) for k in FACES}
    for o in parts.values():
        o.data.transform(fit @ o.matrix_world)
        o.parent = None
        o.matrix_world.identity()
    hatch = hatch_picture(parts["shell"])
    for k, o in parts.items():
        images = {n.image.name.split("-")[-1]: n.image for n in o.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and n.image}
        for im in images.values():
            im.scale(PICTURE, PICTURE)
            im.pack()
        o.data.materials[0] = surface(f"Scorched_{k.title()}", rough=0.82, image=images["diffuse"]) if images else surface("Scorched_Window", (0.008, 0.01, 0.014), 0.5)
        d = o.modifiers.new("fewer", 'DECIMATE')
        d.ratio = min(1, FACES[k] / len(o.data.polygons))
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=d.name)
    plate = patch(0.98, 1.05, 1.82, -0.035, surface("Scorched_Hatch", image=hatch))
    window = patch(0.23, 1.36, 1.53, -0.027, bpy.data.materials["Scorched_Window"], 8)
    for o in list(bpy.data.objects):
        if o not in (*parts.values(), plate, window):
            bpy.data.objects.remove(o)
    for o in bpy.data.objects:
        for p in o.data.polygons:
            p.use_smooth = True
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts["shell"]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = "Columbia_Scorched"
    bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_image_format='JPEG', export_image_quality=86)
    print(len(o.data.polygons), "faces,", round(os.path.getsize(OUT) / 1e6, 1), "MB")


main()
