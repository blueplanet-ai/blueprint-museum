"""Paints the rocket's skin textures: panels, lettering and flags placed from photos of Apollo 11.

    python scripts/paint.py        writes textures/skin_first.jpg, skin_second.jpg, skin_third.jpg

Each picture unrolls a stretch of the rocket: left to right is once around (0 degrees, the side that
faced away from the crawlerway in the rollout photos, is in the middle), bottom to top is vehicle
stations in inches. The black pattern was measured from NASA photos 69PC-241 and the rollout side
view: the edges fall on multiples of 45 degrees, shifted by half a panel.
"""

import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "textures")
SHEETS = {"first": (100, 1541, 4096, 4096), "second": (1541, 2519, 4096, 3072), "third": (2519, 3750, 3072, 4096)}
WHITE, BLACK, RED = (233, 232, 227), (16, 16, 18), (140, 10, 8)
BEIGE, CREAM, BLUE = (212, 206, 190), (229, 226, 216), (32, 42, 92)
rng = np.random.default_rng(11)


class Sheet:
    def __init__(self, name):
        self.name = name
        self.z0, self.z1, self.w, self.h = SHEETS[name]
        self.im = Image.new("RGB", (self.w, self.h), WHITE)
        self.d = ImageDraw.Draw(self.im)

    def x(self, deg):
        return (deg / 360 + 0.5) * self.w

    def y(self, z):
        return (self.z1 - z) / (self.z1 - self.z0) * self.h

    def fill(self, a0, a1, z0, z1, color):
        a0, a1 = a0 % 360, a0 % 360 + (a1 - a0)          # wrap around the seam at +-180
        for turn in (-360, 0, 360):
            b0, b1 = max(-180, a0 + turn), min(180, a1 + turn)
            if b1 > b0:
                self.d.rectangle([self.x(b0), self.y(z1), self.x(b1) - 1, self.y(z0) - 1], fill=color)

    def letter(self, ch, deg, z, width, height, stroke, radius, color):
        """A block letter centered at an angle and station; sizes in inches, drawn as strokes."""
        k = 4
        w, h = int(width * k), int(height * k)
        t = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(t)
        s, r = stroke * k, width / 2 * k
        W, H = w - 1, h - 1

        def bar(*pts):
            d.line([(x * W, y * H) for x, y in pts], fill=255, width=int(s))
        e, g = s / 2 / W, s / 2 / H
        if ch == "U":
            d.rectangle([0, 0, s, H - r], fill=255)
            d.rectangle([W - s, 0, W, H - r], fill=255)
            d.arc([0, H - 2 * r, W, H], 0, 180, fill=255, width=int(s))
        elif ch == "S":
            q = (H + s) / 2                                   # two stacked bowls
            d.arc([0, 0, W, q], 90, 330, fill=255, width=int(s))
            d.arc([0, q - s, W, H], 270, 150, fill=255, width=int(s))
        elif ch == "A":
            d.polygon([(0, H), (W / 2 - s * 0.55, 0), (W / 2 + s * 0.55, 0), (W, H), (W - s * 1.08, H), (W / 2, s * 0.9), (s * 1.08, H)], fill=255)
            d.rectangle([W * 0.22, H * 0.66, W * 0.78, H * 0.66 + s * 0.85], fill=255)
        elif ch == "N":
            bar((e, 0), (e, 1)); bar((1 - e, 0), (1 - e, 1))
            d.polygon([(0, 0), (s * 1.1, 0), (W, H), (W - s * 1.1, H)], fill=255)
        elif ch == "I":
            d.rectangle([W / 2 - s / 2, 0, W / 2 + s / 2, H], fill=255)
        elif ch == "T":
            bar((0, g), (1, g)); bar((0.5, 0), (0.5, 1))
        elif ch == "E":
            bar((e, 0), (e, 1)); bar((0, g), (1, g)); bar((0, 0.5), (0.85, 0.5)); bar((0, 1 - g), (1, 1 - g))
        elif ch == "D":
            c = W * 0.32
            d.polygon([(0, 0), (W - c, 0), (W, c), (W, H - c), (W - c, H), (0, H)], fill=255)
            d.polygon([(s, s), (W - c - s * 0.4, s), (W - s, c + s * 0.4), (W - s, H - c - s * 0.4), (W - c - s * 0.4, H - s), (s, H - s)], fill=0)
        self.stamp(Image.merge("RGB", [Image.new("L", (w, h), c) for c in color]), t, deg, z, width, height, radius)

    def stamp(self, pic, mask, deg, z, width, height, radius):
        px = max(1, round(width / (math.tau * radius) * self.w))
        py = max(1, round(height / (self.z1 - self.z0) * self.h))
        deg = (deg + 180) % 360 - 180
        at = (round(self.x(deg) - px / 2), round(self.y(z) - py / 2))
        pic, mask = pic.resize((px, py), Image.LANCZOS), mask.resize((px, py), Image.LANCZOS)
        for turn in (-self.w, 0, self.w):
            self.im.paste(pic, (at[0] + turn, at[1]), mask)

    def flag(self, deg, z, width, height, radius):
        w, h = 1140, 600
        t = Image.new("RGB", (w, h), (238, 236, 232))
        d = ImageDraw.Draw(t)
        for i in range(0, 13, 2):
            d.rectangle([0, h * i / 13, w, h * (i + 1) / 13], fill=RED)
        cw, chh = w * 0.4, h * 7 / 13
        d.rectangle([0, 0, cw, chh], fill=BLUE)
        for r in range(9):
            for c in range(6 if r % 2 == 0 else 5):
                x, y = cw * (2 * c + 1 + r % 2) / 12, chh * (r + 1) / 10
                p = [(x + q * math.sin(math.tau * i / 10), y - q * math.cos(math.tau * i / 10)) for i in range(10) for q in [13 if i % 2 == 0 else 5]]
                d.polygon(p, fill=(238, 236, 232))
        self.stamp(t, Image.new("L", (w, h), 255), deg, z, width, height, radius)

    def shade(self, amount):
        """Multiply by a soft mottle, faint streaks down the side and a grain."""
        a = np.asarray(self.im, np.uint8)

        def cloud(nx, ny, wrap=True):
            q = rng.normal(0, 1, (ny, nx)).astype(np.float32)
            q[:, -1] = q[:, 0]
            return np.asarray(Image.fromarray(q).resize((self.w, self.h), Image.BICUBIC))
        m = 1 + amount * (0.012 * cloud(24, 40) + 0.010 * cloud(220, 8) + 0.008 * cloud(180, 260))
        out = np.clip(a * m[..., None], 0, 255).astype(np.uint8)
        self.im = Image.fromarray(out)
        self.d = ImageDraw.Draw(self.im)

    def line(self, z, color, thick=2, a0=-180, a1=180):
        self.d.rectangle([self.x(a0), self.y(z) - thick / 2, self.x(a1), self.y(z) + thick / 2], fill=color)

    def upright(self, deg, z0, z1, color, thick=2):
        x = self.x((deg + 180) % 360 - 180)
        self.d.rectangle([x - thick / 2, self.y(z1), x + thick / 2, self.y(z0)], fill=color)

    def save(self):
        os.makedirs(OUT, exist_ok=True)
        self.im.save(os.path.join(OUT, f"skin_{self.name}.jpg"), quality=86, subsampling=0)


