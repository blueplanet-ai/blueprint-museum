"""
Paint the clean MP4/4 livery and bake it into one texture (textures/livery.jpg).

    python -c "exec(open('scripts/texture.py').read())"     (after build_model.py)

The livery is drawn by a shader in world coordinates, so it lines up across the separate body
pieces: white body, the red-orange chevron over the nose, red rear sidepods and lower engine cover,
red rear-wing endplates, black louvres, and the #12 on the nose and endplates. No sponsor logos.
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

    # 1. Chevron (photos 01, 13 and the side views): red on the cockpit sides from the sidepods
    #    forward, its lower edge rising to meet the nose top ahead of the front axle, with a white
    #    wedge down the middle of the nose that narrows to a point at the windscreen.
    z_lo = g.add(0.30, g.mul(g.mx(g.sub(0.45, u), 0.0), 0.40))
    w_top = g.mx(g.mul(g.sub(0.62, u), 0.22 / 0.72), 0.0)
    chevron = g.AND(g.gt(z, z_lo), g.between(u, -0.15, 0.92), g.lt(ay, 0.30), g.gt(ay, w_top))

    # 2. Rear bodywork (photo 13): behind a diagonal from the sidepod foot (1.76 m behind the front
    #    axle) to its top (1.94 m), and below a line rising gently along the cover flank.
    u_diag = g.add(1.74, g.mul(g.sub(z, 0.08), 0.5))
    z_top = g.add(0.46, g.mul(g.mx(g.sub(u, 1.94), 0.0), 0.30))
    rear = g.AND(g.gt(u, u_diag), g.lt(z, z_top), g.lt(u, 2.80))

    # 3. Rear wing endplates are red all over
    plates = g.AND(g.gt(u, 2.88), g.gt(ay, 0.48), g.gt(z, 0.35))
    red = g.mx(g.mx(chevron, rear), plates)

    # 4. Louvres: dark slots on the flanks of the cover behind the roll hoop
    slots = g.lt(g.frac(g.mul(u, 1 / 0.034)), 0.55)
    louvre_zone = g.AND(g.between(u, 1.48, 1.90), g.between(ay, 0.07, 0.27), g.gt(nz, 0.3), g.gt(z, 0.64))
    louvres = g.mul(slots, louvre_zone)

    col = g.mix(red, WHITE, RED)
    col = g.mix(louvres, col, (0.02, 0.02, 0.02))

    # Black skirt along the foot of the sidepods, and a fine shut line where the nose meets the tub
    skirt = g.AND(g.lt(z, 0.095), g.gt(ay, 0.30), g.between(u, 0.70, 2.70))
    col = g.mix(skirt, col, (0.015, 0.015, 0.015))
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
    # Reads front to back on both sides
    pu = g.add(0.5, g.mul(g.mul(g.sub(u, 3.22), side), -1 / 0.34))
    plate_vec = g.combine(g.add(0.5, g.mul(g.sub(u, 3.22), g.mul(side, 1 / 0.40))), g.add(0.5, g.mul(g.sub(z, 0.60), 1 / 0.30)))
    pc, pa = g.image(numbers["plate"], plate_vec)
    plate_mask = g.AND(pa, plates, g.gt(g.absf(ny), 0.8), g.gt(g.mul(ny, side), 0.0))
    col = g.mix(plate_mask, col, pc)
    del pu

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
    scene.cycles.samples = 4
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
