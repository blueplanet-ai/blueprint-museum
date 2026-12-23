"""
Bake heat-shield textures onto the orbiter: tile grids, blanket quilting, elevon and rudder panel
lines, tile-to-tile color variation and flight weathering. Runs after animate.py:

    python scripts/texture.py         (with the `bpy` module), or
    blender -b space_shuttle.blend --python-exit-code 1 -P scripts/texture.py

The patterns are procedural shader nodes laid out in the orbiter's own coordinates (so a tile row
on the wing lines up with the one on the body). Each outer-skin object gets a UV map, and Cycles
bakes its color and surface relief into images in textures/. The object then uses a simple
material with those two images, which the glTF export carries to the web page.
"""

import math
import os
import sys

import bpy

MODEL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(MODEL_DIR, "space_shuttle.blend")
TEX_DIR = os.path.join(MODEL_DIR, "textures")
BAKE_FRAME = 720  # doors shut, gear down, orbiter level on the runway

# object -> color map size (the relief map is half this)
TARGETS = {
    "Fuselage_Forward": 2048, "Fuselage_Mid": 2048, "Fuselage_Aft": 1024,
    "Doors_Port": 2048, "Doors_Starboard": 2048,
    "Wing_Left": 2048, "Wing_Right": 2048,
    "Wing_Left_Elevon_Inboard": 512, "Wing_Left_Elevon_Outboard": 512,
    "Wing_Right_Elevon_Inboard": 512, "Wing_Right_Elevon_Outboard": 512,
    "Tail_Rudder_Left": 512, "Tail_Rudder_Right": 512, "Tail_Fin": 1024,
    "OMS_Pod_Left": 1024, "OMS_Pod_Right": 1024, "BodyFlap": 512,
    "RCS_Aft_Left": 256, "RCS_Aft_Right": 256, "RCS_Forward": 256,
    "Gear_Door_Main_Left": 1024, "Gear_Door_Main_Right": 1024,
    "Gear_Door_Nose_Left": 512, "Gear_Door_Nose_Right": 512,
}

# Surface types: base color (sRGB 0-255), tile size (m), groove width (m), groove color,
# tile-to-tile variation, weathering strength.
SURFACES = {
    "Tile_White": dict(color=(222, 220, 211), size=0.2, width=0.0025, groove=(178, 175, 166), vary=0.04, wear=0.16),
    "Tile_Black": dict(color=(17, 17, 19), size=0.152, width=0.0025, groove=(52, 52, 54), vary=0.4, wear=0.3),
    # The gear doors keep this texture (the scan sees them edge-on), so it matches the scan's belly around them
    "Tile_Belly": dict(color=(84, 86, 93), size=0.152, width=0.0025, groove=(58, 59, 64), vary=0.22, wear=0.2),
    "RCC_Gray": dict(color=(82, 82, 84), size=0.9, width=0.008, groove=(50, 50, 52), vary=0.08, wear=0.25),
}


def srgb_to_linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin(rgb):
    return (*[srgb_to_linear(c) for c in rgb], 1.0)


class Nodes:
    """Small helper for building node trees in code."""

    def __init__(self, tree):
        self.tree = tree
        self.nodes, self.links = tree.nodes, tree.links

    def new(self, kind, **props):
        n = self.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = v
            else:
                self.link(v, sock)
        return n.outputs[2]

    def smooth_band(self, d, width):
        """1 inside a groove of half-width `width` around d = 0, fading to 0 just outside."""
        a = self.math('ABSOLUTE', d)
        n = self.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP', clamp=True)
        self.link(a, n.inputs['Value'])
        n.inputs['From Min'].default_value = width
        n.inputs['From Max'].default_value = width * 1.9
        n.inputs['To Min'].default_value = 1.0
        n.inputs['To Max'].default_value = 0.0
        return n.outputs[0]