def first():
    s = Sheet("first")
    s.fill(-180, 180, 602, 864, (226, 223, 212))
    for z in (864, 1401, 602):
        s.line(z, (196, 194, 188), 3)
    for z in np.linspace(330, 602, 5)[1:-1].tolist() + np.linspace(864, 1401, 8)[1:-1].tolist():
        s.line(z, (222, 221, 216), 2)                         # weld rings
    for k in range(8):
        s.upright(k * 45 + 11, 864, 1401, (224, 223, 218), 2)
    s.shade(0.6)
    for k in range(4):
        c = 45 + 90 * k                                       # black panels between the lettered ones
        s.fill(c - 22.5, c + 22.5, 100, 600, BLACK)
        s.fill(c - 22.5, c + 22.5, 1401, 1541, BLACK)
        s.line(332, (58, 58, 62), 2, max(-180, (c - 22.5 + 180) % 360 - 180), min(180, (c + 22.5 + 180) % 360 - 180 or 180))
        f = 90 * k
        for ch, z in zip("USA", (544, 465, 386)):
            s.letter(ch, f, z, 49, 58, 10.5, 198, RED)
        s.flag(f, 1141, 148, 81, 198)
    for k in range(4):                                        # small stage number, as "S-IC-6"
        x = s.x((45 + 90 * k - 6 + 180) % 360 - 180)
        for i in range(6):
            s.d.rectangle([x + i * 9, s.y(352), x + i * 9 + 5, s.y(349)], fill=(200, 200, 200))
    s.save()


