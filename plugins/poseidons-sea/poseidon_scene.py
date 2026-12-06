"""
Poseidon's Sea - scene renderer.

A Greek ship with a striped sail rows across a rolling night sea under the
moon. Waves roll by in three layers with foam on the crests. Every so often
a sea serpent arches out of the water and dives again, and Poseidon's golden
trident rises from the waves in a burst of light before sinking back.

Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels so the pixel art stays crisp.
"""

import math
import random

import numpy as np
from PIL import Image

SHIP = [
    "..........f...........",
    "......SSSSSSSSS.......",
    "......SrSrSrSrS.......",
    "......SrSrSrSrS.......",
    "......SrSrSrSrS.......",
    "......SSSSSSSSS.......",
    "..........M...........",
    "d.........M..........d",
    "dd........M.........dd",
    ".dddddddddddddddddeddd",
    "..dddddddddddddddddd..",
]
OARS_A = ["...o.o.o.o.o.o.o.o....", "..o.o.o.o.o.o.o.o....."]
OARS_B = ["...o.o.o.o.o.o.o.o....", "....o.o.o.o.o.o.o.o..."]
SHIP_PAL = {"f": (230, 60, 50), "S": (235, 225, 205), "r": (200, 50, 45), "M": (110, 70, 40),
            "d": (120, 70, 40), "e": (255, 255, 255), "o": (150, 100, 55)}
TRIDENT = [
    "Y..Y..Y",
    "Y..Y..Y",
    "YY.Y.YY",
    ".YYYYY.",
    "...Y...",
    "...Y...",
    "...Y...",
    "...Y...",
    "...Y...",
    "...Y...",
    "...Y...",
    "...Y...",
    "...Y...",
    "...Y...",
]
MOON = [".mmm.", "mmmcm", "mcmmm", "mmmmm", ".mmm."]


