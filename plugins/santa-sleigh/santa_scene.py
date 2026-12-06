"""
Santa's Sleigh - scene renderer.

Santa and his reindeer fly over a snowy town at night. The rooftops scroll
past below, presents drop from the sleigh and land on the roofs with a
sparkle, gold dust trails behind, snow drifts down, and an optional line of
text (the Christmas countdown) sits at the top.

Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels so the pixel art stays crisp.
"""

import math
import random

import numpy as np
from PIL import Image

import santa_font as pixfont

# Faces RIGHT (flying right; the town scrolls left underneath).
SLEIGH = [
    "..........WW........",
    "....p....RRRW.......",
    "...ppp..RRRR........",
    "..ppppp.Wss.........",
    "..ppppp.WWWRR.......",
    ".rrrrrrrrrrrrrr.....",
    "rrYYYYYYYYYYYrrr....",
    ".rrrrrrrrrrrrrr.....",
    "..Y..........Y......",
    "YYYYYYYYYYYYYYYYY...",
]
REINDEER_A = [
    ".....a.a.",
    "......aa.",
    "......ddd",
    "ddddddd..",
    ".dddddd..",
    ".d..d.dd.",
]
REINDEER_B = [
    ".....a.a.",
    "......aa.",
    "......ddd",
    "ddddddd..",
    ".dddddd..",
    "d..d..d.d",
]
PRESENTS = [
    {"b": (220, 40, 50), "y": (255, 220, 60)},
    {"b": (40, 170, 70), "y": (255, 60, 60)},
    {"b": (60, 110, 240), "y": (255, 255, 255)},
    {"b": (200, 60, 220), "y": (255, 220, 60)},
]
PRESENT = ["byb", "yyy", "byb"]
MOON = [".mmmm.", "mmmmcm", "mmcmmm", "mmmmmm", "mmmmcm", ".mmmm."]

SLEIGH_PAL = {"W": (245, 245, 245), "R": (220, 30, 35), "s": (255, 205, 170),
              "p": (150, 100, 50), "r": (190, 25, 30), "Y": (240, 190, 50)}
DEER_PAL = {"a": (200, 160, 110), "d": (150, 95, 55)}


