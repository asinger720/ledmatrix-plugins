"""
Astronaut Float - scene renderer.

Pure PIL drawing with no LEDMatrix imports, so it can be previewed anywhere.
The scene is drawn at a 32px-tall "design" scale and multiplied up for taller
panels (64px tall -> 2x), so pixels stay crisp on any size.
"""

import math
import random
from PIL import Image, ImageDraw

# ---------------------------------------------------------------- sprites
# Legend: . transparent  W suit  S suit shade  H helmet rim  V visor
#         R visor glint  A accent  P pack  K pack shade  L light
ASTRO_A = [
    "....HHHHH.....",
    "...HWWWWWH....",
    "..HWVVVVVWH...",
    "..HVVRRVVVWH..",
    ".PHVVVRVVVWH..",
    ".PHWVVVVVWWH..",
    ".PKHWWWWWWH...",
    ".PK.SWAWWS.SW.",
    ".PKSWWLWWWSWW.",
    ".PKWWWWWWWW...",
    "..K.SWWWWS....",
    "....SWWSWW....",
    "....SWW.SWW...",
    "....SW...SW...",
    "...SSA...AS...",
]

ASTRO_B = [  # arms drift down
    "....HHHHH.....",
    "...HWWWWWH....",
    "..HWVVVVVWH...",
    "..HVVRRVVVWH..",
    ".PHVVVRVVVWH..",
    ".PHWVVVVVWWH..",
    ".PKHWWWWWWH...",
    ".PK.SWAWWS....",
    ".PKSWWLWWWS...",
    ".PKWWWWWWWWS..",
    "..K.SWWWWS.WW.",
    "....SWWSWW....",
    "....SWW.SWW...",
    "....SW...SW...",
    "...SSA...AS...",
]

PLANET_RINGED = [
    "......PPPP......",
    "....PPPPPPPP....",
    "...PPpPPPPPPP...",
    "RR.PPPPPPPpPP.RR",
    ".RRRRPPPPPPRRRR.",
    "...RRRRRRRRRR...",
    "...PPPPPPPPPP...",
    "....PPPPpPPP....",
    "......PPPP......",
]

MOON = [
    "..mmmm..",
    ".mmmcmm.",
    "mmcmmmmm",
    "mmmmmcmm",
    "mmmmmmmm",
    ".mcmmmm.",
    "..mmmm..",
]


def _clamp(v):
    return max(0, min(255, int(v)))


def _scale(c, f):
    return tuple(_clamp(x * f) for x in c)


