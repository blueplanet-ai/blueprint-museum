"""Materials for Big Ben's clock and tower, and the limestone and roof textures.

Colors are matched by eye to photos taken after the 2017 to 2022 restoration."""

import os

import bpy
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), "textures")


def linear(c):
    c = np.asarray(c, float) / 255
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))


def noise(size, cells, rng):
    """Smooth tileable noise, about -1 to 1."""
    g = rng.normal(size=(cells, cells)).astype(np.float32)
    im = Image.fromarray(np.tile(g, (3, 3))).resize((size * 3, size * 3), Image.BICUBIC)
    return np.asarray(im)[size:2 * size, size:2 * size]


def limestone(path, size=1024, seed=2):
    """Four meters of coursed limestone, tileable: blocks of slightly different tone, fine joints, weathering."""
    rng = np.random.default_rng(seed)
    tone = np.zeros((size, size), np.float32)
    joint = np.zeros((size, size), np.float32)
    rows = 10
    h = size / rows
    for r in range(rows):
        y0, y1 = int(r * h), int((r + 1) * h)
        cuts = np.sort((np.arange(5) + rng.uniform(-0.18, 0.18, 5) + 0.5 * (r % 2)) / 5 % 1 * size).astype(int)
        for i in range(5):
            a, b = cuts[i], cuts[(i + 1) % 5]
            t = rng.normal() * 0.03
            if b > a:
                tone[y0:y1, a:b] = t
            else:
                tone[y0:y1, a:] = t
                tone[y0:y1, :b] = t
            joint[y0:y1, a:a + 2] = 1
        joint[y0:y0 + 2] = 1
    v = 1 + tone + 0.035 * noise(size, 6, rng) + 0.025 * noise(size, 40, rng) + 0.02 * noise(size, 256, rng) - 0.16 * joint
    warm = 0.02 * noise(size, 5, rng)
    c = np.array([189, 153, 108], np.float32)[None, None] * v[..., None] * np.stack([1 + warm * 0.4, np.ones_like(warm), 1 - warm], -1)
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)).save(path, quality=88)


def tiles(path, size=512, seed=4):
    """The iron roof's plates, painted warm gray: eight across and four up, every other column half a plate higher."""
    rng = np.random.default_rng(seed)
    v = np.zeros((size, size), np.float32)
    w, h = size // 8, size // 4
    y = np.arange(size)
    for i in range(8):
        at = (y + (h // 2 if i % 2 else 0)) % size
        row = at // h
        shade = 1 + rng.normal(size=4)[row] * 0.035
        shade *= 1 - 0.34 * (at % h < 6) + 0.08 * ((at % h >= 5) & (at % h < 10)) - 0.07 * (at % h) / h
        v[:, i * w:(i + 1) * w] = shade[:, None]
        v[:, i * w:i * w + 4] *= 0.74
        v[:, (i + 1) * w - 4:(i + 1) * w] *= 0.74
    v *= 1 + 0.03 * noise(size, 5, rng) + 0.02 * noise(size, 48, rng)
    c = np.array([150, 140, 125], np.float32)[None, None] * v[..., None]
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(path, quality=88)


def paving(path, size=1024, seed=6, color=(150, 138, 120), rows=9, spread=0.055, warm=0.03):
    """Six meters of stone slabs in rows of different lengths, tileable, with dark joints and old stains."""
    rng = np.random.default_rng(seed)
    tone = np.zeros((size, size, 3), np.float32)
    joint = np.zeros((size, size), np.float32)
    ys = np.linspace(0, size, rows + 1).astype(int)
    for r, (y0, y1) in enumerate(zip(ys, ys[1:])):
        n = rng.integers(5, 8)
        cuts = np.sort(((np.arange(n) + rng.uniform(-0.25, 0.25, n)) / n % 1 * size).astype(int))
        for i in range(n):
            a, b = cuts[i], cuts[(i + 1) % n]
            t = rng.normal() * spread + rng.normal() * warm * np.array([1, 0.2, -1])
            if b > a:
                tone[y0:y1, a:b] = t
            else:
                tone[y0:y1, a:] = tone[y0:y1, :b] = t
            joint[y0:y1, a:a + 3] = 1
        joint[y0:y0 + 3] = 1
    v = 1 + 0.05 * noise(size, 5, rng) + 0.03 * noise(size, 24, rng) + 0.03 * noise(size, 256, rng) - 0.3 * joint
    c = np.array(color, np.float32) * (v[..., None] + tone)
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5)).save(path, quality=86)


