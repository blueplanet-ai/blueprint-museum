"""
Paint the clean MP4/4 livery and bake it into one texture (textures/livery.jpg).

    python -c "exec(open('scripts/texture.py').read())"     (after build_model.py)

The livery is drawn by a shader in world coordinates, so it lines up across the separate body
pieces: white body, the red-orange band around the windscreen, bare carbon below it, red rear sidepods and tail,
red rear-wing endplates, and the #12 on the nose and endplates. No sponsor logos.
Cycles then bakes it to an atlas, and the body material uses that image (glTF can't carry shaders).
"""

import math
import os

import bpy
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "scripts")
MODEL_DIR = os.path.dirname(HERE)
TEX_DIR = os.path.join(MODEL_DIR, "textures")
SIZE = 4096
XF = 2.875 / 2
FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"


def linear(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


RED = linear("e63a24")      # Rocket Red, averaged from daylight photos
WHITE = linear("f4f4f0")


def number_images():
    """'12' in a heavy grotesque, red for the nose, white with a black edge for the endplates."""
    os.makedirs(TEX_DIR, exist_ok=True)
    font = ImageFont.truetype(FONT, 420)
    out = {}
    for key, fill, stroke in (("nose", (230, 58, 36, 255), None), ("plate", (250, 250, 248, 255), (12, 12, 12, 255))):
        im = Image.new("RGBA", (640, 480), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        kw = dict(font=font, fill=fill, anchor="mm")
        if stroke:
            kw.update(stroke_width=18, stroke_fill=stroke)
        d.text((320, 250), "12", **kw)
        path = os.path.join(TEX_DIR, f"number_{key}.png")
        im.save(path)
        out[key] = bpy.data.images.load(path, check_existing=True)
    return out


class G:
    """A tiny expression builder over shader math nodes."""

    def __init__(self, tree):
        self.t = tree
        self.n = tree.nodes
        self.l = tree.links

    def math(self, op, a, b=None, clamp=False):
        node = self.n.new("ShaderNodeMath")
        node.operation = op
        node.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                node.inputs[i].default_value = v
            else:
                self.l.new(v, node.inputs[i])
        return node.outputs[0]

    def add(self, a, b): return self.math('ADD', a, b)
    def sub(self, a, b): return self.math('SUBTRACT', a, b)
    def mul(self, a, b): return self.math('MULTIPLY', a, b)
    def gt(self, a, b): return self.math('GREATER_THAN', a, b)
    def lt(self, a, b): return self.math('LESS_THAN', a, b)
    def mx(self, a, b): return self.math('MAXIMUM', a, b)
    def mn(self, a, b): return self.math('MINIMUM', a, b)
    def absf(self, a): return self.math('ABSOLUTE', a)
    def frac(self, a): return self.math('FRACT', a)
    def AND(self, *xs):
        r = xs[0]
        for x in xs[1:]:
            r = self.mul(r, x)
        return r

    def between(self, v, lo, hi):
        return self.mul(self.gt(v, lo), self.lt(v, hi))

    def mix(self, mask, a, b):
        node = self.n.new("ShaderNodeMix")
        node.data_type = 'RGBA'
        self.l.new(mask, node.inputs["Factor"])
        for sock, v in ((node.inputs[6], a), (node.inputs[7], b)):
            if isinstance(v, tuple):
                sock.default_value = (*v, 1)
            else:
                self.l.new(v, sock)
        return node.outputs[2]

    def combine(self, a, b, c=0.0):
        node = self.n.new("ShaderNodeCombineXYZ")
        for i, v in enumerate((a, b, c)):
            if isinstance(v, (int, float)):
                node.inputs[i].default_value = v
            else:
                self.l.new(v, node.inputs[i])
        return node.outputs[0]

    def image(self, img, vector):
        node = self.n.new("ShaderNodeTexImage")
        node.image = img
        node.extension = 'CLIP'
        self.l.new(vector, node.inputs["Vector"])
        return node.outputs["Color"], node.outputs["Alpha"]


def livery_shader(mat, numbers):
    tree = mat.node_tree
    tree.nodes.clear()
    g = G(tree)
    geo = tree.nodes.new("ShaderNodeNewGeometry")
    sep = tree.nodes.new("ShaderNodeSeparateXYZ")
    g.l.new(geo.outputs["Position"], sep.inputs[0])
    nsep = tree.nodes.new("ShaderNodeSeparateXYZ")
    g.l.new(geo.outputs["True Normal"], nsep.inputs[0])
    x, y, z = sep.outputs
    nx, ny, nz = nsep.outputs
    u = g.sub(XF, x)            # rearward from the front axle
    ay = g.absf(y)

    # 1. Red band around the windscreen (photos 01, 08, 13, 22 and 31). The white nose ends in a
    #    rounded point just ahead of the glass. The back edge slants from the mirror's foot, which
    #    stands on white, forward and down to the lower edge.
    LOWER = 0.39
    ahead = g.mx(g.sub(0.15, u), 0.0)
    w_top = g.mul(g.math('POWER', ahead, 0.7), 0.62)
    back = g.sub(0.70, g.mul(g.mx(g.sub(0.55, z), 0.0), 0.90))
    tub = g.AND(g.gt(u, 0.001), g.lt(ay, 0.32))
    chevron = g.AND(tub, g.gt(z, LOWER), g.lt(u, back), g.gt(ay, w_top))
    # Below the painted cockpit sides the tub is bare dark carbon, from the front wheels back into the inlets
    bare = g.AND(tub, g.lt(z, LOWER))
    # The dash cowl under the windscreen is black
    cowl = g.AND(g.between(u, 0.215, 0.672), g.gt(z, 0.42),
                 g.lt(ay, g.mul(g.math('POWER', g.mx(g.sub(u, 0.200), 0.0), 0.42), 0.268)))

    # 2. Rear bodywork (photos 13, 14 and 18): behind a diagonal up the sidepod flank, from 1.73 m
    #    behind the front axle at the foot to 1.97 m at the top edge. Over the top the edge runs back
    #    towards the centreline, and further back again as it climbs the engine cover.
    flank = g.mul(g.sub(g.mn(z, 0.46), 0.09), 0.65)
    inward = g.mul(g.mx(g.sub(0.66, ay), 0.0), 0.55)
    climb = g.mul(g.mx(g.sub(z, 0.50), 0.0), 0.90)
    rear = g.AND(g.gt(u, g.add(g.add(1.73, flank), g.add(inward, climb))), g.lt(u, 3.05), g.lt(ay, 0.75))

    # 3. Rear wing endplates are red all over (their inner faces are a separate black part)
    plates = g.AND(g.gt(u, 2.88), g.gt(ay, 0.48))
    red = g.mx(g.mx(chevron, rear), plates)

    col = g.mix(red, WHITE, RED)
    col = g.mix(bare, col, linear("272523"))
    col = g.mix(cowl, col, linear("1b1b1c"))

    # 4. Shut lines: the access panel ahead of each side outlet, and where the nose meets the tub
    inside = g.AND(g.between(u, 0.948, 1.136), g.between(z, 0.112, 0.418))
    outside = g.AND(g.between(u, 0.951, 1.133), g.between(z, 0.115, 0.415))
    panel = g.AND(g.sub(inside, outside), g.gt(ay, 0.60), g.gt(g.absf(ny), 0.6))
    col = g.mix(panel, col, (0.10, 0.10, 0.10))
    seam = g.AND(g.lt(g.absf(u), 0.0025), g.lt(ay, 0.30))
    col = g.mix(seam, col, (0.05, 0.05, 0.05))

    # 5. Numbers: projected from above onto the nose, and from the side onto the endplates
    # The nose number is projected along a line tilted 30 degrees down onto the sloping nose
    a = math.radians(30)
    xc, zc = XF + 0.45, 0.355
    v_axis = g.add(g.mul(g.sub(x, xc), -math.cos(a)), g.mul(g.sub(z, zc), math.sin(a)))
    nose_vec = g.combine(g.add(0.5, g.mul(y, 1 / 0.30)), g.add(0.5, g.mul(v_axis, 1 / 0.225)))
    nc, na = g.image(numbers["nose"], nose_vec)
    nose_mask = g.AND(na, g.gt(nz, 0.2), g.lt(ay, 0.2), g.between(u, -0.75, -0.1))
    col = g.mix(nose_mask, col, nc)
    side = g.math('SIGN', y)
    # Reads front to back on both sides; high on the plate and towards its back edge (photo 18)
    plate_vec = g.combine(g.add(0.5, g.mul(g.sub(u, 3.27), g.mul(side, 1 / 0.36))), g.add(0.5, g.mul(g.sub(z, 0.70), 1 / 0.27)))
    pc, pa = g.image(numbers["plate"], plate_vec)
    plate_mask = g.AND(pa, plates, g.gt(g.absf(ny), 0.8), g.gt(g.mul(ny, side), 0.0))
    col = g.mix(plate_mask, col, pc)

    em = tree.nodes.new("ShaderNodeEmission")
    g.l.new(col, em.inputs["Color"])
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    g.l.new(em.outputs[0], out.inputs["Surface"])
    return tree


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MODEL_DIR, "mclaren_mp4_4.blend"))
    mat = bpy.data.materials["Livery"]
    objs = [o for o in bpy.data.objects if o.type == 'MESH' and any(s.material == mat for s in o.material_slots)]
    print("baking", [o.name for o in objs])

    # One shared UV atlas across all livery pieces
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    numbers = number_images()
    livery_shader(mat, numbers)
    img = bpy.data.images.new("livery", SIZE, SIZE, alpha=False)
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16  # smooths the edges between the colours
    scene.render.bake.margin = 8
    bpy.ops.object.bake(type='EMIT')
    path = os.path.join(TEX_DIR, "livery.jpg")
    img.filepath_raw = path
    img.file_format = 'JPEG'
    scene.render.image_settings.quality = 88
    img.save()
    print("baked", path)

    # Final material: gloss paint carrying the baked livery
    tree = mat.node_tree
    tree.nodes.clear()
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=False)
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Coat Weight"].default_value = 0.6
    bsdf.inputs["Coat Roughness"].default_value = 0.05
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    tree.links.new(bsdf.outputs[0], out.inputs["Surface"])
    for im in list(bpy.data.images):
        if im.name.startswith("number_") or im.name == "livery":
            bpy.data.images.remove(im)
    bpy.ops.wm.save_mainfile()
    print("saved")


main()