class SantaScene:

    def __init__(self, width, height, speed=1.0, snow=True, seed=24):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.snow = snow
        self.overlay = []            # list of lines; each line = [(text, color), ...]
        rnd = random.Random(seed)
        self.n_deer = 4 if self.dw >= 100 else 2

        # --- sky
        y = np.linspace(0, 1, self.dh)[:, None]
        sky = np.array([3, 5, 24]) * (1 - y) + np.array([26, 30, 70]) * y
        self.sky = np.repeat(sky[:, None, :], self.dw, axis=1).reshape(self.dh, self.dw, 3)
        self.stars = [(rnd.randrange(self.dw), rnd.randrange(0, self.dh - 12),
                       rnd.uniform(0.6, 2.2), rnd.uniform(0, 6.28)) for _ in range(self.dw // 4)]

        # --- far hills (parallax strip) and the town (scrolling strip)
        self.L = 384
        self.hills = [self.dh - 9 + int(round(math.sin(x * 2 * math.pi / self.L * 3) * 2
                                              + math.sin(x * 2 * math.pi / self.L * 7) * 1))
                      for x in range(self.L)]
        self.town = np.zeros((self.dh, self.L, 3), np.uint8)
        self.town_mask = np.zeros((self.dh, self.L), bool)
        self.roof = [self.dh] * self.L            # top of the town at each column
        self.windows = []                          # (x, y) lit windows, twinkle a bit
        self.chimneys = []
        x = 0
        while x < self.L - 14:
            w = rnd.randint(10, 15)
            hgt = rnd.randint(4, 7)
            self._house(x, w, hgt, rnd)
            x += w + rnd.randint(1, 4)
        self.flakes = [(rnd.uniform(0, self.dw), rnd.uniform(0, self.dh), rnd.uniform(3, 7),
                        rnd.uniform(0, 6.28)) for _ in range(self.dw * self.dh // 45)]

    def _house(self, x0, w, hgt, rnd):
        ground = self.dh - 1
        top = ground - hgt
        wall = rnd.choice([(120, 70, 45), (95, 85, 110), (140, 110, 80), (80, 60, 50)])
        roof = rnd.choice([(110, 35, 35), (60, 70, 90), (90, 55, 40)])
        snow = (200, 210, 235)
        roof_h = max(2, w // 4)
        for xx in range(w):
            X = x0 + xx
            # pitched roof with snow on top
            d = abs(xx - (w - 1) / 2)
            rt = top - roof_h + int(d * roof_h * 2 / w)
            for yy in range(rt, ground + 1):
                if yy < top:
                    c = snow if yy <= rt else roof
                else:
                    c = wall
                self.town[yy, X] = c
                self.town_mask[yy, X] = True
            self.roof[X] = min(self.roof[X], rt)
        # chimney
        cx = x0 + (w * 3) // 4
        for yy in range(top - roof_h - 2, top - 1):
            for X in (cx, cx + 1):
                if self.town_mask[yy, X] is False or True:
                    self.town[yy, X] = (90, 50, 40)
                    self.town_mask[yy, X] = True
        self.town[top - roof_h - 2, cx] = snow
        self.town[top - roof_h - 2, cx + 1] = snow
        self.roof[cx] = min(self.roof[cx], top - roof_h - 2)
        self.roof[cx + 1] = min(self.roof[cx + 1], top - roof_h - 2)
        self.chimneys.append((cx, top - roof_h - 3))
        # windows (2x2) and a door
        for wx in range(x0 + 2, x0 + w - 3, 4):
            for wy in range(top + 1, ground - 2, 3):
                self.windows.append((wx, wy, rnd.uniform(0, 6.28)))
        dx = x0 + w // 2 - 1
        for yy in range(ground - 2, ground + 1):
            self.town[yy, dx] = (60, 35, 20)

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

    def _sleigh_pos(self, t):
        span = 20 + self.n_deer * 9
        x = (self.dw - span) * 0.32 + math.sin(t * 0.25) * 6
        y = self.dh * 0.12 + math.sin(t * 0.9) * 1.6 + (max(0, 7 * len(self.overlay) - 4))
        return x, y

    # --------------------------------------------------------------- render
    def render(self, t):
        t *= self.speed
        frame = self.sky.copy()

        # far hills
        off_h = (t * 3.0) % self.L
        cols = (np.arange(self.dw) + off_h).astype(int) % self.L
        for i, c in enumerate(cols):
            frame[self.hills[c]:, i] = (40, 48, 85)

        # town strip
        off_t = (t * 9.0) % self.L
        cols_t = (np.arange(self.dw) + off_t).astype(int) % self.L
        m = self.town_mask[:, cols_t]
        frame[m] = self.town[:, cols_t][m]

        img = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), "RGB")
        px = img.load()

        # stars and moon
        for (x, y, f, ph) in self.stars:
            if not self.town_mask[y, (x + int(off_t)) % self.L]:
                b = 0.5 + 0.5 * math.sin(t * f + ph)
                px[x, y] = tuple(int(150 + 100 * b) for _ in range(3))
        if len(self.overlay) < 2:
            self._blit(px, MOON, self.dw - 12, 2 if not self.overlay else 8,
                       {"m": (245, 240, 205), "c": (215, 210, 175)})

        # lit windows (twinkle softly)
        for (wx, wy, ph) in self.windows:
            sx = (wx - off_t) % self.L
            if sx < self.dw + 2:
                b = 0.8 + 0.2 * math.sin(t * 1.7 + ph)
                c = (int(255 * b), int(200 * b), int(90 * b))
                for dx in (0, 1):
                    for dy in (0, 1):
                        X = int(sx) + dx
                        if 0 <= X < self.dw:
                            px[X, wy + dy] = c

        # chimney smoke
        for (cx, cy) in self.chimneys:
            sx = (cx - off_t) % self.L
            if sx < self.dw + 6:
                for n in range(3):
                    life = (t * 0.5 + n * 0.33 + cx * 0.07) % 1.0
                    X = int(sx + 0.5 - life * 3)
                    Y = int(cy - life * 6)
                    if 0 <= X < self.dw and 0 <= Y < self.dh:
                        g = int(130 * (1 - life * 0.6))
                        px[X, Y] = (g, g, g + 10)

        # sleigh, reins and reindeer
        sx, sy = self._sleigh_pos(t)
        # gold dust trail
        for i in range(14):
            age = ((t * 1.5 + i / 14) % 1.0)
            X = int(sx + 2 - age * 30 + math.sin(i * 3.1) * 1.5)
            Y = int(sy + 8 + math.sin(t * 3 + i) * 1.5 + age * 3)
            if 0 <= X < self.dw and 0 <= Y < self.dh:
                b = 1 - age
                px[X, Y] = (int(255 * b), int(215 * b), int(90 * b))
        self._blit(px, SLEIGH, sx, sy, SLEIGH_PAL)
        for i in range(self.n_deer):
            art = REINDEER_A if (int(t * 5) + i) % 2 == 0 else REINDEER_B
            dx = sx + 20 + i * 9
            dy = sy + 1 + math.sin(t * 5 + i * 0.8) * 0.8
            self._blit(px, art, dx, dy, DEER_PAL)
        # reins
        x0 = int(sx + 15)
        x1 = int(sx + 20 + (self.n_deer - 1) * 9 + 4)
        Y = int(round(sy + 4))
        for X in range(x0, x1):
            if 0 <= X < self.dw and 0 <= Y < self.dh and sum(px[X, Y]) < 200:
                px[X, Y] = (200, 160, 60)
        # lead reindeer nose glows a soft warm white
        nx = int(sx + 20 + (self.n_deer - 1) * 9 + 8)
        ny = int(sy + 1 + 2)
        if 0 <= nx < self.dw and 0 <= ny < self.dh:
            px[nx, ny] = (255, 245, 210)

        # presents: one drops every 2.5 s, falls, lands with a sparkle
        cycle = 3.0
        k0 = int(t // cycle)
        for k in (k0 - 1, k0):
            age = t - k * cycle
            if age < 0:
                continue
            drop_x = sx + 4
            # where it lands: the roof under the drop point at that moment
            px_x = int(drop_x)
            y_start = sy + 7
            fall = y_start + 0.5 * 16 * age * age
            col = int((px_x + off_t)) % self.L
            roof_y = self.roof[col] - 3
            pal = PRESENTS[k % len(PRESENTS)]
            if fall < roof_y:
                self._blit(px, PRESENT, drop_x - 1, fall, pal)
            else:
                # landed: drifts left with the town, sparkle fades
                t_land = math.sqrt(max(0.0, (roof_y - y_start) * 2 / 16))
                since = age - t_land
                if since < 0.8:
                    lx = drop_x - since * 9.0
                    for j in range(6):
                        a = j * math.pi / 3 + since * 2
                        r = 1 + since * 5
                        X = int(lx + math.cos(a) * r)
                        Y = int(roof_y + 1 + math.sin(a) * r * 0.7)
                        if 0 <= X < self.dw and 0 <= Y < self.dh:
                            b = 1 - since / 0.8
                            px[X, Y] = (int(255 * b), int(240 * b), int(150 * b))

        # light snow
        if self.snow:
            for (x0f, y0f, spd, ph) in self.flakes:
                Y = int((y0f + t * spd) % self.dh)
                X = int((x0f + math.sin(t + ph) - t * 4) % self.dw)
                px[X, Y] = (225, 230, 250)

        # text overlay (countdown)
        y = 1
        for line in self.overlay:
            total = sum(pixfont.text_width(s) for s, _ in line) + 4 * (len(line) - 1)
            x = (self.dw - total) // 2
            for s, c in line:
                pixfont.draw_text(img, s, x, y, c)
                x += pixfont.text_width(s) + 4
            y += 7

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
