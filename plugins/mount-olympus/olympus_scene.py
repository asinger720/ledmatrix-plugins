"""
Mount Olympus - scene renderer.

A storm rolls over Mount Olympus. A marble temple glows gold on the summit
above a band of drifting clouds, dark storm clouds churn overhead, lightning
bolts crack down with a flash that lights the whole sky, rain slants past and
an eagle glides by now and then.

Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels so the pixel art stays crisp.
"""

import math
import random

import numpy as np
from PIL import Image

TEMPLE = [
    "........M........",
    "......MMMMM......",
    "....MMMMMMMMM....",
    "..MMMMMMMMMMMMM..",
    "..DDDDDDDDDDDDD..",
    "..CgCgCgCgCgCgC..",
    "..CgCgCgCgCgCgC..",
    "..CgCgCgCgCgCgC..",
    ".MMMMMMMMMMMMMMM.",
    "MMMMMMMMMMMMMMMMM",
]
EAGLE_UP = ["a.....a", ".a...a.", "..aha..", "...b..."]
EAGLE_DN = ["...h...", ".aabaa.", "a.....a", "......."]


def _cloud_strip(L, h, y0, y1, density, rnd, base):
    """Return (rgb, alpha) arrays for a horizontally wrapping band of clouds."""
    alpha = np.zeros((h, L))
    xs = np.arange(L)
    for _ in range(int(L / 10 * density)):
        cx, cy = rnd.uniform(0, L), rnd.uniform(y0, y1)
        rx, ry = rnd.uniform(5, 12), rnd.uniform(1.6, 3.2)
        dx = np.minimum(np.abs(xs - cx), L - np.abs(xs - cx))[None, :]
        dy = (np.arange(h) - cy)[:, None]
        alpha = np.maximum(alpha, 1 - (dx / rx) ** 2 - (dy / ry) ** 2)
    alpha = np.clip(alpha * 2.2, 0, 1)
    shade = np.clip(1 - (np.arange(h)[:, None] - y0) / max(1, (y1 - y0 + 4)) * 0.5, 0.5, 1)
    rgb = np.repeat((np.array(base)[None, None, :] * shade[..., None]), L, axis=1)
    return rgb, alpha