def rough(path, size, seed, color, soft, fine, tint=(0, 0, 0)):
    """An even surface with soft patches and fine grain: asphalt, or short grass."""
    rng = np.random.default_rng(seed)
    v = 1 + soft * noise(size, 4, rng) + soft * noise(size, 13, rng) + fine * noise(size, size // 3, rng)
    t = noise(size, 9, rng)[..., None] * np.array(tint, np.float32)
    c = np.array(color, np.float32) * v[..., None] + t
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(path, quality=84)


# name: (sRGB color, metallic, roughness)
PLAIN = {
    "Frame_Gray": ((82, 85, 92), 0.2, 0.42),
    "Oxblood": ((92, 32, 31), 0.1, 0.4),
    "Oxblood_Dark": ((74, 27, 29), 0.1, 0.5),
    "Steel": ((166, 164, 158), 1, 0.38),
    "Steel_Dark": ((112, 112, 112), 0.95, 0.42),
    "Rope": ((158, 160, 162), 0.9, 0.46),
    "Brass": ((214, 164, 76), 1, 0.3),
    "Bronze_Bush": ((186, 128, 70), 1, 0.36),
    "Winder_Green": ((28, 82, 56), 0.1, 0.38),
    "Lettering": ((226, 184, 84), 0.3, 0.45),
    "Black": ((26, 26, 30), 0.1, 0.5),
    "Pier": ((196, 188, 170), 0, 0.9),
    "Wood_Dark": ((62, 34, 30), 0, 0.6),
    "Wood_Oak": ((150, 104, 62), 0, 0.65),
    "Concrete": ((148, 144, 136), 0, 0.9),
    "Zinc": ((150, 154, 158), 0.7, 0.5),
    "Copper_Penny": ((150, 84, 52), 0.9, 0.42),
    "Bell_Bronze": ((92, 98, 94), 0.6, 0.5),
    "Bell_Rim": ((120, 112, 90), 0.85, 0.36),
    "Bell_Frame": ((128, 134, 138), 0.2, 0.55),
    "Gold": ((234, 192, 104), 0.85, 0.36),
    "Dial_Blue": ((16, 44, 118), 0.05, 0.42),
    "Panel_Blue": ((28, 74, 158), 0, 0.5),
    "Shield_White": ((236, 234, 228), 0, 0.5),
    "Shield_Red": ((178, 30, 36), 0, 0.5),
    "Shield_Green": ((34, 104, 66), 0, 0.5),
    "Roof_Iron": ((142, 136, 131), 0.2, 0.62),
    "Roof_Rib": ((106, 98, 88), 0, 0.6),
    "Roof_Tiles_Rib": ((184, 177, 166), 0.1, 0.6),
    "Iron_Green": ((122, 122, 104), 0, 0.55),
    "Dark_Opening": ((34, 32, 32), 0, 0.9),
    "Mesh_Dark": ((50, 48, 46), 0.3, 0.8),
    "Wall_Ochre": ((205, 156, 92), 0, 0.92),
    "Wall_White": ((226, 222, 212), 0, 0.9),
    "Floor_Stone": ((176, 166, 150), 0, 0.9),
    "Ceiling_Cream": ((224, 212, 176), 0, 0.85),
    "Brick": ((158, 104, 74), 0, 0.92),
    "Brick_Dark": ((104, 66, 48), 0, 0.95),
    "Stair_Stone": ((206, 194, 170), 0, 0.85),
    "Lift_Car": ((176, 184, 190), 0.5, 0.4),
    "Rail_Gray": ((92, 97, 104), 0.3, 0.45),
    # the street
    "Rail_Iron": ((30, 30, 33), 0.3, 0.5),
    "Kerb": ((150, 147, 141), 0, 0.88),
    "Edge": ((112, 104, 94), 0, 0.95),
    "Pier_Stone": ((206, 196, 174), 0, 0.88),
    "Paint_White": ((222, 220, 212), 0, 0.8),
    "Paint_Red": ((158, 48, 44), 0, 0.8),
    "Lamp_Green": ((84, 104, 86), 0.15, 0.5),
    "Lantern_Glass": ((206, 220, 208), 0, 0.2),
    "Light_Red": ((210, 40, 30), 0, 0.4),
    "Skin_1": ((226, 180, 150), 0, 0.7),
    "Skin_2": ((178, 124, 88), 0, 0.7),
    "Skin_3": ((112, 74, 52), 0, 0.7),
    "Hair_Dark": ((40, 32, 28), 0, 0.8),
    "Hair_Brown": ((104, 72, 46), 0, 0.8),
    "Hair_Gray": ((168, 164, 158), 0, 0.8),
    "Shoe": ((44, 40, 38), 0, 0.7),
    "Cloth_Navy": ((44, 54, 80), 0, 0.9),
    "Cloth_Denim": ((78, 100, 132), 0, 0.9),
    "Cloth_Black": ((42, 42, 46), 0, 0.9),
    "Cloth_Gray": ((122, 124, 126), 0, 0.9),
    "Cloth_Tan": ((166, 142, 110), 0, 0.9),
    "Cloth_Olive": ((86, 92, 64), 0, 0.9),
    "Cloth_Cream": ((220, 210, 190), 0, 0.9),
    "Cloth_Teal": ((52, 110, 114), 0, 0.9),
    "Cloth_Red": ((172, 52, 44), 0, 0.9),
    "Cloth_Yellow": ((222, 172, 60), 0, 0.9),
}

# The street's surfaces: file, meters across, roughness, and how to draw it
SURFACES = {
    "Paving": ("paving.jpg", 6.0, 0.85, lambda p: paving(p)),
    "Paving_Old": ("paving-old.jpg", 6.0, 0.9, lambda p: paving(p, 512, 9, (142, 134, 120), 8, 0.05, 0.02)),
    "Cobbles": ("cobbles.jpg", 1.6, 0.9, lambda p: paving(p, 512, 11, (112, 108, 104), 10, 0.09, 0.02)),
    "Wall_Granite": ("street-wall.jpg", 3.0, 0.9, lambda p: rough(p, 512, 15, (156, 144, 124), 0.06, 0.05, (5, 2, -2))),
    "Asphalt": ("asphalt.jpg", 9.0, 0.94, lambda p: rough(p, 1024, 12, (80, 77, 74), 0.035, 0.045)),
    "Asphalt_Track": ("asphalt-track.jpg", 7.0, 0.94, lambda p: rough(p, 512, 13, (98, 94, 89), 0.035, 0.04)),
    "Grass": ("grass.jpg", 5.0, 0.97, lambda p: rough(p, 512, 14, (84, 102, 54), 0.06, 0.12, (7, 4, 0))),
}


def material(name, color, metallic, rough, image=None):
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
    return m


def build():
    os.makedirs(TEX, exist_ok=True)
    stone = os.path.join(TEX, "limestone.jpg")
    if not os.path.exists(stone):
        limestone(stone)
    mats = {n: material(n, *v) for n, v in PLAIN.items()}
    mats["Stone"] = material("Stone", (214, 187, 143), 0, 0.88, bpy.data.images.load(stone, check_existing=True))
    mats["Stone"]["tile"] = 4.0
    plates = os.path.join(TEX, "roof-tiles.jpg")
    if not os.path.exists(plates):
        tiles(plates)
    mats["Roof_Tiles"] = material("Roof_Tiles", (172, 165, 154), 0, 0.62, bpy.data.images.load(plates, check_existing=True))
    for name, (file, across, r, draw) in SURFACES.items():
        path = os.path.join(TEX, file)
        if not os.path.exists(path):
            draw(path)
        mats[name] = material(name, (128, 128, 128), 0, r, bpy.data.images.load(path, check_existing=True))
        mats[name]["tile"] = across
    glass = material("Dial_Glass", (244, 244, 238), 0, 0.28)      # opal glass, lit from behind
    p = glass.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (1, 0.97, 0.88, 1)
    p.inputs["Emission Strength"].default_value = 0.16
    mats["Dial_Glass"] = glass
    lamp = material("Lamp_Glass", (255, 236, 200), 0, 0.4)
    p = lamp.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (1, 0.85, 0.6, 1)
    p.inputs["Emission Strength"].default_value = 1.2
    mats["Lamp_Glass"] = lamp
    return mats
