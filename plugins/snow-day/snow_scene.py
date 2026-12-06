"""
Snow Day - scene renderer.

A snowy hillside village: snow falls in two layers, a kid sleds down the
hill, a snowman stands in the yard, chimneys puff smoke, pine trees wear snow
and houses glow. At night the windows light up, stars and the moon come out,
holiday lights twinkle on the roofs and (in December) a sleigh crosses the sky.

Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels so the pixel art stays crisp.
"""

import math
import random

import numpy as np
from PIL import Image

HOUSE = [
    "..........cc....",
    "....wwwwwwccw...",
    "...wwwwwwwwwww..",
    "..wRRRRRRRRRRRw.",
    ".wRRRRRRRRRRRRRw",
    "..HHHHHHHHHHHH..",
    "..HYYHHHHHHYYH..",
    "..HYYHHDDHHYYH..",
    "..HHHHHDDHHHHH..",
    "..HHHHHDDHHHHH..",
]
HOUSE_SMALL = [
    ".......cc...",
    "...wwwwccw..",
    "..wwwwwwwww.",
    ".wRRRRRRRRRw",
    "wRRRRRRRRRRR",
    ".HHHHHHHHHH.",
    ".HYYHHHHYYH.",
    ".HYYHDDHYYH.",
    ".HHHHDDHHHH.",
]
TREE = [
    "....w....",
    "...wGw...",
    "...GGG...",
    "..wGGGw..",
    "..GGGGG..",
    ".wGGGGGw.",
    ".GGGGGGG.",
    "wGGGGGGGw",
    "GGGGGGGGG",
    "....T....",
    "....T....",
]
TREE_SMALL = [
    "...w...",
    "..wGw..",
    "..GGG..",
    ".wGGGw.",
    ".GGGGG.",
    "wGGGGGw",
    "...T...",
]
SNOWMAN = [
    "...KKK...",
    "...KKK...",
    "..KKKKK..",
    "...www...",
    "..wewew..",
    "..wwwOO..",
    "...www...",
    "..SSSSS..",
    "b.wwSww.b",
    ".bwwwwwb.",
    "..wwKww..",
    ".wwwwwww.",
    ".wwwKwww.",
    ".wwwwwww.",
    "..wwwww..",
]
SLED_A = [
    "....hh.....",
    "...hhhh....",
    "...ssse....",
    "..jjjjjs...",
    ".jjjjjjj...",
    "rrrrrrrrrr.",
    ".r......r.r",
]
SLED_B = [
    "....hh.....",
    "...hhhh....",
    "...ssse....",
    "..jjjjj.s..",
    ".jjjjjjj...",
    "rrrrrrrrrr.",
    ".r......r.r",
]
SLEIGH = [
    "a....a....a....a...........",
    ".aaa..aaa..aaa..aaa....S...",
    ".aaaa.aaaa.aaaa.aaaa..SSSS.",
    ".a.a..a.a..a.a..a.a...SSSSS",
    "......................SS.SS",
]
MOON = [".mmm.", "mmmmm", "mmmmm", "mmmmm", ".mmm."]

LIGHT_COLORS = [(255, 40, 40), (40, 220, 60), (60, 120, 255), (255, 200, 30), (255, 90, 200)]


def _w(art):
    return max(len(r) for r in art)


