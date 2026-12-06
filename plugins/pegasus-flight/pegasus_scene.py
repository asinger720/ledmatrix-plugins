"""
Pegasus - scene renderer.

The winged horse of Greek myth flies over the sea at sunset. Wings beat,
legs gallop on the air, a trail of gold sparkles drifts behind, pink clouds
slide past at two speeds, the sun sinks into the water with a shimmering
reflection and the first stars come out.

Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels so the pixel art stays crisp.
"""

import math
import random

import numpy as np
from PIL import Image

# Faces RIGHT.
BODY_A = [
    "................HH....",
    "..............mHHHH...",
    "..............mHHeHHH.",
    "mm...........mHHH..HH.",
    ".mmHHHHHHHHHHHHH......",
    "..HHHHHHHHHHHHHH......",
    "...HHhhhhhhhhHH.......",
    "..HH.H.......HH.H.....",
    ".k...k......k...k.....",
]
BODY_B = [
    "................HH....",
    "..............mHHHH...",
    "..............mHHeHHH.",
    ".m...........mHHH..HH.",
    "mmmHHHHHHHHHHHHH......",
    "..HHHHHHHHHHHHHH......",
    "...HHhhhhhhhhHH.......",
    "...HH.H.....HH.H......",
    "....k..k...k....k.....",
]
WING_UP = [
    "ww........",
    "wWw.......",
    ".wWWw.....",
    "..wWWWw...",
    "...wWWWWw.",
    "....wWWWWw",
    ".....wWWWW",
]
WING_MID = [
    "wwwWWWWWW...",
    ".wwwWWWWWW..",
    "...wwwwWW...",
]
WING_DN = [
    ".....WWWw.",
    "....WWWw..",
    "...WWWw...",
    "..WWww....",
    ".www......",
    "ww........",
]
# (art, x offset, y offset) relative to the body's top-left
WINGS = [(WING_UP, 3, -3), (WING_MID, 2, 2), (WING_DN, 4, 3), (WING_MID, 2, 2)]
PAL = {"H": (245, 245, 250), "h": (190, 200, 225), "m": (240, 200, 90),
       "e": (30, 30, 60), "k": (230, 180, 60), "W": (252, 252, 255), "w": (170, 190, 235)}


def _clouds(L, h, y0, y1, n, rnd):
    a = np.zeros((h, L))
    xs = np.arange(L)
    for _ in range(n):
        cx, cy = rnd.uniform(0, L), rnd.uniform(y0, y1)
        rx, ry = rnd.uniform(6, 14), rnd.uniform(1.2, 2.4)
        dx = np.minimum(np.abs(xs - cx), L - np.abs(xs - cx))[None, :]
        dy = (np.arange(h) - cy)[:, None]
        a = np.maximum(a, 1 - (dx / rx) ** 2 - (dy / ry) ** 2)
    return np.clip(a * 2.5, 0, 1)


