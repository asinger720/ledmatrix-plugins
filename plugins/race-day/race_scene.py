"""Race Day: a pixel-art car race seen from behind your car.

Start lights, a curving three-lap race through traffic, and the chequered flag.
The road is ray-cast per pixel with numpy; cars and scenery are projected onto
it. Everything is a function of the race clock, so nothing builds up over time.
"""

import math
import random

import numpy as np
from PIL import Image, ImageDraw

from race_font import draw_text, text_width

CAM_H = 2.2        # camera height, metres
CAR_Z = 7.6        # your car's distance from the camera
CAR_W = 2.4
ROAD = 6.6         # half width of the road
KERB = 0.9
VMAX = 58.0        # metres per second
GO = 2.8           # lights go out
RUN = 27.0         # seconds from lights out to the flag
OUTRO = 5.0
RACE_LEN = GO + RUN + OUTRO
LAPS = 3
FAR = 230.0
BEND = 1.8       # how sharp the corners are

CAR = [
    "..WWWWWWWWWWWWWWW..",
    "..WDDDDDDDDDDDDDW..",
    "..W....HHHHH....W..",
    ".......HVVVH.......",
    "KKKK..BBBBBBB..KKKK",
    "KGGK.BBBBBBBBB.KGGK",
    "KGGKSBBWWWWWBBSKGGK",
    "KGGKSBBWRRRWBBSKGGK",
    "KGGK.DBBBBBBBD.KGGK",
    "KKKK..DDDDDDD..KKKK",
]

# body, wing, helmet
COLORS = {
    "red": ((235, 30, 35), (255, 255, 255), (255, 215, 40)),
    "blue": ((30, 90, 255), (255, 140, 20), (255, 255, 255)),
    "orange": ((255, 120, 10), (30, 110, 255), (255, 255, 255)),
    "green": ((20, 190, 70), (255, 230, 60), (255, 255, 255)),
    "yellow": ((255, 205, 20), (30, 30, 40), (230, 40, 40)),
    "purple": ((160, 50, 240), (60, 240, 220), (255, 255, 255)),
    "white": ((235, 235, 245), (230, 30, 40), (30, 90, 255)),
}

THEMES = {
    "day": dict(top=(40, 120, 225), low=(150, 210, 250), haze=(140, 195, 215),
                g1=(38, 140, 45), g2=(30, 118, 38), road=(82, 84, 96), hill=(50, 120, 85)),
    "sunset": dict(top=(70, 25, 110), low=(255, 135, 50), haze=(215, 110, 80),
                   g1=(196, 140, 70), g2=(176, 122, 58), road=(84, 70, 88), hill=(120, 45, 95)),
    "night": dict(top=(4, 5, 24), low=(30, 22, 70), haze=(24, 20, 52),
                  g1=(10, 40, 34), g2=(8, 31, 28), road=(46, 47, 64), hill=(16, 16, 40)),
}
ORDER = ["day", "sunset", "night"]

GOLD, WHITE = (255, 210, 40), (255, 255, 255)
RED, GREEN = (255, 30, 30), (40, 255, 80)


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _mix(a, b, k):
    return tuple(int(p + (q - p) * k) for p, q in zip(a, b))


def _distance(tau):
    """Metres covered tau seconds after lights out."""
    if tau <= 0:
        return 0.0
    return VMAX * (tau - 1.5 * (1 - math.exp(-tau / 1.5)))


FINISH = _distance(RUN)
LAP = FINISH / LAPS
LINE = 9.0         # start line, metres ahead of your car on the grid