class SnowScene:

    def __init__(self, width, height, speed=1.0, snow_amount=1.0,
                 holiday_lights=True, sleigh=True, seed=5):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.lights = holiday_lights
        self.sleigh = sleigh
        rnd = random.Random(seed)
        self.floor = self.dh - 4

        # ground: a sledding hill on the left that flattens out to the right
        hill_w = 0.42 * self.dw
        self.ground = []
        for x in range(self.dw):
            u = max(0.0, 1 - x / hill_w)
            g = self.floor - 10 * (u ** 1.4) + math.sin(x * 0.18) * 0.5
            self.ground.append(int(round(g)))

        # layout (fractions of width); narrow panels drop the second house
        self.items = []
        def place(art, fx, kind):
            x = int(fx * self.dw) - _w(art) // 2
            cx = max(0, min(self.dw - 1, x + _w(art) // 2))
            self.items.append({"art": art, "x": x, "y": self.ground[cx] - len(art) + 1, "kind": kind})
        if self.dw >= 100:
            place(TREE, 0.05, "tree")
            place(TREE_SMALL, 0.15, "tree")
            place(TREE, 0.33, "tree")
            place(HOUSE, 0.58, "house")
            place(SNOWMAN, 0.73, "snowman")
            place(HOUSE_SMALL, 0.86, "house")
            place(TREE_SMALL, 0.97, "tree")
        else:
            place(TREE, 0.08, "tree")
            place(HOUSE, 0.66, "house")
            place(SNOWMAN, 0.9, "snowman")
        self.chimneys = []
        for it in self.items:
            if it["kind"] == "house":
                for yy, row in enumerate(it["art"]):
                    if "cc" in row:
                        self.chimneys.append((it["x"] + row.index("cc") + 1, it["y"] + yy - 1))
                        break

        # snowflakes: (x, y0, fall speed, drift phase, size layer)
        n = int(self.dw * self.dh / 34 * max(0.2, float(snow_amount)))
        self.flakes = [(rnd.uniform(0, self.dw), rnd.uniform(0, self.dh),
                        rnd.uniform(3, 6) if i % 3 else rnd.uniform(7, 11),
                        rnd.uniform(0, 6.28), 0 if i % 3 else 1) for i in range(n)]
        self.stars = [(rnd.randrange(self.dw), rnd.randrange(0, max(1, self.floor - 12)),
                       rnd.uniform(0.5, 2.0), rnd.uniform(0, 6.28)) for _ in range(self.dw // 5)]
        self.far_hills = [self.floor - 6 + int(round(math.sin(x * 0.05 + 2) * 2 + math.sin(x * 0.13) * 1))
                          for x in range(self.dw)]
        self._bg = {}

    # -------------------------------------------------------------- helpers
    def _blit(self, px, art, x0, y0, pal):
        x0, y0 = int(round(x0)), int(round(y0))
        for yy, row in enumerate(art):
            Y = y0 + yy
            if not 0 <= Y < self.dh:
                continue
            for xx, ch in enumerate(row):
                if ch != ".":
                    X = x0 + xx
                    if 0 <= X < self.dw:
                        px[X, Y] = pal[ch]

    def _background(self, night):
        if night in self._bg:
            return self._bg[night]
        y = np.linspace(0, 1, self.dh)[:, None]
        if night:
            top, bot = np.array([4, 6, 26]), np.array([22, 28, 64])
            far, snow = np.array([55, 65, 105]), np.array([165, 180, 220])
        else:
            top, bot = np.array([80, 140, 225]), np.array([175, 205, 240])
            far, snow = np.array([200, 215, 235]), np.array([238, 242, 252])
        sky = top * (1 - y) + bot * y
        bg = np.repeat(sky[:, None, :], self.dw, axis=1).reshape(self.dh, self.dw, 3)
        for x in range(self.dw):
            bg[self.far_hills[x]:, x] = far
            g = self.ground[x]
            for yy in range(g, self.dh):
                shade = max(0.86, 1.0 - 0.03 * (yy - g))
                bg[yy, x] = snow * shade
            if g < self.dh:
                bg[g, x] = np.minimum(snow * 1.06, 255)
        self._bg[night] = bg
        return bg

    def _palette(self, night, t):
        snow = (170, 185, 225) if night else (240, 244, 252)
        lit = (255, 205, 90) if night else (80, 120, 170)
        return {
            "w": snow, "c": (120, 60, 50), "R": (150, 40, 35), "H": (170, 120, 80),
            "Y": lit, "D": (90, 50, 30), "G": (20, 110, 55) if not night else (15, 75, 45),
            "T": (100, 60, 30), "K": (25, 25, 30), "e": (20, 20, 20), "O": (255, 130, 20),
            "S": (220, 30, 40), "b": (110, 70, 40),
        }

    # --------------------------------------------------------------- render
    def render(self, t, night=False, lights=None, sleigh=None):
        """lights/sleigh override the constructor settings for this frame."""
        show_lights = self.lights if lights is None else lights
        show_sleigh = self.sleigh if sleigh is None else sleigh
        t *= self.speed
        img = Image.fromarray(np.clip(self._background(night), 0, 255).astype(np.uint8), "RGB")
        px = img.load()
        pal = self._palette(night, t)

        # sky: stars + moon at night, sun by day
        if night:
            for (x, y, f, ph) in self.stars:
                b = 0.5 + 0.5 * math.sin(t * f + ph)
                px[x, y] = tuple(int(160 + 90 * b) for _ in range(3))
            self._blit(px, MOON, self.dw * 0.80, 2, {"m": (240, 240, 210)})
        else:
            sx, sy = int(self.dw * 0.82), 3
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    if dx * dx + dy * dy <= 5 and 0 <= sx + dx < self.dw:
                        px[sx + dx, sy + dy] = (255, 235, 120)

        # sleigh crosses the night sky every ~50 s
        if night and show_sleigh:
            ph = (t + 20) % 50.0
            x = self.dw + 2 - ph * 9
            if x > -30:
                y = 3 + math.sin(t * 1.5) * 1
                self._blit(px, SLEIGH, x, y, {"a": (140, 95, 60), "S": (200, 35, 35)})

        # scenery
        for it in self.items:
            self._blit(px, it["art"], it["x"], it["y"], pal)
            if it["kind"] == "house" and show_lights and night:
                row = it["art"][4]
                yy = it["y"] + 4
                for i, ch in enumerate(row):
                    X = it["x"] + i
                    if ch != "." and i % 2 == 0 and 0 <= X < self.dw:
                        on = (int(t * 2) + i // 2) % 3 != 0
                        c = LIGHT_COLORS[(i // 2) % len(LIGHT_COLORS)]
                        px[X, yy] = c if on else tuple(v // 4 for v in c)

        # chimney smoke
        for (cx, cy) in self.chimneys:
            for n in range(5):
                life = (t * 0.4 + n * 0.2) % 1.0
                X = int(round(cx + life * 6 + math.sin(t * 2 + n) * 0.8))
                Y = int(round(cy - life * 9))
                if 0 <= X < self.dw and 0 <= Y < self.dh:
                    g = int((150 if night else 200) * (1 - life * 0.7))
                    px[X, Y] = (g, g, g + 10)

        # kid sledding down the hill every ~9 s
        ph = (t % 9.0)
        dist = 6 * ph + 4.5 * ph * ph            # speeds up down the slope
        sx = 2 + min(dist, self.dw + 20)
        if sx < self.dw + 12:
            gx = max(0, min(self.dw - 1, int(sx + 5)))
            gy = self.ground[gx]
            art = SLED_A if int(t * 3) % 2 == 0 else SLED_B
            self._blit(px, art, sx, gy - len(art) + 1,
                       {"h": (230, 40, 60), "s": (255, 210, 175), "e": (30, 20, 20),
                        "j": (40, 120, 230), "r": (200, 30, 30)})
            # spray of snow behind the sled
            for i in range(3):
                X = int(sx - 1 - i * 1.5)
                Y = gy - 1 - (i % 2)
                if 0 <= X < self.dw and 0 <= Y < self.dh and ph > 0.5:
                    px[X, Y] = pal["w"]

        # falling snow (in front of everything)
        for (x0, y0, spd, ph, big) in self.flakes:
            y = (y0 + t * spd) % (self.dh + 2) - 1
            x = (x0 + math.sin(t * 0.8 + ph) * (1.5 if big else 0.8) - t * 1.2) % self.dw
            X, Y = int(x), int(y)
            if 0 <= Y < self.dh:
                c = (255, 255, 255) if big else ((200, 210, 235) if night else (235, 240, 255))
                if not big and not night:
                    c = (255, 255, 255)
                px[X, Y] = c
                if big and Y + 1 < self.dh and night:
                    px[X, Y + 1] = (150, 160, 190)

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