class PegasusScene:

    def __init__(self, width, height, speed=1.0, seed=3):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        rnd = random.Random(seed)

        self.horizon = int(self.dh * 0.66)
        ys = np.arange(self.dh)[:, None].astype(float)
        u = np.clip(ys / self.horizon, 0, 1)
        stops = [(0.0, (30, 20, 70)), (0.45, (120, 50, 120)), (0.75, (240, 110, 90)),
                 (1.0, (255, 190, 100))]
        sky = np.zeros((self.dh, 1, 3))
        for i in range(len(stops) - 1):
            a0, c0 = stops[i]
            a1, c1 = stops[i + 1]
            m = (u >= a0) & (u <= a1)
            f = ((u - a0) / (a1 - a0))[..., None]
            sky = np.where(m[..., None], np.array(c0) * (1 - f) + np.array(c1) * f, sky)
        sea_f = ((ys - self.horizon) / max(1, self.dh - self.horizon))[..., None]
        sea = np.array([90, 60, 110]) * (1 - sea_f) + np.array([20, 20, 60]) * sea_f
        col = np.where((ys >= self.horizon)[..., None], sea, sky)
        self.bg = np.repeat(col, self.dw, axis=1)

        self.sun_x = int(self.dw * 0.72)
        self.L = 256
        self.c_hi = _clouds(self.L, self.dh, 3, 8, 10, rnd)
        self.c_lo = _clouds(self.L, self.dh, self.horizon - 5, self.horizon - 1, 12, rnd)
        self.stars = [(rnd.randrange(self.dw), rnd.randrange(0, max(2, self.dh // 4)),
                       rnd.uniform(0.6, 2.0), rnd.uniform(0, 6.28)) for _ in range(self.dw // 6)]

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

    def render(self, t):
        t *= self.speed
        frame = self.bg.copy()

        # sun sinking into the sea (half disc above the horizon) and its glow
        ys = np.arange(self.dh)[:, None]
        xs = np.arange(self.dw)[None, :]
        r = 5.0
        d2 = (xs - self.sun_x) ** 2 + ((ys - self.horizon) * 1.0) ** 2
        glow = np.clip(1 - np.sqrt(d2) / 22, 0, 1) * (ys < self.horizon)
        frame += glow[..., None] * np.array([60, 35, 10])
        disc = (d2 <= r * r) & (ys < self.horizon)
        frame[disc] = (255, 225, 130)

        # pink clouds at two speeds
        for a, spd, c in ((self.c_hi, 2.0, (255, 170, 190)), (self.c_lo, 5.0, (255, 140, 150))):
            off = int(t * spd) % self.L
            cols = (np.arange(self.dw) + off) % self.L
            aa = a[:, cols][..., None] * 0.85
            frame = frame * (1 - aa) + np.array(c) * aa

        img = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), "RGB")
        px = img.load()

        # stars twinkle high up
        for (x, y, f, ph) in self.stars:
            b = 0.5 + 0.5 * math.sin(t * f + ph)
            q = px[x, y]
            px[x, y] = tuple(min(255, int(v + 110 * b)) for v in q)

        # sun reflection and wave lines on the sea
        for y in range(self.horizon + 1, self.dh):
            w = max(1, int(4 - (y - self.horizon) * 0.35))
            for dx in range(-w, w + 1):
                if (dx * 2 + y + int(t * 5)) % 4 == 0 or (abs(dx) <= 1 and y % 2 == 0):
                    X = self.sun_x + dx + int(math.sin(t * 2 + y) * 1.2)
                    if 0 <= X < self.dw:
                        px[X, y] = (255, 200, 110)
        for i in range(self.dw // 5):
            y = self.horizon + 2 + (i * 7) % max(1, self.dh - self.horizon - 2)
            x = int((i * 37 - t * (3 + (y - self.horizon) * 0.6)) % self.dw)
            for dx in range(3):
                X = (x + dx) % self.dw
                px[X, y] = (150, 110, 170)

        # pegasus
        bx = self.dw * 0.30 + math.sin(t * 0.3) * 6 - 11
        flap = int(t * 6) % 4
        by = self.dh * 0.28 + math.sin(t * 6 * math.pi / 2) * 0.0 + (-1 if flap == 2 else 0) \
            + math.sin(t * 0.8) * 2
        # gold sparkle trail
        for i in range(16):
            age = ((t * 1.2 + i / 16) % 1.0)
            X = int(bx + 2 - age * 28 + math.sin(i * 2.3) * 1.5)
            Y = int(by + 5 + math.sin(t * 3 + i) * 2 + age * 2)
            if 0 <= X < self.dw and 0 <= Y < self.dh:
                b = (1 - age) ** 1.5
                q = px[X, Y]
                px[X, Y] = tuple(int(q[j] * (1 - b) + (255, 230, 130)[j] * b) for j in range(3))
        wing, ox, oy = WINGS[flap]
        far_wing = WINGS[(flap + 2) % 4]
        # the far wing sits behind the body, a little darker
        dim = {k: tuple(int(c * 0.72) for c in v) for k, v in PAL.items()}
        self._blit(px, far_wing[0], bx + far_wing[1] + 2, by + far_wing[2] - 1, dim)
        body = BODY_A if int(t * 4) % 2 == 0 else BODY_B
        self._blit(px, body, bx, by, PAL)
        self._blit(px, wing, bx + ox, by + oy, PAL)

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