def surface_nodes(mat, spec):
    """Replace the material's color and bump with the procedural tile pattern."""
    tree = mat.node_tree
    N = Nodes(tree)
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = N.new('ShaderNodeTexCoord', object=bpy.data.objects["Orbiter"])
    sep_p = N.new('ShaderNodeSeparateXYZ')
    N.link(tc.outputs['Object'], sep_p.inputs[0])
    sep_n = N.new('ShaderNodeSeparateXYZ')
    N.link(tc.outputs['Normal'], sep_n.inputs[0])
    px, py, pz = sep_p.outputs
    s, w = spec["size"], spec["width"]

    # Weights for the three projections: the plane facing the surface wins.
    ws = []
    for comp in sep_n.outputs:
        a = N.math('ABSOLUTE', comp)
        ws.append(N.math('POWER', a, 8.0))
    total = N.math('ADD', N.math('ADD', ws[0], ws[1]), ws[2])
    ws = [N.math('DIVIDE', wv, N.math('MAXIMUM', total, 1e-5)) for wv in ws]

    def grid(a, b, tag):
        lines = []
        for c in (a, b):
            scaled = N.math('DIVIDE', c, s)
            dist = N.math('MULTIPLY', N.math('PINGPONG', scaled, 0.5), s)  # metres to the nearest line
            lines.append(N.smooth_band(dist, w))
        mask = N.math('MAXIMUM', lines[0], lines[1])
        comb = N.new('ShaderNodeCombineXYZ')
        N.link(N.math('FLOOR', N.math('DIVIDE', a, s)), comb.inputs[0])
        N.link(N.math('FLOOR', N.math('DIVIDE', b, s)), comb.inputs[1])
        comb.inputs[2].default_value = tag
        noise = N.new('ShaderNodeTexWhiteNoise', noise_dimensions='3D')
        N.link(comb.outputs[0], noise.inputs['Vector'])
        return mask, noise.outputs['Value']

    # yz plane (facing x), xz plane (facing y), xy plane (facing z)
    planes = [grid(py, pz, 1.0), grid(px, pz, 2.0), grid(px, py, 3.0)]
    mask = N.math('ADD', N.math('ADD', N.math('MULTIPLY', planes[0][0], ws[0]),
                                N.math('MULTIPLY', planes[1][0], ws[1])), N.math('MULTIPLY', planes[2][0], ws[2]))
    tile_id = N.math('ADD', N.math('ADD', N.math('MULTIPLY', planes[0][1], ws[0]),
                                   N.math('MULTIPLY', planes[1][1], ws[1])), N.math('MULTIPLY', planes[2][1], ws[2]))

    # Elevon and rudder panel lines, from the "panel" attribute that build_model.py stores.
    attr = N.new('ShaderNodeAttribute', attribute_name="panel")
    sep_a = N.new('ShaderNodeSeparateXYZ')
    N.link(attr.outputs['Vector'], sep_a.inputs[0])
    d, span, kind = sep_a.outputs
    is_wing = N.math('COMPARE', kind, 1.0)
    is_wing.node.inputs[2].default_value = 0.1
    is_tail = N.math('COMPARE', kind, 2.0)
    is_tail.node.inputs[2].default_value = 0.1
    aft = N.math('GREATER_THAN', d, 0.0)
    gap = 0.018
    hinge = N.smooth_band(d, gap)
    # wing: elevons between y 4.3 and 11.45, split at 7.75
    in_span = N.math('MULTIPLY', N.math('GREATER_THAN', span, 4.28), N.math('LESS_THAN', span, 11.47))
    wing_lines = N.math('MAXIMUM', N.math('MULTIPLY', hinge, in_span),
                        N.math('MULTIPLY', aft, N.math('MAXIMUM', N.math('MAXIMUM',
                            N.smooth_band(N.math('SUBTRACT', span, 7.75), gap),
                            N.smooth_band(N.math('SUBTRACT', span, 4.3), gap)),
                            N.smooth_band(N.math('SUBTRACT', span, 11.45), gap))))
    # tail: rudder/speed brake from 9.4 m up to 15.9 m above the ground, in two halves
    in_tail = N.math('MULTIPLY', N.math('GREATER_THAN', span, 9.4), N.math('LESS_THAN', span, 15.9))
    tail_lines = N.math('MAXIMUM', N.math('MULTIPLY', hinge, in_tail),
                        N.math('MULTIPLY', aft, N.math('MAXIMUM', N.math('MAXIMUM',
                            N.smooth_band(N.math('SUBTRACT', span, 12.65), gap),
                            N.smooth_band(N.math('SUBTRACT', span, 9.4), gap)),
                            N.smooth_band(N.math('SUBTRACT', span, 15.9), gap))))
    panel = N.math('ADD', N.math('MULTIPLY', is_wing, wing_lines), N.math('MULTIPLY', is_tail, tail_lines))

    # Weathering: streaks that run along the body (stretched noise), plus blotches.
    mapping = N.new('ShaderNodeMapping')
    N.link(tc.outputs['Object'], mapping.inputs['Vector'])
    mapping.inputs['Scale'].default_value = (0.25, 2.2, 2.2)
    streak = N.new('ShaderNodeTexNoise', noise_dimensions='3D')
    streak.inputs['Scale'].default_value = 1.6
    streak.inputs['Detail'].default_value = 6.0
    streak.inputs['Roughness'].default_value = 0.6
    N.link(mapping.outputs[0], streak.inputs['Vector'])
    blotch = N.new('ShaderNodeTexNoise', noise_dimensions='3D')
    blotch.inputs['Scale'].default_value = 0.9
    blotch.inputs['Detail'].default_value = 3.0
    N.link(tc.outputs['Object'], blotch.inputs['Vector'])
    wear = N.new('ShaderNodeMapRange', clamp=True)
    N.link(N.math('ADD', N.math('MULTIPLY', streak.outputs['Fac'], 0.6),
                  N.math('MULTIPLY', blotch.outputs['Fac'], 0.4)), wear.inputs['Value'])
    wear.inputs['From Min'].default_value = 0.42
    wear.inputs['From Max'].default_value = 0.68
    wear = wear.outputs[0]

    base = lin(spec["color"])
    # tile-to-tile shade: scale the base color by 1 +/- vary
    shade = N.math('ADD', 1.0, N.math('MULTIPLY', N.math('SUBTRACT', tile_id, 0.5), 2 * spec["vary"]))
    tinted = N.new('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    tinted.inputs[0].default_value = 1.0
    tinted.inputs[6].default_value = base
    shade_rgb = N.new('ShaderNodeCombineColor')
    for i in range(3):
        N.link(shade, shade_rgb.inputs[i])
    N.link(shade_rgb.outputs[0], tinted.inputs[7])
    col = tinted.outputs[2]
    # weathering: black tiles fade to a warm grey, white blankets pick up a grey-tan film
    worn = lin((62, 60, 56)) if spec is SURFACES["Tile_Black"] else lin((116, 114, 112)) if spec is SURFACES["Tile_Belly"] else lin((176, 170, 156))
    col = N.mix(N.math('MULTIPLY', wear, spec["wear"]), col, worn)
    if spec is SURFACES["Tile_White"]:
        # Black tiles over the elevon cove: a 0.4 m band along the wing's upper surface, just
        # ahead of the hinge line (drawn here, so its edge is straight rather than following faces).
        up = N.math('GREATER_THAN', sep_n.outputs[2], 0.3)
        band = N.math('MULTIPLY', N.math('GREATER_THAN', d, -0.42), N.math('LESS_THAN', d, 0.0))
        cove = N.math('MULTIPLY', N.math('MULTIPLY', is_wing, in_span), N.math('MULTIPLY', band, up))
        col = N.mix(cove, col, lin((22, 22, 24)))
        col = N.mix(N.math('MULTIPLY', mask, N.math('SUBTRACT', 1.0, cove)), col, lin(spec["groove"]))
        col = N.mix(N.math('MULTIPLY', mask, cove), col, lin((52, 52, 54)))
    else:
        col = N.mix(mask, col, lin(spec["groove"]))
    col = N.mix(N.math('MINIMUM', panel, 1.0), col, lin((14, 14, 15)))
    N.link(col, bsdf.inputs['Base Color'])

    # Relief: grooves between tiles and at the panel lines, plus a faint surface grain.
    grain = N.new('ShaderNodeTexNoise', noise_dimensions='3D')
    grain.inputs['Scale'].default_value = 40.0
    grain.inputs['Detail'].default_value = 4.0
    N.link(tc.outputs['Object'], grain.inputs['Vector'])
    height = N.math('SUBTRACT', N.math('MULTIPLY', grain.outputs['Fac'], 0.15),
                    N.math('ADD', mask, N.math('MULTIPLY', panel, 2.0)))
    bump = N.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.004
    N.link(height, bump.inputs['Height'])
    N.link(bump.outputs['Normal'], bsdf.inputs['Normal'])


def smart_uv(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin=0.004, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')


def bake(obj, size):
    """Bake obj's color and relief into two images; return them."""
    for kind in ("color", "normal"):  # replace the last bake, so the names never gain a .001
        old = bpy.data.images.get(f"{obj.name}_{kind}")
        if old:
            bpy.data.images.remove(old)
    color = bpy.data.images.new(f"{obj.name}_color", size, size)
    relief = bpy.data.images.new(f"{obj.name}_normal", size // 2, size // 2)
    relief.colorspace_settings.name = 'Non-Color'
    # Give the object its own copies of its materials, each with an image node to bake into.
    for slot in obj.material_slots:
        slot.material = slot.material.copy()
    shells = [m for m in obj.modifiers if m.type == 'SOLIDIFY']
    for m in shells:  # bake the outer skin only; the inner shell would share its pixels
        m.show_render = m.show_viewport = False
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for img, kind in ((color, 'DIFFUSE'), (relief, 'NORMAL')):
        for slot in obj.material_slots:
            tree = slot.material.node_tree
            node = tree.nodes.get("Bake_Target") or tree.nodes.new('ShaderNodeTexImage')
            node.name = "Bake_Target"
            node.image = img
            tree.nodes.active = node
        if kind == 'DIFFUSE':
            bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=8, use_clear=True)
        else:
            bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=8, use_clear=True)
    for m in shells:
        m.show_render = m.show_viewport = True
    return color, relief


def baked_material(obj, color, relief, rough):
    mat = bpy.data.materials.new(f"Skin_{obj.name}")
    mat.use_nodes = True
    tree = mat.node_tree
    N = Nodes(tree)
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = rough
    tex = N.new('ShaderNodeTexImage', image=color)
    N.link(tex.outputs['Color'], bsdf.inputs['Base Color'])
    ntex = N.new('ShaderNodeTexImage', image=relief)
    nmap = N.new('ShaderNodeNormalMap')
    N.link(ntex.outputs['Color'], nmap.inputs['Color'])
    N.link(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    mat.diffuse_color = (0.6, 0.6, 0.6, 1.0)
    return mat


def runway_texture():
    """A tiling asphalt texture for the runway: worn grey with patches and grit."""
    import numpy as np
    n = 512
    rng = np.random.default_rng(7)

    def smooth_noise(scale, octaves=4):
        out = np.zeros((n, n))
        amp = 1.0
        for o in range(octaves):
            k = scale * 2 ** o
            g = rng.random((k, k))
            # tile by wrapping the grid, upsample with bilinear interpolation
            xs = np.linspace(0, k, n, endpoint=False)
            i0 = np.floor(xs).astype(int) % k
            i1 = (i0 + 1) % k
            t = xs - np.floor(xs)
            t = t * t * (3 - 2 * t)
            rows = g[i0][:, i0] * (1 - t)[None, :] + g[i0][:, i1] * t[None, :]
            rows2 = g[i1][:, i0] * (1 - t)[None, :] + g[i1][:, i1] * t[None, :]
            out += amp * (rows * (1 - t)[:, None] + rows2 * t[:, None])
            amp *= 0.5
        return out / out.max()

    base = 0.42 + 0.10 * smooth_noise(4) + 0.06 * smooth_noise(16, 3)
    grit = rng.random((n, n)) * 0.08
    v = np.clip(base + grit - 0.04, 0, 1)
    rgb = np.stack([v * 0.98, v * 0.97, v * 0.94, np.ones_like(v)], axis=-1)
    img = bpy.data.images.new("Runway_asphalt", n, n)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lin[..., 3] = 1.0
    img.pixels.foreach_set(lin.astype(np.float32).ravel())
    img.file_format = 'JPEG'
    img.save(filepath=os.path.join(TEX_DIR, "Runway_asphalt.jpg"), quality=85)
    img.filepath = "//textures/Runway_asphalt.jpg"
    obj = bpy.data.objects.get("Env_Runway")
    if obj is None:
        return
    mesh = obj.data
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        co = obj.matrix_world @ mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (co.x / 8.0, co.y / 8.0)
    mat = obj.material_slots[0].material
    tree = mat.node_tree
    bsdf = next(nd for nd in tree.nodes if nd.type == 'BSDF_PRINCIPLED')
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.92


def main():
    if not bpy.data.filepath:
        bpy.ops.wm.open_mainfile(filepath=BLEND)
    scene = bpy.context.scene
    scene.frame_set(BAKE_FRAME)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 4
    scene.render.bake.margin = 8
    parts = (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or list(TARGETS)
    for name, spec in SURFACES.items():
        mat = bpy.data.materials.get(name)
        if name == "Tile_Belly" and mat is None:
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
        if mat:
            surface_nodes(mat, spec)
    for name in parts:
        if name.startswith("Gear_Door"):
            for slot in bpy.data.objects[name].material_slots:
                slot.material = bpy.data.materials["Tile_Belly"]

    os.makedirs(TEX_DIR, exist_ok=True)
    for name in parts:
        size = TARGETS[name]
        obj = bpy.data.objects.get(name)
        if obj is None:
            print("missing", name)
            continue
        smart_uv(obj)
        color, relief = bake(obj, size)
        for img in (color, relief):
            img.file_format = 'JPEG'
            img.save(filepath=os.path.join(TEX_DIR, f"{img.name}.jpg"), quality=88)
            img.filepath = f"//textures/{img.name}.jpg"
        mat = baked_material(obj, color, relief, 0.78)
        for slot in obj.material_slots:
            slot.material = mat
        print("baked", name, flush=True)

    if len(parts) == len(TARGETS):
        runway_texture()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("Saved", BLEND)


if __name__ == "__main__":
    main()
