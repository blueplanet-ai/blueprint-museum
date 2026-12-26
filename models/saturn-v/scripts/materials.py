"""Materials for the Saturn V and Eagle, and the crumpled-foil texture they share."""

import os

import bpy
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), "textures")


def crumple(path, size=1024, seed=4):
    """A tileable normal map of crumpled foil: sharp creases between gently curved facets, at three scales."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    h = np.zeros((size, size), np.float32)
    for cells, height in ((16, 0.050), (70, 0.022), (320, 0.007)):
        p = rng.random((cells, 2)).astype(np.float32)
        a = rng.uniform(0, np.pi, cells)
        long = rng.uniform(1.2, 2.4, cells)                    # creases run longer one way than the other
        best = np.full((size, size), 9, np.float32)
        for i in range(cells):
            dx = (x - p[i, 0] + 0.5) % 1 - 0.5
            dy = (y - p[i, 1] + 0.5) % 1 - 0.5
            u, v = dx * np.cos(a[i]) + dy * np.sin(a[i]), dy * np.cos(a[i]) - dx * np.sin(a[i])
            np.minimum(best, np.sqrt((u / long[i]) ** 2 + (v * long[i]) ** 2 + 2e-5), out=best)
        h += best / best.std() * height * 0.25
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * size / 2
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * size / 2
    v = np.stack([-gx, gy, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    im = Image.fromarray(((v * 0.5 + 0.5) * 255).astype(np.uint8))
    im.save(path, quality=86)


def linear(c):
    c = np.asarray(c, float) / 255
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))


# name: (sRGB color, metallic, roughness, foil bump strength, foil tile in mesh units)
PLAIN = {
    "White": ((232, 231, 226), 0, 0.5, 0, 1),
    "Yellow": ((214, 176, 84), 0, 0.5, 0, 1),
    "Black": ((25, 25, 28), 0, 0.55, 0, 1),
    "Structure": ((150, 156, 142), 0.35, 0.55, 0, 1),
    "Primer": ((158, 150, 96), 0.2, 0.55, 0, 1),
    "Heat_Shield": ((70, 66, 60), 0, 0.85, 0, 1),
    "Steel": ((176, 174, 170), 1, 0.33, 0, 1),
    "Steel_Dark": ((96, 94, 92), 0.9, 0.42, 0, 1),
    "Nozzle_Inside": ((58, 50, 45), 0.6, 0.6, 0, 1),
    "F1_Bell": ((168, 166, 162), 0.85, 0.5, 0.15, 60),
    "F1_Skirt": ((156, 154, 152), 0.85, 0.46, 0.18, 80),
    "F1_Band": ((132, 130, 128), 0.9, 0.4, 0, 1),
    "F1_Wrap": ((158, 154, 148), 0.9, 0.45, 0.3, 34),
    "J2_Bell": ((150, 140, 128), 0.9, 0.38, 0, 1),
    "SPS_Bell": ((92, 86, 80), 0.7, 0.5, 0, 1),
    "Fairing_Metal": ((120, 114, 108), 0.9, 0.42, 0, 1),
    "Fin_Metal": ((150, 146, 138), 0.75, 0.46, 0, 1),
    "Tank_Fuel": ((196, 110, 70), 0.25, 0.45, 0, 1),
    "Tank_Oxygen": ((96, 146, 178), 0.25, 0.42, 0, 1),
    "Tank_Hydrogen": ((206, 184, 112), 0.15, 0.5, 0, 1),
    "Pipe_Oxygen": ((104, 156, 188), 0.4, 0.4, 0, 1),
    "Pipe_Hydrogen": ((204, 184, 116), 0.4, 0.4, 0, 1),
    "Pipe_Hose": ((60, 60, 62), 0, 0.7, 0, 1),
    "Helium": ((206, 208, 206), 0.6, 0.3, 0, 1),
    "Foil_Silver": ((206, 206, 208), 1, 0.32, 0.5, 26),
    "Foil_Gold": ((214, 160, 58), 1, 0.28, 0.6, 28),
    "SM_Panel": ((206, 208, 210), 0.4, 0.42, 0, 1),
    "CM_Foil": ((198, 200, 204), 1, 0.24, 0.12, 40),
    "CM_Trim": ((160, 162, 166), 0.9, 0.35, 0, 1),
    "Cork": ((150, 118, 84), 0, 0.85, 0, 1),
    "RCS_Nozzle": ((86, 78, 74), 0.8, 0.45, 0, 1),
    "Glass_Dark": ((22, 26, 34), 0.1, 0.08, 0, 1),
    "Instrument_White": ((214, 214, 208), 0, 0.5, 0, 1),
    "Instrument_Blue": ((82, 112, 148), 0.1, 0.5, 0, 1),
    "Launcher_Gray": ((128, 134, 138), 0.1, 0.65, 0, 1),
    "Launcher_Dark": ((92, 98, 104), 0.1, 0.65, 0, 1),
}


def material(name, color, metallic, rough, bump=0, tile=1, image=None, foil=None, normal=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*linear(color), 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if image:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    pic = normal or (foil if bump else None)
    if pic:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = pic
        b = nt.nodes.new("ShaderNodeNormalMap")
        b.inputs["Strength"].default_value = bump
        nt.links.new(t.outputs["Color"], b.inputs["Color"])
        nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    m["tile"] = float(tile)
    return m


def picture(file, data=False):
    im = bpy.data.images.load(os.path.join(TEX, file), check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def glow(name, color, strength, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0, 0, 0, 1)
    p.inputs["Roughness"].default_value = 1
    p.inputs["Specular IOR Level"].default_value = 0
    p.inputs["Emission Color"].default_value = (*linear(color), 1)
    p.inputs["Emission Strength"].default_value = strength
    p.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        m.surface_render_method = 'BLENDED'
    return m


def build(extra=None):
    if not os.path.exists(os.path.join(TEX, "foil_normal.jpg")):
        crumple(os.path.join(TEX, "foil_normal.jpg"))
    foil = picture("foil_normal.jpg", True)
    mats = {n: material(n, c, m, r, b, t, foil=foil) for n, (c, m, r, b, t) in {**PLAIN, **(extra or {})}.items()}
    for n in ("First", "Second", "Third"):
        mats[f"Skin_{n}"] = material(f"Skin_{n}", (230, 230, 226), 0, 0.72, image=picture(f"skin_{n.lower()}.jpg"))
        mats[f"Skin_{n}"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.25    # flat paint
    mats["Flame_Outer"] = glow("Flame_Outer", (255, 122, 32), 2.2, 0.32)
    mats["Flame_Mid"] = glow("Flame_Mid", (255, 178, 78), 3.0, 0.5)
    mats["Flame_Core"] = glow("Flame_Core", (255, 240, 205), 4.0, 0.9)
    mats["Blaze_Outer"] = glow("Blaze_Outer", (255, 196, 110), 3.0, 0.34)
    mats["Blaze_Mid"] = glow("Blaze_Mid", (255, 232, 178), 5.0, 0.6)
    mats["Blaze_Core"] = glow("Blaze_Core", (255, 250, 235), 9.0, 0.95)
    mats["Haze_Outer"] = glow("Haze_Outer", (170, 190, 255), 0.55, 0.08)
    mats["Haze_Mid"] = glow("Haze_Mid", (205, 216, 255), 0.85, 0.13)
    mats["Haze_Core"] = glow("Haze_Core", (255, 238, 224), 1.4, 0.32)
    return mats
