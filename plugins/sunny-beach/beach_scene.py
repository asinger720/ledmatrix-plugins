"""
Sunny Beach - scene renderer.

Pure Pillow + NumPy, no LEDMatrix imports, so it can be previewed anywhere.
The scene is laid out at a 32px-tall "design" scale and multiplied up for
taller panels (64px tall -> 2x) so pixels stay crisp.

Scene: a gradient sky with a pulsing sun, drifting clouds and flapping
gulls; a sparkling ocean with a sailboat on the horizon; waves that roll in,
break, wash up the sand and slide back out; a palm tree and a beach umbrella.
"""

import math
import random

import numpy as np
from PIL import Image, ImageDraw

# ---------------------------------------------------------------- sprites
CLOUD_BIG = [
    ".....WWW..........",
    "...WWWWWWW..WWW...",
    "..WWWWWWWWWWWWWWW.",
    ".WWWWWWWWWWWWWWWWW",
    "WWWWWWWWWWWWWWWWWW",
    ".SSSSSSSSSSSSSSSS.",
]
CLOUD_SMALL = [
    "...WWW....",
    ".WWWWWWWW.",
    "WWWWWWWWWW",
    ".SSSSSSSS.",
]
CLOUD_PUFF = [
    "..WW...",
    ".WWWWW.",
    "SSSSSSS",
]

BIRD_UP = [
    "B...B",
    ".B.B.",
    "..B..",
]
BIRD_MID = [
    ".....",
    "BB.BB",
    "..B..",
]
BIRD_DOWN = [
    ".....",
    ".BBB.",
    "B.B.B",
]
BIRD_FRAMES = [BIRD_UP, BIRD_MID, BIRD_DOWN, BIRD_MID]

BOAT = [
    "..w..",
    "..ww.",
    "..www",
    "..w..",
    "hhhhh",
    ".hhh.",
]

CLOUD_COLORS = {"W": (255, 255, 255), "S": (200, 215, 235)}
BIRD_COLORS = {"B": (55, 60, 75)}
BOAT_COLORS = {"w": (255, 250, 240), "h": (190, 60, 50)}


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _sprite(draw, sprite, x, y, colors):
    for r, row in enumerate(sprite):
        for c, ch in enumerate(row):
            col = colors.get(ch)
            if col is not None:
                draw.point((x + c, y + r), fill=col)


