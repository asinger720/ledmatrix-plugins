"""
Under the Sea - scene renderer.

Fish swim past at different depths, a jellyfish pulses its way up, a sea
turtle glides by now and then, a crab scuttles across the sand, seaweed sways,
bubbles rise from a treasure chest and light rays shimmer down from above.

Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels so the pixel art stays crisp.
"""

import math
import random

import numpy as np
from PIL import Image

# ----------------------------------------------------------------- sprites
# Fish face LEFT (eye on the left); they're mirrored when swimming right.
FISH_A = [
    "....dd...",
    "..bbbbb.t",
    ".ebbbbbtt",
    "..bbbbb.t",
    "....d....",
]
FISH_B = [
    "....dd...",
    "..bbbbbt.",
    ".ebbbbbtt",
    "..bbbbbt.",
    "....d....",
]
# Taller, rounder fish
ROUND_A = [
    "...dd.....",
    "..bbbb...t",
    ".bbsbbb.tt",
    "ebbsbbbbtt",
    ".bbsbbb.tt",
    "..bbbb...t",
    "...d......",
]
ROUND_B = [
    "...dd.....",
    "..bbbb..t.",
    ".bbsbbb.tt",
    "ebbsbbbbtt",
    ".bbsbbb.tt",
    "..bbbb..t.",
    "...d......",
]
MINNOW = [".sst", "ess."]

JELLY_OPEN = [
    "..mmm..",
    ".mmmmm.",
    "mmLmmLm",
    "mmmmmmm",
    ".t.t.t.",
    ".t.t.t.",
    "t.t.t..",
    "..t.t.t",
]
JELLY_SHUT = [
    "..mmm..",
    ".mmmmm.",
    ".mLmLm.",
    ".mmmmm.",
    "..t.t..",
    ".t.t.t.",
    ".t.t.t.",
    "t.t.t..",
    "..t..t.",
]

TURTLE_A = [
    "....ff.........",
    ".....GGGGGG....",
    "...GGgGGgGGG...",
    ".hhGgGGgGGgGG..",
    "hehGGGGGGGGGGt.",
    ".hh.ff....fff..",
]
TURTLE_B = [
    "...............",
    ".....GGGGGG....",
    "...GGgGGgGGG...",
    ".hhGgGGgGGgGG..",
    "hehGGGGGGGGGGt.",
    "..ff.ff....ff..",
]

CRAB_A = ["C.e.e.C", ".CCCCC.", "CCCCCCC", "l.l.l.l"]
CRAB_B = ["C.e.e.C", ".CCCCC.", "CCCCCCC", ".l.l.l."]

CHEST = [
    ".BBBBBBB.",
    "BBBBBBBBB",
    "ggggYgggg",
    "BBBBgBBBB",
    "BBBBBBBBB",
]
CORAL_BRANCH = [
    "p..p..p",
    "p.p.p.p",
    ".ppp.p.",
    "..pppp.",
    "...p...",
    "...p...",
]
CORAL_FAN = [
    ".o.o.o.",
    "o.ooo.o",
    ".ooooo.",
    "..ooo..",
    "...o...",
]
STARFISH = ["..s..", "sssss", ".sss.", ".s.s."]
ROCK = [".rrr..", "rrRrrr", "rrrrrR"]

FISH_PALETTES = [
    {"b": (255, 205, 0), "d": (230, 140, 0), "t": (255, 150, 0), "e": (20, 20, 20), "s": (255, 255, 255)},
    {"b": (255, 80, 140), "d": (200, 40, 110), "t": (255, 140, 190), "e": (20, 20, 20), "s": (255, 220, 240)},
    {"b": (110, 90, 255), "d": (70, 50, 200), "t": (170, 150, 255), "e": (255, 255, 255), "s": (255, 230, 90)},
    {"b": (40, 220, 130), "d": (20, 150, 90), "t": (140, 255, 190), "e": (20, 20, 20), "s": (230, 255, 230)},
    {"b": (255, 110, 40), "d": (200, 60, 20), "t": (255, 170, 90), "e": (20, 20, 20), "s": (255, 220, 60)},
]
MINNOW_PAL = {"s": (190, 210, 230), "t": (140, 160, 190), "e": (20, 20, 40)}
JELLY_PAL = {"m": (230, 110, 230), "L": (255, 200, 255), "t": (150, 80, 170)}
TURTLE_PAL = {"G": (50, 130, 70), "g": (130, 175, 70), "h": (150, 200, 120),
              "f": (120, 180, 100), "e": (10, 20, 10), "t": (150, 200, 120)}
CRAB_PAL = {"C": (230, 50, 30), "e": (255, 255, 255), "l": (190, 40, 25)}
STATIC_PAL = {
    "B": (120, 70, 30), "g": (230, 180, 40), "Y": (255, 240, 120),
    "p": (255, 110, 150), "o": (255, 140, 50), "s": (255, 170, 40),
    "r": (95, 100, 110), "R": (130, 135, 145),
}