class AstronautScene:
    """Deterministic, time-driven scene. Call render(t) with seconds elapsed."""

    def __init__(self, width, height, speed=1.0, accent=(255, 140, 20),
                 star_density=1.0, show_planets=True, seed=7):
        self.w = width
        self.h = height
        self.k = max(1, height // 32)            # pixel scale for tall panels
        self.dw = math.ceil(width / self.k)      # design-space width
        self.dh = math.ceil(height / self.k)     # design-space height
        self.speed = max(0.1, float(speed))
        self.accent = tuple(accent)
        self.show_planets = show_planets
        rnd = random.Random(seed)

        self.palette = {
            "W": (235, 235, 245), "S": (130, 135, 160), "H": (175, 180, 200),
            "V": (15, 25, 70), "R": (110, 200, 255), "A": self.accent,
            "P": (190, 195, 210), "K": (110, 115, 135), "L": (60, 255, 120),
        }

        # Three parallax star layers: (speed px/s, brightness, count)
        area = self.dw * self.dh
        base = max(6, int(area / 90 * star_density))
        layers = [(2.0, 0.35, base), (5.0, 0.65, base // 2), (11.0, 1.0, max(3, base // 4))]
        self.stars = []
        for spd, bright, count in layers:
            for _ in range(count):
                tint = rnd.choice([(255, 255, 255), (200, 220, 255), (255, 240, 200)])
                self.stars.append({
                    "x": rnd.uniform(0, self.dw), "y": rnd.randrange(0, self.dh),
                    "spd": spd, "b": bright, "tint": tint,
                    "tw": rnd.uniform(0.5, 2.5), "ph": rnd.uniform(0, 6.28),
                })

        # Background bodies drift slowly across, looping with a long gap.
        self.bodies = [
            {"art": PLANET_RINGED, "spd": 1.2, "y": 2, "off": 0.0,
             "pal": {"P": (200, 90, 160), "p": (150, 60, 130), "R": (240, 200, 110)}},
            {"art": MOON, "spd": 0.7, "y": self.dh - 9, "off": 0.55,
             "pal": {"m": (120, 125, 140), "c": (80, 85, 100)}},
        ]

    # ------------------------------------------------------------ helpers
    def _blit(self, img, art, pal, x0, y0):
        px = img.load()
        for y, row in enumerate(art):
            for x, ch in enumerate(row):
                if ch == ".":
                    continue
                X, Y = int(x0) + x, int(y0) + y
                if 0 <= X < self.dw and 0 <= Y < self.dh:
                    px[X, Y] = pal[ch]

    # ------------------------------------------------------------- render
    def render(self, t):
        t *= self.speed
        img = Image.new("RGB", (self.dw, self.dh), (0, 0, 4))
        px = img.load()

        # faint nebula glow drifting behind everything
        cx = (self.dw * 0.75 - t * 0.8) % (self.dw + 40) - 20
        for y in range(self.dh):
            for x in range(self.dw):
                d = ((x - cx) ** 2) / 900 + ((y - self.dh * 0.6) ** 2) / 120
                if d < 1:
                    g = (1 - d) * 0.55
                    px[x, y] = (_clamp(18 * g), _clamp(4 * g), _clamp(34 * g))

        # stars
        for s in self.stars:
            x = (s["x"] - t * s["spd"]) % self.dw
            tw = 0.6 + 0.4 * math.sin(t * s["tw"] + s["ph"])
            c = _scale(s["tint"], s["b"] * tw)
            X = int(x)
            px[X, s["y"]] = c
            if s["spd"] > 10:  # fast stars leave a short streak
                px[(X + 1) % self.dw, s["y"]] = _scale(c, 0.35)

        # planets
        if self.show_planets:
            for b in self.bodies:
                span = self.dw + 60
                bw = len(b["art"][0])
                x = self.dw - ((t * b["spd"] + b["off"] * span) % span)
                if -bw < x < self.dw:
                    self._blit(img, b["art"], b["pal"], x, b["y"])

        # shooting star every ~9 s
        cyc = t % 9.0
        if cyc < 0.8:
            p = cyc / 0.8
            sx = self.dw * (0.95 - p * 0.7)
            sy = 2 + p * (self.dh * 0.35)
            for i in range(6):
                X, Y = int(sx + i), int(sy - i * 0.4)
                if 0 <= X < self.dw and 0 <= Y < self.dh:
                    px[X, Y] = _scale((255, 255, 230), (1 - i / 6) * (1 - p * 0.5))

        # astronaut: gentle bob + sway, slow arm wave
        art = ASTRO_A if math.sin(t * 1.3) > 0 else ASTRO_B
        aw, ah = len(art[0]), len(art)
        ax = self.dw * 0.38 - aw / 2 + math.sin(t * 0.45) * 3
        ay = (self.dh - ah) / 2 + math.sin(t * 0.9) * 2.2
        # jetpack puffs drifting off behind
        for i in range(5):
            age = ((t * 2.0) + i * 0.2) % 1.0
            X = int(ax + 1 - age * 7)
            Y = int(ay + 10 + math.sin(i * 2.1 + t) * 1.2 + age * 2)
            if 0 <= X < self.dw and 0 <= Y < self.dh:
                px[X, Y] = _scale((180, 200, 255), (1 - age) * 0.8)
        self._blit(img, art, self.palette, ax, ay)

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        if img.size != (self.w, self.h):
            img = img.crop((0, 0, self.w, self.h))
        return img