class RaceScene:

    def __init__(self, width, height, speed=1.0, show_hud=True,
                 car_color="red", scenery="auto", seed=None):
        self.w, self.h = width, height
        self.s = height / 32.0
        self.speed = max(0.1, float(speed))
        self.show_hud = show_hud
        self.car_color = car_color if car_color in COLORS else "red"
        self.scenery = scenery if scenery in THEMES else "auto"
        self.seed = random.randrange(1 << 30) if seed is None else seed
        self.f = 60.0 * self.s
        self.cx = width / 2.0
        self.yh = int(round(11 * self.s))
        self._race = None
        self._sprites = {}

        # ground sample grid, 2x2 per LED so distant edges stay smooth
        ys = (np.arange((height - self.yh) * 2, dtype=np.float32) + 0.5) / 2
        self.z = (self.f * CAM_H / ys)[:, None]
        xs = (np.arange(width * 2, dtype=np.float32) + 0.5) / 2
        self.px = (xs[None, :] - self.cx) / self.f * self.z
        self.fog = np.clip((self.z - 35) / 170, 0, 0.85)[..., None]
        self.detail = np.clip(1.3 - self.z / 70, 0, 1)

    # ------------------------------------------------------------ planning
    def _plan(self, n):
        """Everything random about race n."""
        rnd = random.Random(self.seed * 1009 + n)
        theme = self.scenery if self.scenery != "auto" else ORDER[(self.seed + n) % 3]
        place = rnd.choices([1, 2, 3], [60, 25, 15])[0]
        passes = rnd.choice([5, 6])
        names = [c for c in COLORS if c != self.car_color]
        rnd.shuffle(names)
        side = rnd.choice([-1, 1])
        rivals, keys = [], []
        span = (RUN - 5.5) / passes
        for i in range(passes):
            at = 4.0 + span * (i + rnd.uniform(0.25, 0.75))
            lane = side * 3.3
            rivals.append(dict(color=names[i % len(names)], x=lane, grid=9.0 * (i + 1), at=at, back=None))
            keys.append((at, -side * rnd.uniform(2.2, 3.4)))
            side = -side if rnd.random() < 0.8 else side
        for i in range(place - 1):          # the ones you never catch
            rivals.append(dict(color=names[(passes + i) % len(names)], x=side * 3.0 * (-1) ** i,
                               grid=9.0 * (passes + i + 1), at=RUN + 1.0 + 1.1 * i, back=None))
        # sometimes the last car you passed fights back
        if rnd.random() < 0.6:
            r = rivals[passes - 2]
            gap = keys[passes - 1][0] - r["at"]
            if gap > 3.2:
                r["back"] = (r["at"] + gap * 0.3, r["at"] + gap * 0.62)
                keys.insert(passes - 1, (r["back"][1], keys[passes - 2][1]))
        keys = [(0.8, -rivals[0]["x"])] + keys + [(RUN + 1, 0.0)]
        # track shape: lateral position of the centre line as a sum of sines
        waves = [(rnd.uniform(30, 40), rnd.uniform(74, 92), rnd.uniform(0, 6.28)),
                 (rnd.uniform(5, 8), rnd.uniform(40, 50), rnd.uniform(0, 6.28))]
        race = dict(n=n, theme=theme, place=place, rivals=rivals, keys=keys, waves=waves)
        race["sky"] = self._make_sky(theme, rnd)
        race["props"] = self._make_props(theme, rnd)
        return race

    def _make_props(self, theme, rnd):
        kinds = {"day": ["tree", "tree", "pine", "board"],
                 "sunset": ["palm", "palm", "palm", "board"],
                 "night": ["lamp"]}[theme]
        props = []
        s, side = 25.0, 1
        while s < FINISH + 600:
            near = min(abs(s - LINE), abs(s - LINE - FINISH)) < 55
            kind = "stand" if near else rnd.choice(kinds)
            step = 11 if near else (17 if kind == "lamp" else rnd.uniform(9, 17))
            x = 9.0 if kind == "lamp" else (11.0 if kind == "stand" else rnd.uniform(10.5, 17))
            props.append((s, side * x, kind, rnd.randrange(1 << 16)))
            if not near and theme == "night" and rnd.random() < 0.25:
                props.append((s + 6, -side * 12, "board", rnd.randrange(1 << 16)))
            side = -side
            s += step
        return props

    def _make_sky(self, theme, rnd):
        """A wide backdrop that slides sideways as the track turns."""
        th, s = THEMES[theme], self.s
        W, H = self.w * 3, self.yh
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img)
        for y in range(H):
            d.line([(0, y), (W, y)], fill=_mix(th["top"], th["low"], (y / max(1, H - 1)) ** 1.3))
        mid = W // 2
        if theme == "day":
            for _ in range(12):
                x, y = rnd.uniform(0, W), rnd.uniform(1, 5) * s
                for dx, r in ((-3, 1.2), (0, 1.9), (3, 1.3)):
                    d.ellipse([x + (dx - r * 1.6) * s, y - r * s * .8, x + (dx + r * 1.6) * s, y + r * s * .8],
                              fill=(245, 250, 255))
        elif theme == "sunset":
            r = 6 * s
            d.ellipse([mid - r, H - r * 1.35, mid + r, H + r * .65], fill=(255, 225, 90))
        else:
            for _ in range(W // 6):
                v = rnd.randrange(70, 200)
                img.putpixel((rnd.randrange(W), rnd.randrange(max(1, H - 2))), (v, v, min(255, v + 30)))
        if theme == "night":
            x = 0
            while x < W:
                bw, bh = int(rnd.randint(4, 8) * s), int(rnd.randint(2, 7) * s)
                d.rectangle([x, H - bh, x + bw - 1, H], fill=rnd.choice([(18, 18, 46), (26, 22, 58), (14, 20, 44)]))
                lit = rnd.choice([(255, 200, 90), (120, 200, 255), (255, 130, 200)])
                u = max(1, int(s))
                for wy in range(H - bh + u, H - u + 1, 2 * u):
                    for wx in range(x + u, x + bw - u, 2 * u):
                        if rnd.random() < 0.45:
                            d.rectangle([wx, wy, wx + u - 1, wy + u - 1], fill=_mix(lit, (18, 18, 46), 0.35))
                x += bw + rnd.choice([0, 0, int(2 * s)])
        else:
            a, b = rnd.uniform(0, 6), rnd.uniform(0, 6)
            for x in range(W):
                # whole periods across the image so it tiles
                k = 2 * math.pi * x / W
                top = (2.2 + 1.4 * math.sin(5 * k + a) + 0.8 * math.sin(13 * k + b)) * s
                if top > 0:
                    d.line([(x, H - top), (x, H)], fill=th["hill"])
        return img

    # ------------------------------------------------------------ geometry
    def _bend(self, waves, s, z):
        """Centre-line offset z metres ahead, seen by a camera at s facing along the road."""
        out = 0.0
        for a, l, p in waves:
            out = out + a * (np.sin((s + z) / l + p) - math.sin(s / l + p) - z / l * math.cos(s / l + p))
        return out * BEND

    @staticmethod
    def _heading(waves, s):
        return sum(a / l * math.cos(s / l + p) for a, l, p in waves) * BEND

    @staticmethod
    def _curve(waves, s):
        return sum(-a / (l * l) * math.sin(s / l + p) for a, l, p in waves) * BEND

    @staticmethod
    def _gap(r, tau):
        """How far ahead of you a rival is (negative once passed)."""
        if tau <= 0:
            return r["grid"]
        d = min(r["grid"] + 9.0 * tau ** 1.6, 15.0 * (r["at"] - tau))
        if r["back"]:
            up, down = r["back"]
            if tau > r["at"] + 0.5:
                d = max(d, min(13.0 * (tau - up), 15.0 * (down - tau)))
        return d

    @staticmethod
    def _my_x(keys, tau):
        """Your lane: held through each pass, eased in between."""
        hold = 0.45
        if tau <= keys[0][0] + hold:
            return keys[0][1]
        for (t0, x0), (t1, x1) in zip(keys, keys[1:]):
            if tau <= t1 + hold:
                a, b = t0 + hold, t1 - hold
                a = max(a, b - 1.6)          # don't drift over too early
                return x0 + (x1 - x0) * _ease((tau - a) / max(0.3, b - a))
        return keys[-1][1]

    # ------------------------------------------------------------- drawing
    def _car_sprite(self, name, size, brake=False):
        key = (name, size, brake)
        if key not in self._sprites:
            if len(self._sprites) > 300:
                self._sprites.clear()
            body, wing, helmet = COLORS[name]
            pal = {"B": body, "D": _mix(body, (0, 0, 0), 0.55), "W": wing, "H": helmet, "V": (25, 30, 50),
                   "K": (14, 14, 20), "G": (52, 52, 64), "S": (150, 150, 165),
                   "R": (255, 40, 40) if brake else (190, 0, 0)}
            im = Image.new("RGBA", (len(CAR[0]), len(CAR)))
            for y, row in enumerate(CAR):
                for x, c in enumerate(row):
                    if c != ".":
                        im.putpixel((x, y), pal[c] + (255,))
            if size != im.size:
                up = size[0] >= im.width
                im = im.resize(size, Image.NEAREST if up else Image.BOX)
            self._sprites[key] = im
        return self._sprites[key]

    def _ground(self, race, s, camx, night):
        th = THEMES[race["theme"]]
        lat = self.px + camx - self._bend(race["waves"], s, self.z)
        along = s + self.z
        ax = np.abs(lat)
        band = (np.floor(along / 9) % 2)[..., None]
        g1, g2 = np.array(th["g1"], np.float32), np.array(th["g2"], np.float32)
        det = self.detail[..., None]
        half = (g1 + g2) / 2
        img = np.broadcast_to(half + (g1 - half) * (band * 2 - 1) * det, lat.shape + (3,)).copy()
        road = np.array(th["road"], np.float32)
        img[ax < ROAD] = road
        kerb = (ax >= ROAD) & (ax < ROAD + KERB)
        red = np.broadcast_to(np.floor(along / 3.5) % 2 == 0, lat.shape)
        img[kerb & red] = (225, 35, 35)
        img[kerb & ~red] = (240, 240, 240)
        dash = np.broadcast_to(along % 12 < 5, lat.shape)
        img[(np.abs(ax - ROAD / 3) < 0.13) & dash] = (225, 225, 225)
        # start/finish line, chequered
        for k in range(LAPS + 1):
            rel = along - (LINE + k * LAP)
            on = np.broadcast_to((rel > 0) & (rel < 2.4), lat.shape) & (ax < ROAD)
            if on.any():
                chk = (np.floor(rel / 1.2) + np.floor(lat / 0.9)) % 2 == 0
                img[on & chk] = (245, 245, 245)
                img[on & ~chk] = (20, 20, 25)
        if night:   # headlights
            beam = np.exp(-((lat - self._me) / (1.6 + self.z * 0.09)) ** 2) * np.exp(-self.z / 32)
            img *= (0.8 + 1.1 * beam)[..., None]
        img += (np.array(th["haze"], np.float32) - img) * self.fog
        h, w = img.shape[0] // 2, img.shape[1] // 2
        img = img.reshape(h, 2, w, 2, 3).mean(axis=(1, 3))
        return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))

    def _prop(self, d, kind, seed, x, y, k, th, side):
        """k = LEDs per metre at that distance."""
        fog = max(0.0, min(0.8, (self.f / k - 45) / 170))

        def c(col):
            return _mix(col, th["haze"], fog)
        if kind in ("tree", "pine", "palm"):
            hgt = 5.0 + seed % 3
            tw = max(0.5, 0.22 * k)
            d.rectangle([x - tw, y - hgt * k * .6, x + tw, y], fill=c((105, 68, 35)))
            if kind == "tree":
                r = 2.0 * k
                d.ellipse([x - r, y - hgt * k, x + r, y - hgt * k * .35], fill=c((28, 105, 40)))
                d.ellipse([x - r * .7, y - hgt * k * .97, x + r * .3, y - hgt * k * .6], fill=c((70, 165, 60)))
            elif kind == "pine":
                for a, b, r in ((1.0, .55, 1.2), (.75, .2, 1.8)):
                    d.polygon([(x, y - hgt * k * a), (x - r * k, y - hgt * k * b), (x + r * k, y - hgt * k * b)],
                              fill=c((18, 92, 58)))
            else:
                top = y - hgt * k * 1.05
                d.rectangle([x - tw, top, x + tw, y], fill=c((110, 62, 50)))
                for dx, dy in ((-2.3, .9), (-1.9, -.5), (0, -1.0), (1.9, -.5), (2.3, .9)):
                    d.line([(x, top), (x + dx * k, top + dy * k)], fill=c((30, 120, 70)),
                           width=max(1, int(.5 * k)))
        elif kind == "board":
            col = [(240, 60, 60), (40, 130, 250), (250, 190, 30), (40, 200, 120)][seed % 4]
            hw = 2.4 * k
            d.rectangle([x - hw, y - 3.6 * k, x + hw, y - 1.3 * k], fill=c(col))
            d.rectangle([x - hw * .7, y - 2.8 * k, x + hw * .7, y - 2.2 * k], fill=c(WHITE))
            for q in (-.7, .7):
                d.line([(x + hw * q, y - 1.3 * k), (x + hw * q, y)], fill=c((90, 90, 100)))
        elif kind == "lamp":
            top = y - 6.0 * k
            d.line([(x, y), (x, top), (x - side * 1.8 * k, top)], fill=c((90, 95, 120)), width=max(1, int(.2 * k)))
            r = max(0.5, .35 * k)
            lx = x - side * 1.8 * k
            d.rectangle([lx - r, top, lx + r, top + r], fill=_mix((255, 225, 150), th["haze"], fog * .5))
        elif kind == "stand":
            x0, x1 = sorted((x, x + side * 12 * k))
            d.rectangle([x0, y - 4.5 * k, x1, y], fill=c((70, 74, 100)))
            d.rectangle([x0, y - 5.6 * k, x1, y - 5.0 * k], fill=c((225, 50, 50)))
            if k > 0.8:
                rnd = random.Random(seed)
                step = max(1.0, .8 * k)
                cy = y - 4.2 * k
                while cy < y - 1.0 * k:
                    cxx = x0 + step * .4
                    while cxx < x1:
                        col = rnd.choice([(250, 90, 90), (250, 220, 80), (90, 170, 255), (240, 240, 240)])
                        if -2 < cxx < self.w + 2 and -2 < cy < self.h:
                            d.rectangle([cxx, cy, cxx + step * .4, cy + step * .4], fill=c(col))
                        cxx += step
                    cy += step

    def _gantry(self, d, x, y, k, th):
        hw, top, bot = (ROAD + 1.6) * k, y - 7.0 * k, y - 5.0 * k
        fog = max(0.0, min(0.8, (self.f / k - 60) / 170))
        for q in (-1, 1):
            d.line([(x + q * hw, top), (x + q * hw, y)], fill=_mix((170, 170, 185), th["haze"], fog),
                   width=max(1, int(.4 * k)))
        n = 16
        cell = 2 * hw / n
        for i in range(n):
            for j in range(2):
                col = (245, 245, 245) if (i + j) % 2 else (15, 15, 20)
                d.rectangle([x - hw + i * cell, top + j * (bot - top) / 2,
                             x - hw + (i + 1) * cell, top + (j + 1) * (bot - top) / 2],
                            fill=_mix(col, th["haze"], fog))

    def _lights(self, d, t):
        """Start lights: three reds one by one, then green."""
        if t > GO + 0.9:
            return
        s = self.s
        green = t >= GO
        lit = 3 if green else sum(t > a for a in (0.7, 1.3, 1.9))
        w, h = 25 * s, 8 * s
        x0, y0 = self.cx - w / 2, 1 * s
        if t > GO + 0.5:
            y0 -= (t - GO - 0.5) / 0.4 * (h + 2 * s)
        d.rectangle([x0, y0, x0 + w - 1, y0 + h - 1], fill=(12, 12, 18), outline=(95, 95, 115))
        for i in range(3):
            cx, r = x0 + (4.0 + 8.0 * i) * s + s * .5, 2.0 * s
            col = (GREEN if green else RED) if i < lit else (48, 14, 16)
            d.ellipse([cx - r, y0 + h / 2 - r - .5, cx + r, y0 + h / 2 + r - .5], fill=col)

    def render(self, t):
        t = t * self.speed
        n = int(t // RACE_LEN)
        if self._race is None or self._race["n"] != n:
            self._race = self._plan(n)
        race = self._race
        t -= n * RACE_LEN
        tau = t - GO
        th = THEMES[race["theme"]]
        night = race["theme"] == "night"
        S = self.s

        # after the flag you ease off
        if tau > RUN:
            e = tau - RUN
            dist = FINISH + VMAX * (e - e * e / (2 * OUTRO) * 0.6)
        else:
            dist = _distance(tau)
        s = dist - CAR_Z                          # camera position along the track
        me = self._me = self._my_x(race["keys"], tau)
        curve = self._curve(race["waves"], dist)
        v = 0 if tau <= 0 else 1 - math.exp(-tau / 1.5)
        camx = me * 0.72

        img = Image.new("RGB", (self.w, self.h))
        sky = race["sky"]
        off = int(self._heading(race["waves"], s) * self.f * 1.2 + sky.width / 2 - self.w / 2) % sky.width
        img.paste(sky, (-off, 0))
        if off + self.w > sky.width:
            img.paste(sky, (sky.width - off, 0))
        img.paste(self._ground(race, s, camx, night), (0, self.yh))
        d = ImageDraw.Draw(img)

        def project(x, z):
            k = self.f / z
            X = self.cx + (x + float(self._bend(race["waves"], s, z)) - camx) * k
            return X, self.yh + CAM_H * k, k

        # ---- everything standing on the track, far to near
        items = []
        for ps, px, kind, seed in race["props"]:
            z = ps - s
            if 3.0 < z < FAR:
                items.append((z, 0, (kind, px, seed)))
        for k in range(LAPS + 1):
            z = LINE + k * LAP - s
            if 3.0 < z < FAR:
                items.append((z, 1, None))
        ahead = 0
        for r in race["rivals"]:
            g = self._gap(r, tau)
            ahead += self._gap(r, min(tau, RUN)) > 0
            z = CAR_Z + g
            if 3.4 < z < 150:
                items.append((z, 2, r))
        items.append((CAR_Z, 3, None))
        items.sort(key=lambda i: -i[0])

        for z, what, data in items:
            if what == 0:
                kind, px, seed = data
                X, Y, k = project(px, z)
                if -14 * k < X < self.w + 14 * k:
                    self._prop(d, kind, seed, X, Y, k, th, 1 if px > 0 else -1)
            elif what == 1:
                X, Y, k = project(0, z)
                self._gantry(d, X, Y, k, th)
            elif what == 2:
                X, Y, k = project(data["x"], z)
                size = (max(2, int(round(CAR_W * k))), max(1, int(round(CAR_W * k * 10 / 19))))
                spr = self._car_sprite(data["color"], size)
                img.paste(spr, (int(round(X - size[0] / 2)), int(round(Y - size[1] + 0.3 * k))), spr)
                if night and size[0] < 12:      # tail lights carry further than the car
                    d.point([(int(X), int(Y - size[1] * .3))], fill=(255, 50, 40))
            else:
                self._me_car(img, d, project, me, curve, v, t, tau, z)

        self._hud(img, d, race, t, tau, ahead)
        return img

    def _me_car(self, img, d, project, me, curve, v, t, tau, z):
        S = self.s
        X, Y, k = project(me, z)
        rnd = random.Random(int(t * 24))
        w, h = int(round(19 * S)), int(round(10 * S))
        # turning in shifts the car a touch; engine buzz at speed
        dx = (self._my_x(self._race["keys"], tau + .15) - self._my_x(self._race["keys"], tau - .15)) * 1.2
        lean = max(-2.0, min(2.0, dx + curve * 140)) * S
        bob = (rnd.random() < 0.3 * v) * int(round(S))
        x0 = int(round(X - w / 2 + lean * .4))
        y0 = int(round(self.h - h - 1 * S)) - bob
        # wheelspin smoke off the line
        if 0 < tau < 1.5:
            for q in (-1, 1):
                for _ in range(7):
                    r = rnd.uniform(1, 1 + 2.6 * (1.5 - tau)) * S
                    a = X + q * rnd.uniform(6, 9 + 8 * tau) * S
                    b = self.h - rnd.uniform(0, 5) * S
                    g = rnd.randrange(150, 225)
                    d.ellipse([a - r, b - r, a + r, b + r], fill=(g, g, g))
        d.rectangle([x0 + S, y0 + h - S, x0 + w - 1 - S, y0 + h - 1 + bob], fill=(12, 12, 16))
        spr = self._car_sprite(self.car_color, (w, h), brake=tau <= 0 or tau > RUN)
        # shear the top rows into the turn
        shift = int(round(lean / S * .5)) * int(max(1, S))
        if shift:
            cut = int(round(4 * S))
            top, low = spr.crop((0, 0, w, cut)), spr.crop((0, cut, w, h))
            img.paste(top, (x0 + shift, y0), top)
            img.paste(low, (x0, y0 + cut), low)
        else:
            img.paste(spr, (x0, y0), spr)
        # sparks from the floor in fast corners
        if v > 0.8 and tau < RUN and abs(curve) > 0.0125:
            for _ in range(4):
                a = int(x0 + w * rnd.uniform(.25, .75))
                b = int(y0 + h - rnd.uniform(0, 2) * S)
                d.rectangle([a, b, a + max(1, int(S)) - 1, b + max(1, int(S)) - 1], fill=rnd.choice([(255, 220, 90), (255, 140, 30)]))

    def _hud(self, img, d, race, t, tau, ahead):
        sc = max(1, int(self.s))
        if t < GO + 1.0:
            self._lights(d, t)
        if self.show_hud and tau > 1.0 and tau < RUN:
            draw_text(img, "P%d" % (ahead + 1), 2 * sc, 2 * sc, GOLD if ahead == 0 else WHITE, sc)
            dist = _distance(tau)
            lap = min(LAPS, 1 + int(dist / LAP))
            txt = "LAP %d/%d" % (lap, LAPS) if self.w >= 96 * sc else "%d/%d" % (lap, LAPS)
            if lap == LAPS and dist % LAP < VMAX * 2.0:
                txt = "FINAL LAP" if self.w >= 96 * sc else "LAST"
            draw_text(img, txt, self.w - text_width(txt) * sc - 2 * sc, 2 * sc, WHITE, sc)
        if tau >= RUN:
            e = tau - RUN
            place = race["place"]
            if place == 1:
                rnd = random.Random(race["n"])
                for i in range(int(self.w * .55)):
                    x = rnd.uniform(0, self.w) + math.sin(t * 3 + i) * 2 * self.s
                    y = (rnd.uniform(-1.1, 0) * self.h + e * rnd.uniform(12, 20) * self.s)
                    col = rnd.choice([(255, 70, 70), GOLD, (70, 200, 255), (90, 255, 120), (255, 110, 230)])
                    if 0 <= y < self.h:
                        x, y = int(x), int(y)
                        d.rectangle([x, y, x + sc - 1, y + sc - 1], fill=col)
            if self.show_hud:
                txt = {1: "WINNER!", 2: "2ND PLACE", 3: "3RD PLACE"}[place]
                big = 2 * sc if text_width(txt) * 2 * sc <= self.w - 4 * sc else sc
                if place == 1 or e > 0.3:
                    col = {1: GOLD, 2: (215, 225, 240), 3: (235, 150, 80)}[place]
                    if place == 1 and int(e * 5) % 2 and e < 2:
                        col = WHITE
                    draw_text(img, txt, int((self.w - text_width(txt) * big) / 2), 3 * sc, col, big)
        # chequered wipe between races
        left = RACE_LEN - t
        k = max(1 - left / 0.5, 1 - t / 0.5)
        if k > 0:
            c = max(2, int(4 * self.s))
            edge = self.w * _ease(k)
            xs = range(0, self.w, c)
            for i, x in enumerate(xs):
                show = x < edge if left < 0.5 else x >= self.w - edge
                if show:
                    for j in range(0, self.h // c + 1):
                        d.rectangle([x, j * c, x + c - 1, j * c + c - 1],
                                    fill=(235, 235, 235) if (i + j) % 2 else (12, 12, 16))