def _flip(art):
    return [row[::-1] for row in art]


def _w(art):
    return max(len(r) for r in art)


class OceanScene:

    def __init__(self, width, height, speed=1.0, fish_count="auto",
                 show_light_rays=True, show_turtle=True, seed=11):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.rays = show_light_rays
        self.turtle = show_turtle
        rnd = random.Random(seed)

        self.floor = self.dh - 4          # top of the sand (design px)

        # --- static background: water gradient + sand + decor
        y = np.linspace(0, 1, self.dh)[:, None]
        top, bot = np.array([10, 70, 125]), np.array([2, 16, 48])
        water = top * (1 - y) + bot * y
        self.base = np.repeat(water[:, None, :], self.dw, axis=1).reshape(self.dh, self.dw, 3)
        self.sand_top = []
        for x in range(self.dw):
            s = self.floor + int(round(math.sin(x * 0.21) * 0.8 + math.sin(x * 0.07 + 1) * 0.6))
            self.sand_top.append(s)
            for yy in range(s, self.dh):
                shade = 1.0 - 0.12 * (yy - s) + rnd.uniform(-0.06, 0.06)
                self.base[yy, x] = np.array([175, 145, 85]) * shade
            if rnd.random() < 0.12 and s + 1 < self.dh:
                self.base[s + 1, x] = (210, 190, 140)          # shell speckle

        # decor laid out by fraction of width; narrow panels get fewer pieces
        decor = [(0.06, ROCK), (0.18, CORAL_BRANCH), (0.47, CHEST),
                 (0.62, STARFISH), (0.80, CORAL_FAN), (0.93, ROCK)]
        if self.dw < 100:
            decor = [(0.10, CORAL_BRANCH), (0.50, CHEST), (0.85, CORAL_FAN)]
        self.static = []
        for fx, art in decor:
            x = int(fx * self.dw) - _w(art) // 2
            yb = self.sand_top[max(0, min(self.dw - 1, x + _w(art) // 2))] + 1
            self.static.append((art, x, yb - len(art)))
            if art is CHEST:
                self.chest_xy = (x + _w(art) // 2, yb - len(art))

        # seaweed strands (x, height, phase, color)
        n_weed = max(3, self.dw // 16)
        self.weeds = []
        for i in range(n_weed):
            x = int((i + 0.5) / n_weed * self.dw + rnd.uniform(-4, 4))
            h = rnd.randint(8, 15)
            col = rnd.choice([(40, 170, 70), (60, 200, 90), (30, 140, 90)])
            self.weeds.append((x, h, rnd.uniform(0, 6.28), col))

        # fish (sprite pair, palette, depth y, speed, direction, offset)
        if fish_count in ("auto", None, ""):
            n_fish = 5 if self.dw >= 100 else 3
        else:
            n_fish = max(1, min(10, int(fish_count)))
        self.fish = []
        for i in range(n_fish):
            pair = (ROUND_A, ROUND_B) if i % 3 == 1 else (FISH_A, FISH_B)
            self.fish.append({
                "pair": pair, "pal": FISH_PALETTES[i % len(FISH_PALETTES)],
                "y": rnd.uniform(3, self.floor - 9), "spd": rnd.uniform(7, 15),
                "dir": rnd.choice([-1, 1]), "off": rnd.uniform(0, 300),
                "bob": rnd.uniform(0, 6.28),
            })
        # a little school of minnows
        self.school = [(rnd.uniform(0, 10), rnd.uniform(-3, 3)) for _ in range(6)]

        # light-ray anchors
        self.ray_anchor = [0.2, 0.5, 0.8]

    # -------------------------------------------------------------- helpers
    def _blit(self, px, art, x0, y0, pal):
        x0, y0 = int(round(x0)), int(round(y0))
        for yy, row in enumerate(art):
            Y = y0 + yy
            if not 0 <= Y < self.dh:
                continue
            for xx, ch in enumerate(row):
                if ch != "." and ch != " ":
                    X = x0 + xx
                    if 0 <= X < self.dw:
                        px[X, Y] = pal[ch]

    def _wrap_x(self, t, spd, direction, off, w):
        span = self.dw + w + 20
        p = (t * spd + off) % span
        return (self.dw + 10 - p) if direction < 0 else (p - w - 10)

    # --------------------------------------------------------------- render
    def render(self, t):
        t *= self.speed
        frame = self.base.copy()

        # shimmering light rays from the surface
        if self.rays:
            ys = np.arange(self.dh)[:, None]
            xs = np.arange(self.dw)[None, :]
            fade = np.clip(1 - ys / max(1, self.floor), 0, 1) * 0.9
            for i, a in enumerate(self.ray_anchor):
                cx = a * self.dw + math.sin(t * 0.15 + i * 2.1) * 10
                x0 = cx + ys * 0.55
                width = 3.0 + 1.2 * math.sin(t * 0.4 + i)
                inten = np.clip(1 - np.abs(xs - x0) / width, 0, 1) * fade
                inten *= 0.55 + 0.25 * math.sin(t * 1.3 + i * 1.7)
                frame += inten[..., None] * np.array([22, 42, 40])

        img = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), "RGB")
        px = img.load()

        # sea turtle glides across every ~45 s, behind everything else
        if self.turtle:
            cyc = 45.0
            ph = (t + 12) % cyc
            span = self.dw + 20
            tx = self.dw + 2 - ph * 5.0
            if tx > -20:
                art = TURTLE_A if int(t * 1.5) % 2 == 0 else TURTLE_B
                ty = self.dh * 0.22 + math.sin(t * 0.6) * 1.5
                self._blit(px, art, tx, ty, TURTLE_PAL)

        # static decor
        for art, x, y in self.static:
            self._blit(px, art, x, y, STATIC_PAL)

        # seaweed sways from the root
        for (x, hgt, ph, col) in self.weeds:
            root = self.sand_top[max(0, min(self.dw - 1, x))]
            for j in range(hgt):
                yy = root - j
                sway = math.sin(t * 1.1 + ph - j * 0.35) * (j / hgt) * 2.6
                X = int(round(x + sway))
                if 0 <= X < self.dw and 0 <= yy < self.dh:
                    c = tuple(int(v * (0.75 + 0.25 * (j % 2))) for v in col)
                    px[X, yy] = c
                    if j % 3 == 1:                                # little leaves
                        L = X + (1 if math.sin(ph + j) > 0 else -1)
                        if 0 <= L < self.dw:
                            px[L, yy] = c

        # jellyfish: pulses, rising faster on each squeeze, sways sideways
        cyc = 1.2
        pulses = t / cyc
        rise = math.floor(pulses) * 2.2 + _ease_pulse(pulses % 1) * 2.2
        span = self.dh + 12
        jy = self.dh + 2 - (rise % span)
        loop = int(rise // span)
        jx = ((0.30 + 0.4 * ((loop * 0.618) % 1)) * self.dw) + math.sin(t * 0.5) * 3
        art = JELLY_SHUT if (pulses % 1) < 0.35 else JELLY_OPEN
        self._blit(px, art, jx, jy, JELLY_PAL)

        # fish
        for f in self.fish:
            a, b = f["pair"]
            art = a if int(t * 4 + f["off"]) % 2 == 0 else b
            w = _w(art)
            x = self._wrap_x(t, f["spd"], f["dir"], f["off"], w)
            y = f["y"] + math.sin(t * 0.9 + f["bob"]) * 1.5
            self._blit(px, art if f["dir"] < 0 else _flip(art), x, y, f["pal"])

        # school of minnows darting together
        sx = self._wrap_x(t, 18, 1, 40, 16)
        sy = self.dh * 0.55 + math.sin(t * 0.7) * 3
        for (dx, dy) in self.school:
            wig = math.sin(t * 3 + dx) * 0.6
            self._blit(px, _flip(MINNOW), sx + dx * 1.6, sy + dy + wig, MINNOW_PAL)

        # crab scuttles across the sand every ~30 s
        cph = (t + 5) % 30.0
        cx = -8 + cph * 7.0
        if cx < self.dw + 2:
            art = CRAB_A if int(t * 6) % 2 == 0 else CRAB_B
            ground = self.sand_top[max(0, min(self.dw - 1, int(cx) + 3))]
            self._blit(px, art, cx, ground - 2, CRAB_PAL)

        # bubbles from the chest and a few from the sand
        sources = [(self.chest_xy[0], self.chest_xy[1], 0.0)] if hasattr(self, "chest_xy") else []
        sources.append((self.dw * 0.25, self.floor, 3.3))
        sources.append((self.dw * 0.72, self.floor, 7.1))
        for (bx, by, so) in sources:
            for n in range(4):
                life = ((t * 0.35 + n * 0.25 + so) % 1.0)
                yy = by - life * (by + 2)
                xx = bx + math.sin(t * 2.5 + n * 1.7 + so) * 1.2
                X, Y = int(round(xx)), int(round(yy))
                if 0 <= X < self.dw and 0 <= Y < self.dh:
                    c = (150, 220, 255) if n % 2 else (210, 245, 255)
                    px[X, Y] = c
                    if n == 0 and life > 0.4 and Y + 1 < self.dh and X + 1 < self.dw:
                        px[X + 1, Y] = (120, 190, 230)          # a bigger bubble

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img


def _ease_pulse(p):
    # quick push during the squeeze, coast the rest of the cycle
    return min(1.0, p / 0.35) ** 0.6 if p < 0.35 else 1.0