def second():
    s = Sheet("second")
    s.fill(-180, 180, 1848, 2420, CREAM)
    s.fill(-180, 180, 2420, 2519, BEIGE)
    s.fill(-180, 180, 1541, 1804, (222, 218, 206))
    z = 1848
    while z < 2420:                                           # sprayed foam: faint bands around the tank
        w = rng.uniform(7, 22)
        k = rng.normal(0, 3.2)
        s.fill(-180, 180, z, min(2420, z + w), tuple(int(c + k) for c in CREAM))
        z += w
    for z in np.linspace(1848, 2420, 7)[1:]:
        s.line(z, (208, 204, 192), 3)
    s.shade(0.8)
    for k in range(4):
        c = 45 + 90 * k
        s.fill(c - 22.5, c + 22.5, 1541, 1848, BLACK)
        for i, ch in enumerate("UNITED STATES"):
            if ch != " ":
                s.letter(ch, c, 2360 - i * 34.6, 19, 25.5, 4.6, 198, RED)
    s.fill(-180, 180, 1804, 1848, BLACK)
    for z in (1760, 1545):                                    # white stripes at the two separation planes
        s.fill(-180, 180, z - 2.5, z + 2.5, (226, 224, 216))
    s.save()


def third():
    s = Sheet("third")
    s.fill(-180, 180, 2519, 2832, (222, 217, 203))
    s.fill(-180, 180, 2832, 3107, (231, 229, 220))
    s.fill(-180, 180, 3107, 3160, (228, 225, 215))
    s.fill(-180, 180, 3258, 3594, (232, 232, 229))
    for z in np.linspace(2832, 3107, 5)[1:-1]:
        s.line(z, (222, 220, 211), 2)
    s.fill(-180, 180, 3594, 3750, (176, 179, 184))            # service module: aluminum paint
    s.shade(0.6)
    # The tapered ring's four quarters each have their own black block, no two alike
    for a, z0, z1 in ((-157.5, 2519, 2746), (-67.5, 2632, 2746), (22.5, 2519, 2632)):
        s.fill(a, a + 90, z0 + (6 if z0 == 2519 else 0), z1, BLACK)
    s.fill(-180, 180, 3160, 3258, BLACK)
    s.line(2832, (30, 30, 32), 5)
    s.line(3222, (52, 52, 56), 3)
    for d in range(4):                                        # adapter: panel joints and access doors
        s.upright(d * 90 + 45, 3340, 3594, (188, 188, 184), 5)
        s.upright(d * 90 + 45 + 4, 3340, 3594, (212, 208, 190), 2)
    s.line(3340, (186, 186, 182), 5)
    s.line(3590, (186, 186, 182), 4)
    for z in (3400, 3530):
        for d in range(8):
            x, y = s.x(-180 + d * 45 + 20), s.y(z)
            s.d.ellipse([x - 13, y - 10, x + 13, y + 10], outline=(176, 170, 146), width=3)
    x = s.x(-60)
    s.d.rectangle([x, s.y(3400), x + 62, s.y(3352)], outline=(150, 150, 148), width=4)
    # Service module: radiators, umbilical band and the small lettering high on its side
    w = (236, 237, 236)
    for d in (-45, 135):
        s.fill(d, d + 100, 3607, 3646, w)
        for z in np.linspace(3607, 3646, 7):
            s.line(z, (206, 208, 210), 2, d, min(180, d + 100))
            if d + 100 > 180:
                s.line(z, (206, 208, 210), 2, -180, d - 260)
    for d in range(8):
        s.fill(-180 + d * 45 + 6, -180 + d * 45 + 39, 3724, 3746, w)
    s.line(3720, (120, 122, 126), 4)
    s.line(3600, (120, 122, 126), 4)
    for d in range(6):
        s.upright(-150 + d * 60, 3600, 3720, (140, 143, 148), 3)
    for side in (8, 188):
        for i, ch in enumerate("UNITED"):
            s.letter(ch, side - 7 + i * 3.4, 3706, 3.4, 5.5, 0.9, 77, (24, 24, 28))
        for i, ch in enumerate("STATES"):
            s.letter(ch, side - 7 + i * 3.4, 3697, 3.4, 5.5, 0.9, 77, (24, 24, 28))
        s.flag(side + 24, 3702, 22, 12, 77)
    s.save()


if __name__ == "__main__":
    first()
    second()
    third()
    for n in SHEETS:
        p = os.path.join(OUT, f"skin_{n}.jpg")
        print(n, round(os.path.getsize(p) / 1e6, 2), "MB")