class BeachScene:
    def __init__(self, width, height, speed=1.0, cloud_count=3, bird_count=3,
                 show_palm=True, show_umbrella=True, show_boat=True,
                 umbrella_color=(230, 50, 60), seed=7):
        self.width, self.height = width, height
        self.scale = max(1, height // 32)
        self.dw = -(-width // self.scale)          # design width (ceil)
        self.dh = height // self.scale              # design height
        self.speed = max(0.1, float(speed))
        self.show_palm = show_palm
        self.show_umbrella = show_umbrella
        self.show_boat = show_boat
        self.umbrella_color = tuple(umbrella_color)

        dh, dw = self.dh, self.dw
        self.horizon = round(dh * 0.44)             # sea starts here
        self.shore = round(dh * 0.70)               # resting waterline

        rng = random.Random(seed)
        shapes = [CLOUD_BIG, CLOUD_SMALL, CLOUD_PUFF]
        self.clouds = []
        for i in range(max(0, int(cloud_count))):
            shape = shapes[i % len(shapes)]
            self.clouds.append({
                "shape": shape,
                "x0": rng.uniform(0, dw + 20),
                "y": rng.randint(0, max(0, self.horizon - len(shape) - 3)),
                "v": rng.uniform(0.8, 1.8),
            })

        self.birds = []
        for i in range(max(0, int(bird_count))):
            self.birds.append({
                "x0": rng.uniform(0, dw + 30),
                "y": rng.uniform(2, max(3, self.horizon - 5)),
                "v": rng.uniform(5.0, 8.5),
                "flap": rng.uniform(3.0, 5.0),
                "ph": rng.uniform(0, 6.28),
            })

        # Countdown overlay, set by the plugin: a list of lines, each a list of
        # (text, color) pieces drawn side by side with a space between.
        self.overlay = []

        self._build_static()

    # ------------------------------------------------------------ static
    def _build_static(self):
        dh, dw = self.dh, self.dw
        sky = np.zeros((dh, dw, 3), dtype=np.float32)
        top, low = np.array([40, 120, 235]), np.array([150, 210, 250])
        for y in range(self.horizon):
            t = y / max(1, self.horizon - 1)
            sky[y, :] = top + (low - top) * t
        self.sky = sky

        sand = np.zeros((dh, dw, 3), dtype=np.float32)
        base = np.array([236, 204, 140])
        deep = np.array([214, 178, 112])
        rng = np.random.default_rng(3)
        for y in range(dh):
            t = (y - self.shore) / max(1, dh - self.shore)
            sand[y, :] = base + (deep - base) * max(0.0, min(1.0, t))
        speck = rng.random((dh, dw))
        sand[speck < 0.06] *= 0.85
        sand[speck > 0.96] = np.minimum(255, sand[speck > 0.96] * 1.08)
        self.sand = sand

        xs = np.arange(dw, dtype=np.float32)
        self.xs = xs
        self.sun_x = dw - 11 if dw >= 48 else dw - 7
        self.sun_y = 5

    # ------------------------------------------------------------ waves
    def _wave_state(self, t):
        """Cycle phase p in [0,1): breaker rolls in, washes up, recedes."""
        period = 6.5
        p = (t / period) % 1.0
        if p < 0.55:
            reach = 0.0
        elif p < 0.72:
            reach = math.sin((p - 0.55) / 0.17 * math.pi / 2)
        else:
            reach = math.cos((p - 0.72) / 0.28 * math.pi / 2) ** 1.4
        return p, reach

    # ------------------------------------------------------------ render
    def render(self, t):
        t = t * self.speed
        dh, dw = self.dh, self.dw
        xs = self.xs
        img = np.concatenate([self.sky[: self.horizon],
                              self.sand[self.horizon:]], axis=0).copy()

        # ---- ocean (horizon .. shoreline)
        p, reach = self._wave_state(t)
        wash_max = max(2.0, (dh - self.shore) * 0.45)
        ripple = np.sin(xs * 0.35 + t * 1.7) * 0.6 + np.sin(xs * 0.13 - t * 0.9) * 0.5
        edge = self.shore + reach * wash_max + ripple * (0.4 + 0.6 * reach)
        deep_c = np.array([18, 70, 160], dtype=np.float32)
        shallow_c = np.array([40, 170, 200], dtype=np.float32)
        span = max(1, self.shore - self.horizon)

        for y in range(self.horizon, dh):
            in_sea = y < edge
            if not in_sea.any():
                continue
            d = min(1.0, (y - self.horizon) / span)
            row = deep_c + (shallow_c - deep_c) * d
            # thin water over sand once it washes past the resting line
            over = y >= self.shore
            col = np.tile(row, (dw, 1))
            if over:
                col = img[y] * 0.45 + np.array([90, 200, 215]) * 0.55
            # rolling swell highlights
            sw = np.sin(xs * 0.45 - t * 2.2 + y * 1.3) + np.sin(xs * 0.21 + t * 1.1 - y)
            col = np.where((sw > 1.35)[:, None], np.minimum(255, col + 45), col)
            img[y] = np.where(in_sea[:, None], col, img[y])

        # sun glint on the water under the sun
        rng = random.Random(int(t * 8))
        for _ in range(max(3, dw // 16)):
            gx = int(self.sun_x + rng.gauss(0, 3))
            gy = rng.randint(self.horizon + 1, max(self.horizon + 1, self.shore - 2))
            if 0 <= gx < dw and gy < dh and gy < edge[gx]:
                img[gy, gx] = (255, 250, 210)

        # breaker crest travelling to shore
        if p < 0.6:
            q = min(1.0, p / 0.55)
            by = int(self.horizon + 2 + q * (self.shore - self.horizon - 2))
            crest = np.sin(xs * 0.5 + t * 1.5) > (-0.2 - 0.8 * q)
            for yy in (by, by - 1):
                if self.horizon < yy < dh:
                    strength = 0.5 + 0.5 * q if yy == by else 0.35 * q
                    white = img[yy] + (255 - img[yy]) * strength
                    img[yy] = np.where(crest[:, None], white, img[yy])

        # foam line along the waterline + wet sand behind it
        ei = np.clip(np.floor(edge).astype(int), 0, dh - 1)
        peak = self.shore + wash_max + 0.5
        for x in range(dw):
            y = ei[x]
            if y >= self.shore - 1:
                img[y, x] = (250, 252, 255)
                if y - 1 >= self.horizon and (x + int(t * 6)) % 3:
                    img[y - 1, x] = img[y - 1, x] * 0.4 + 255 * 0.6
            for wy in range(y + 1, min(dh, int(peak) + 1)):
                img[wy, x] = img[wy, x] * 0.82

        # ---- sun
        frame = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
        draw = ImageDraw.Draw(frame)
        sx, sy = self.sun_x, self.sun_y
        pulse = 0.5 + 0.5 * math.sin(t * 2.0)
        ray_len = 2 + pulse * 1.5
        rot = t * 0.4
        for k in range(8):
            a = rot + k * math.pi / 4
            for r in np.arange(5.5, 5.5 + ray_len, 0.8):
                draw.point((round(sx + math.cos(a) * r), round(sy + math.sin(a) * r)),
                           fill=(255, 220, 80))
        draw.ellipse((sx - 4, sy - 4, sx + 4, sy + 4), fill=(255, 205, 40))
        draw.ellipse((sx - 2, sy - 3, sx + 2, sy + 1), fill=(255, 240, 140))

        # ---- sailboat on the horizon
        if self.show_boat:
            bx = int((t * 1.2) % (dw + 12)) - 6
            bob = 1 if math.sin(t * 2.4) > 0.6 else 0
            _sprite(draw, BOAT, bx, self.horizon - 4 + bob, BOAT_COLORS)

        # ---- clouds (drift left, wrap)
        for c in self.clouds:
            w = len(c["shape"][0])
            x = (c["x0"] - t * c["v"]) % (dw + w + 4) - w
            _sprite(draw, c["shape"], int(x), c["y"], CLOUD_COLORS)

        # ---- birds (fly right, flap, bob)
        for b in self.birds:
            x = (b["x0"] + t * b["v"]) % (dw + 20) - 10
            y = b["y"] + math.sin(t * 1.3 + b["ph"]) * 1.5
            fr = BIRD_FRAMES[int(t * b["flap"] + b["ph"]) % 4]
            _sprite(draw, fr, int(x), int(round(y)), BIRD_COLORS)

        # ---- umbrella
        if self.show_umbrella and dw >= 40:
            self._umbrella(draw)

        # ---- palm tree
        if self.show_palm:
            self._palm(draw, t)

        # ---- countdown text in the sky
        if self.overlay:
            from countdown import draw_text, text_width
            y = 2 if len(self.overlay) == 1 else 1
            space = 3
            for line in self.overlay:
                total = sum(text_width(tx) for tx, _ in line) + space * (len(line) - 1)
                x = (dw - total) // 2
                for tx, color in line:
                    draw_text(frame, tx, x, y, color)
                    x += text_width(tx) + space
                y += 7

        if self.scale > 1 or frame.size != (self.width, self.height):
            frame = frame.resize((self.dw * self.scale, self.dh * self.scale), Image.NEAREST)
            if frame.size != (self.width, self.height):
                out = Image.new("RGB", (self.width, self.height), (236, 204, 140))
                out.paste(frame.crop((0, 0, self.width, min(self.height, frame.height))), (0, 0))
                frame = out
        return frame

    def _umbrella(self, draw):
        dh, dw = self.dh, self.dw
        ux = int(dw * 0.62)
        base = dh - 2
        top = max(self.shore - 1, self.horizon + 1)
        # pole
        draw.line((ux, top + 2, ux + 1, base), fill=(235, 235, 235))
        # canopy: dome with alternating stripes
        stripe_b = (255, 255, 255)
        r = 6
        for dx in range(-r, r + 1):
            h = int(round(math.sqrt(max(0, r * r - dx * dx)) * 0.5))
            col = self.umbrella_color if ((dx + r) // 3) % 2 == 0 else stripe_b
            for yy in range(top + 2 - h, top + 3):
                draw.point((ux + dx, yy), fill=col)
        # towel
        tw = 8
        draw.rectangle((ux - 11, base - 1, ux - 11 + tw, base), fill=(60, 130, 220))
        draw.line((ux - 11, base - 1, ux - 11 + tw, base - 1), fill=(250, 220, 60))

    def _palm(self, draw, t):
        dh = self.dh
        base_x, base_y = 4, dh - 1
        top_y = 4
        sway = math.sin(t * 0.9) * 1.2
        trunk = (140, 95, 50)
        trunk_dk = (110, 72, 38)
        pts = []
        n = base_y - top_y
        for i in range(n + 1):
            f = i / n
            x = base_x + 5 * f * f + sway * f * f
            y = base_y - i
            pts.append((x, y))
            col = trunk_dk if i % 3 == 0 else trunk
            draw.point((round(x), y), fill=col)
            draw.point((round(x) + 1, y), fill=col if i % 3 else trunk)
        tx, ty = round(pts[-1][0]) + 1, top_y
        # fronds
        green, green_dk = (40, 170, 70), (25, 120, 50)
        flutter = math.sin(t * 2.3) * 0.12
        for k, (ang, ln) in enumerate([(-2.7, 8), (-2.1, 7), (-0.9, 7), (-0.35, 8),
                                       (2.5, 6), (0.6, 6), (-1.55, 5)]):
            a = ang + flutter * (1 if k % 2 else -1) + sway * 0.05
            for s in range(1, ln + 1):
                droop = (s / ln) ** 2 * 2.5
                fx = tx + math.cos(a) * s
                fy = ty + math.sin(a) * s * 0.7 + droop
                draw.point((round(fx), round(fy)), fill=green if s % 2 else green_dk)
                if s > 2 and s < ln:
                    draw.point((round(fx), round(fy) + 1), fill=green_dk)
        # coconuts
        draw.point((tx - 1, ty + 2), fill=(100, 65, 30))
        draw.point((tx + 1, ty + 2), fill=(100, 65, 30))