class PoseidonScene:

    def __init__(self, width, height, speed=1.0, serpent=True, trident=True, seed=8):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.show_serpent = serpent
        self.show_trident = trident
        rnd = random.Random(seed)

        y = np.linspace(0, 1, self.dh)[:, None]
        sky = np.array([5, 12, 35]) * (1 - y) + np.array([25, 55, 85]) * y
        self.sky = np.repeat(sky[:, None, :], self.dw, axis=1).reshape(self.dh, self.dw, 3)
        self.stars = [(rnd.randrange(self.dw), rnd.randrange(0, self.dh // 3),
                       rnd.uniform(0.6, 2.0), rnd.uniform(0, 6.28)) for _ in range(self.dw // 5)]
        self.sea = self.dh * 0.55                     # mean water line

    # -------------------------------------------------------------- helpers
    def _blit(self, px, art, x0, y0, pal, clip_y=None):
        x0, y0 = int(round(x0)), int(round(y0))
        for yy, row in enumerate(art):
            Y = y0 + yy
            if not 0 <= Y < self.dh or (clip_y is not None and Y >= clip_y):
                continue
            for xx, ch in enumerate(row):
                if ch != ".":
                    X = x0 + xx
                    if 0 <= X < self.dw:
                        px[X, Y] = pal[ch]

    def _wave(self, x, t, layer):
        """Water surface height (design px) for a layer: 0 back, 1 middle, 2 front."""
        base = self.sea + layer * 3.2
        amp = 1.0 + layer * 0.7
        spd = 6 + layer * 5
        return base + amp * math.sin((x + t * spd) * (0.16 - layer * 0.03) + layer) \
            + 0.6 * math.sin((x + t * spd * 0.7) * 0.37 + layer * 2)

    # --------------------------------------------------------------- render
    def render(self, t):
        t *= self.speed
        frame = self.sky.copy()
        # trident glow lights the sky a little
        tri_phase = (t + 6) % 24.0
        tri_up = 0.0
        if self.show_trident:
            if tri_phase < 2.0:
                tri_up = tri_phase / 2.0
            elif tri_phase < 6.0:
                tri_up = 1.0
            elif tri_phase < 8.0:
                tri_up = 1 - (tri_phase - 6.0) / 2.0
        tri_x = int(self.dw * 0.68)
        if tri_up > 0:
            ys = np.arange(self.dh)[:, None]
            xs = np.arange(self.dw)[None, :]
            d = np.sqrt((xs - tri_x - 3) ** 2 + ((ys - self.sea + 8) * 1.4) ** 2)
            g = np.clip(1 - d / 26, 0, 1) * tri_up * (0.7 + 0.3 * math.sin(t * 5))
            frame += g[..., None] * np.array([90, 75, 20])

        img = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), "RGB")
        px = img.load()

        for (x, y, f, ph) in self.stars:
            b = 0.5 + 0.5 * math.sin(t * f + ph)
            px[x, y] = tuple(int(120 + 120 * b) for _ in range(3))
        self._blit(px, MOON, self.dw * 0.12, 2, {"m": (240, 240, 215), "c": (205, 205, 185)})

        xs_all = np.arange(self.dw)
        ys_all = np.arange(self.dh)[:, None]

        def water(layer, col, foam):
            """Composite one wave layer with numpy (fast on a Pi)."""
            spd = 6 + layer * 5
            top = (self.sea + layer * 3.2
                   + (1.0 + layer * 0.7) * np.sin((xs_all + t * spd) * (0.16 - layer * 0.03) + layer)
                   + 0.6 * np.sin((xs_all + t * spd * 0.7) * 0.37 + layer * 2))
            y0 = np.round(top).astype(int)
            depth = ys_all - top[None, :]
            mask = ys_all >= y0[None, :]
            shade = np.clip(1 - depth * 0.04, 0.55, 1)[..., None]
            rgb = np.array(col)[None, None, :] * shade
            slope = np.roll(top, -1) - top
            crest = (slope > 0.25) | ((xs_all * 7 + int(t * 3)) % 11 == 0)
            fy, fx = y0[crest], xs_all[crest]
            ok = (fy >= 0) & (fy < self.dh)
            rgb[fy[ok], fx[ok]] = foam
            arr = np.asarray(img).copy()
            arr[mask] = rgb[mask].astype(np.uint8)
            img.paste(Image.fromarray(arr, "RGB"))

        water(0, (25, 70, 120), (130, 170, 200))
        px = img.load()

        # sea serpent: humps travel along and the head leads, every ~16 s
        if self.show_serpent and tri_up == 0:
            sph = (t + 3) % 16.0
            if sph < 7.0:
                head_x = self.dw * (0.50 if self.dw >= 100 else 0.58) + sph * 6
                emerge = math.sin(min(1.0, sph / 7.0) * math.pi)      # rise then dive
                for i in range(38 if self.dw >= 100 else 22):
                    x = head_x - i * 0.9
                    s = 0.5 + 0.5 * math.sin(i * 0.28 - sph * 3)
                    y = self._wave(x, t, 0) - 1 - emerge * s * 8
                    X, Y = int(round(x)), int(round(y))
                    if 0 <= X < self.dw and y < self._wave(x, t, 0) - 0.5:
                        for dy in (0, 1):
                            if 0 <= Y + dy < self.dh:
                                c = (40, 150, 90) if (i + dy) % 3 else (90, 200, 120)
                                px[X, Y + dy] = c
                        if 0 <= Y + 2 < self.dh and Y + 2 < self._wave(x, t, 0):
                            px[X, Y + 2] = (200, 220, 120)          # pale belly
                # head
                hx = int(round(head_x))
                hy = int(round(self._wave(head_x, t, 0) - 1 - emerge * (0.5 + 0.5 * math.sin(-sph * 3)) * 8))
                if emerge > 0.3:
                    self._blit(px, [".GGG.", "GGGeG", "GGGGG", ".r.r."], hx, hy - 2,
                               {"G": (40, 150, 90), "e": (255, 230, 60), "r": (230, 60, 60)})

        # trident rises out of the water
        if tri_up > 0:
            top = self.sea - 14 * tri_up + 3
            self._blit(px, TRIDENT, tri_x, top, {"Y": (255, 215, 70)})
            for j in range(8):
                a = t * 2 + j * math.pi / 4
                r = 6 + math.sin(t * 4 + j) * 1.5
                X = int(tri_x + 3 + math.cos(a) * r)
                Y = int(top + 2 + math.sin(a) * r * 0.6)
                if 0 <= X < self.dw and 0 <= Y < self.dh:
                    px[X, Y] = (255, 250, 200)

        water(1, (20, 85, 140), (170, 205, 230))
        px = img.load()

        # ship rides the middle waves
        sx = self.dw * 0.18 + math.sin(t * 0.2) * 5
        sy = self._wave(sx + 11, t, 1) - len(SHIP) + 1
        self._blit(px, SHIP, sx, sy, SHIP_PAL)
        oars = OARS_A if int(t * 3) % 2 == 0 else OARS_B
        self._blit(px, oars, sx, sy + len(SHIP), SHIP_PAL)

        water(2, (15, 60, 110), (210, 235, 250))

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