class OlympusScene:

    def __init__(self, width, height, speed=1.0, lightning_every=4.0, rain=True, seed=9):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.every = max(1.5, float(lightning_every))
        self.rain = rain
        self.seed = seed
        rnd = random.Random(seed)

        # sky
        y = np.linspace(0, 1, self.dh)[:, None]
        sky = np.array([18, 12, 38]) * (1 - y) + np.array([60, 45, 85]) * y
        self.sky = np.repeat(sky[:, None, :], self.dw, axis=1).reshape(self.dh, self.dw, 3)

        # mountains: far range + Olympus in the middle
        self.cx = self.dw // 2
        self.peak = 11
        far = np.zeros((self.dh, self.dw), bool)
        mtn = np.zeros((self.dh, self.dw), bool)
        self.mtn_top = []
        for x in range(self.dw):
            ft = int(self.dh - 9 + math.sin(x * 0.09) * 2 + math.sin(x * 0.23 + 1) * 1.5)
            far[ft:, x] = True
            d = abs(x - self.cx)
            mt = int(self.peak + max(0, d - 6) * 0.42 + math.sin(x * 0.7) * 0.6)
            mt = min(mt, self.dh)
            mtn[mt:, x] = True
            self.mtn_top.append(mt)
        self.far, self.mtn = far, mtn
        self.mtn_rgb = np.zeros((self.dh, self.dw, 3))
        for x in range(self.dw):
            top = self.mtn_top[x]
            lit = 1.0 if x < self.cx else 0.75           # light from the left
            for yy in range(top, self.dh):
                snow_line = self.peak + 5 + int(round(math.sin(x * 1.3) * 1.2))
                if yy < snow_line:
                    c = np.array([215, 220, 238]) * lit   # snowcap
                else:
                    c = np.array([92, 82, 110]) * lit * (1 - 0.012 * (yy - self.peak))
                self.mtn_rgb[yy, x] = c

        # clouds
        self.L = 256
        self.top_rgb, self.top_a = _cloud_strip(self.L, self.dh, -2, 6, 1.6, rnd, (55, 48, 78))
        self.mid_rgb, self.mid_a = _cloud_strip(self.L, self.dh, self.peak + 9, self.peak + 13,
                                                1.3, rnd, (175, 170, 200))
        self.drops = [(rnd.uniform(0, self.dw), rnd.uniform(0, self.dh), rnd.uniform(22, 30))
                      for _ in range(self.dw * self.dh // 40)]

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

    def _bolt(self, n):
        """Jagged path (list of (x, y)) for strike n, plus one short branch."""
        rnd = random.Random(self.seed * 1000 + n)
        side = rnd.choice([-1, 1])
        x = self.cx + side * rnd.uniform(14, self.dw * 0.45)
        x = max(2, min(self.dw - 3, x))
        y = 2
        pts = [(x, y)]
        ground = self.dh - 3
        while y < ground:
            y += rnd.randint(1, 3)
            x += rnd.choice([-2, -1, -1, 0, 1, 1, 2])
            pts.append((x, min(y, ground)))
        b = []
        if len(pts) > 6:
            bx, by = pts[len(pts) // 3]
            d = rnd.choice([-1, 1])
            for _ in range(rnd.randint(3, 6)):
                by += rnd.randint(1, 2)
                bx += d * rnd.randint(1, 2)
                b.append((bx, by))
        return pts, b

    # --------------------------------------------------------------- render
    def render(self, t):
        t *= self.speed
        n = int(t // self.every)
        since = t - n * self.every
        # flicker: on, off, on again, then fade
        if since < 0.08 or 0.16 <= since < 0.30:
            flash = 1.0
        elif since < 0.6:
            flash = max(0.0, 1 - (since - 0.30) / 0.30) * 0.5
        else:
            flash = 0.0
        bolt_on = since < 0.08 or 0.16 <= since < 0.30

        frame = self.sky + flash * np.array([70, 65, 95])
        frame[self.far] = np.array([45, 38, 65]) + flash * 40
        frame[self.mtn] = self.mtn_rgb[self.mtn] * (1 + flash * 0.45)

        # top storm clouds (two speeds) and the band of clouds round the mountain
        for rgb, a, spd in ((self.top_rgb, self.top_a, 4.0), (self.mid_rgb, self.mid_a, 6.5)):
            off = int(t * spd) % self.L
            cols = (np.arange(self.dw) + off) % self.L
            aa = a[:, cols][..., None]
            frame = frame * (1 - aa) + (rgb[:, cols] * (1 + flash * 0.6)) * aa

        img = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), "RGB")
        px = img.load()

        # temple on the summit, glowing between the columns
        glow = 0.75 + 0.25 * math.sin(t * 1.6)
        tw = len(TEMPLE[0])
        self._blit(px, TEMPLE, self.cx - tw // 2, self.peak - len(TEMPLE) + 1, {
            "M": (235, 230, 220), "D": (200, 170, 90), "C": (220, 215, 205),
            "g": (int(255 * glow), int(200 * glow), int(70 * glow))})

        # eagle glides across every ~20 s
        ph = (t + 7) % 20.0
        ex = -8 + ph * 12
        if ex < self.dw + 2:
            art = EAGLE_UP if int(t * 3) % 2 == 0 else EAGLE_DN
            self._blit(px, art, ex, self.dh * 0.45 + math.sin(t) * 2,
                       {"a": (60, 45, 35), "h": (235, 235, 230), "b": (230, 180, 40)})

        # rain
        if self.rain:
            for (x0, y0, spd) in self.drops:
                yy = (y0 + t * spd) % self.dh
                xx = (x0 - t * spd * 0.35) % self.dw
                X, Y = int(xx), int(yy)
                c = (110, 120, 165) if flash < 0.2 else (200, 205, 235)
                px[X, Y] = c
                if Y > 0:
                    X2 = (X + 1) % self.dw
                    px[X2, Y - 1] = tuple(v * 2 // 3 for v in c)

        # lightning
        if bolt_on:
            main, branch = self._bolt(n)
            for path, col in ((main, (255, 255, 235)), (branch, (200, 200, 255))):
                prev = None
                for (x, y) in path:
                    if prev:
                        x0, y0 = prev
                        steps = int(max(abs(x - x0), abs(y - y0))) + 1
                        for s in range(steps + 1):
                            X = int(round(x0 + (x - x0) * s / steps))
                            Y = int(round(y0 + (y - y0) * s / steps))
                            if 0 <= X < self.dw and 0 <= Y < self.dh:
                                px[X, Y] = col
                                if X + 1 < self.dw and col[2] > 230:
                                    q = px[X + 1, Y]
                                    px[X + 1, Y] = tuple(min(255, v + 90) for v in q)
                    prev = (x, y)
            # impact glow
            gx, gy = main[-1]
            for dx in range(-2, 3):
                X = int(gx + dx)
                if 0 <= X < self.dw:
                    px[X, int(gy)] = (255, 240, 180)

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
