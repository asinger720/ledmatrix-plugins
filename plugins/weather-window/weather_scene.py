"""
Weather Window - scene renderer.

Paints the weather it is given as a full-panel moving scene (sky, sun or moon,
clouds, rain, snow, fog, lightning, wind) and writes the temperature over it.

Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels so the pixel art stays crisp.
"""

import math
import random

import numpy as np
from PIL import Image

FONT = {
    "A": ["010", "101", "111", "101", "101"], "B": ["110", "101", "110", "101", "110"],
    "C": ["011", "100", "100", "100", "011"], "D": ["110", "101", "101", "101", "110"],
    "E": ["111", "100", "110", "100", "111"], "F": ["111", "100", "110", "100", "100"],
    "G": ["011", "100", "101", "101", "011"], "H": ["101", "101", "111", "101", "101"],
    "I": ["111", "010", "010", "010", "111"], "J": ["001", "001", "001", "101", "010"],
    "K": ["101", "101", "110", "101", "101"], "L": ["100", "100", "100", "100", "111"],
    "M": ["10001", "11011", "10101", "10001", "10001"],
    "N": ["1001", "1101", "1011", "1001", "1001"],
    "O": ["010", "101", "101", "101", "010"], "P": ["110", "101", "110", "100", "100"],
    "Q": ["010", "101", "101", "110", "011"], "R": ["110", "101", "110", "101", "101"],
    "S": ["011", "100", "010", "001", "110"], "T": ["111", "010", "010", "010", "010"],
    "U": ["101", "101", "101", "101", "111"], "V": ["101", "101", "101", "010", "010"],
    "W": ["10001", "10001", "10101", "11011", "10001"],
    "X": ["101", "101", "010", "101", "101"], "Y": ["101", "101", "010", "010", "010"],
    "Z": ["111", "001", "010", "100", "111"],
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
    "!": ["1", "1", "1", "0", "1"], ".": ["0", "0", "0", "0", "1"],
    ":": ["0", "1", "0", "1", "0"], "'": ["1", "1", "0", "0", "0"],
    "-": ["000", "000", "111", "000", "000"], "?": ["111", "001", "010", "000", "010"],
    " ": ["00", "00", "00", "00", "00"],
}
FONT["%"] = ["101", "001", "010", "100", "101"]
FONT["/"] = ["001", "001", "010", "100", "100"]

# 7x11 bold digits, strokes 2px wide
BIG = {
    "0": [".#####.", "#######", "##...##", "##...##", "##...##", "##...##", "##...##", "##...##", "##...##", "#######", ".#####."],
    "1": ["..##", ".###", "####", "..##", "..##", "..##", "..##", "..##", "..##", "..##", "..##"],
    "2": [".#####.", "#######", "##...##", ".....##", "....###", "...###.", "..###..", ".###...", "###....", "#######", "#######"],
    "3": [".#####.", "#######", "##...##", ".....##", "..####.", "..####.", ".....##", ".....##", "##...##", "#######", ".#####."],
    "4": ["....###", "...####", "..##.##", ".##..##", "##...##", "##...##", "#######", "#######", ".....##", ".....##", ".....##"],
    "5": ["#######", "#######", "##.....", "##.....", "######.", "#######", ".....##", ".....##", "##...##", "#######", ".#####."],
    "6": [".#####.", "#######", "##.....", "##.....", "######.", "#######", "##...##", "##...##", "##...##", "#######", ".#####."],
    "7": ["#######", "#######", ".....##", "....##.", "....##.", "...##..", "...##..", "..##...", "..##...", "..##...", "..##..."],
    "8": [".#####.", "#######", "##...##", "##...##", ".#####.", ".#####.", "##...##", "##...##", "##...##", "#######", ".#####."],
    "9": [".#####.", "#######", "##...##", "##...##", "##...##", "#######", ".######", ".....##", ".....##", "#######", ".#####."],
    "-": ["....", "....", "....", "....", "####", "####", "....", "....", "....", "....", "...."],
    "°": ["###", "#.#", "###"],
}

HOUSE = [
    "........cc..",
    "...rrrrrcc..",
    "..rrrrrrrr..",
    ".rrrrrrrrrr.",
    "..HHHHHHHH..",
    "..HYYHHYYH..",
    "..HYYHHYYH..",
    "..HHHDDHHH..",
    "..HHHDDHHH..",
]
TREE = [
    "...n...",
    "..ngG..",
    "..gGG..",
    ".ngGGG.",
    ".gGGGG.",
    "ngGGGGG",
    "...T...",
]
TREE_SMALL = ["..n..", ".ngG.", ".gGG.", "ngGGG", "..T.."]

# Sky by minutes from sunrise/sunset (negative = sun is down): top, bottom
SKY = [
    (-75, (3, 5, 20), (9, 14, 42)),
    (-35, (10, 13, 50), (62, 32, 78)),
    (-5, (30, 34, 100), (225, 92, 48)),
    (25, (34, 78, 160), (240, 160, 80)),
    (80, (18, 84, 190), (92, 168, 232)),
]


def _mix(a, b, u):
    return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


def _scale(c, m):
    return tuple(max(0, min(255, int(v * m))) for v in c)


def classify(code):
    """WMO weather code -> (kind, intensity 0..1, label)."""
    table = {
        0: ("clear", 0, "CLEAR"), 1: ("clear", 0, "MOSTLY CLEAR"),
        2: ("clear", 0, "PARTLY CLOUDY"), 3: ("clear", 0, "CLOUDY"),
        45: ("fog", 1, "FOG"), 48: ("fog", 1, "ICY FOG"),
        51: ("rain", .15, "DRIZZLE"), 53: ("rain", .22, "DRIZZLE"), 55: ("rain", .3, "DRIZZLE"),
        56: ("sleet", .3, "ICY DRIZZLE"), 57: ("sleet", .4, "ICY DRIZZLE"),
        61: ("rain", .4, "LIGHT RAIN"), 63: ("rain", .65, "RAIN"), 65: ("rain", 1, "HEAVY RAIN"),
        66: ("sleet", .5, "ICY RAIN"), 67: ("sleet", .9, "ICY RAIN"),
        71: ("snow", .35, "LIGHT SNOW"), 73: ("snow", .6, "SNOW"), 75: ("snow", 1, "HEAVY SNOW"),
        77: ("snow", .35, "SNOW GRAINS"),
        80: ("rain", .4, "SHOWERS"), 81: ("rain", .65, "SHOWERS"), 82: ("rain", 1, "DOWNPOUR"),
        85: ("snow", .5, "SNOW SHOWERS"), 86: ("snow", 1, "SNOW SHOWERS"),
        95: ("storm", .8, "THUNDER"), 96: ("storm", .9, "HAIL STORM"), 99: ("storm", 1, "HAIL STORM"),
    }
    return table.get(code, ("clear", 0, ""))


def text_width(s):
    s = [c for c in s.upper() if c in FONT]
    return sum(len(FONT[c][0]) + 1 for c in s) - 1 if s else 0


def _big_width(s):
    return sum(len(BIG[c][0]) + 1 for c in s) - 1


class WeatherScene:
    """render(t, wx, lines) -> PIL image.

    wx: code, clouds (0-100), wind (mph), wind_dir (degrees it blows FROM),
        sun (minutes since the nearest sunrise / until sunset, negative at
        night), arc (0..1 across the day or the night), moon (0..1 phase),
        snow_ground (bool)
    text: temp ("41" or None), label, details (list of short strings)
    """

    def __init__(self, width, height, speed=1.0, lightning=True, seed=11):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw, self.dh = math.ceil(width / self.k), math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.lightning = lightning
        self.rnd = rnd = random.Random(seed)
        W, H = self.dw, self.dh
        self.wide = W >= 100
        self.near = [H - 4 + int(round(math.sin(x * 0.055 + 0.6) * 1.4)) for x in range(W)]
        self.far = [H - 7 + int(round(math.sin(x * 0.045 + 2.2) * 1.6 + math.sin(x * 0.11) * 0.8))
                    for x in range(W)]
        self.stars = [(rnd.randrange(W), rnd.randrange(0, max(1, H - 9)), rnd.uniform(.6, 2),
                       rnd.uniform(0, 6.28)) for _ in range(W * H // 90)]
        n = W * H // 14
        self.drops = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(.8, 1.25),
                       rnd.uniform(0, 6.28)) for _ in range(n)]
        # clouds: soft puffs on a strip a bit wider than the panel, so they wrap
        self.span = W + 40
        self.puffs = [self._puff(rnd, i) for i in range(max(4, W // 13))]
        self.deck = self._noise(self.span, H, 13, 5, seed)
        self.fogs = [self._noise(self.span, H, 22, 4, seed + 1 + i) for i in range(2)]
        self._bg_key = self._bg = None
        self.cloud_x = 0.0
        self._last_t = None

    # -------------------------------------------------------- building blocks
    @staticmethod
    def _noise(w, h, cx, cy, seed):
        """Smooth 0..1 noise that wraps left to right."""
        gw, gh = max(2, round(w / cx)), max(2, h // cy + 2)
        g = np.random.RandomState(seed).rand(gh, gw)
        x = np.arange(w) * gw / w
        y = np.arange(h) / cy
        xi, yi = x.astype(int), y.astype(int)
        fx, fy = x - xi, (y - yi)[:, None]
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        x1, y1 = (xi + 1) % gw, np.minimum(yi + 1, gh - 1)
        yi = np.minimum(yi, gh - 1)
        top = g[yi][:, xi % gw] * (1 - fx) + g[yi][:, x1] * fx
        bot = g[y1][:, xi % gw] * (1 - fx) + g[y1][:, x1] * fx
        return top * (1 - fy) + bot * fy

    def _puff(self, rnd, i):
        w, h = rnd.randint(16, 26), rnd.randint(6, 8)
        yy, xx = np.mgrid[0:h, 0:w]
        m = np.zeros((h, w), bool)
        base = h - 1
        for f, r in ((.24, .5), (.48, .95), (.72, .62)):
            rr = r * h * .62
            m |= ((xx - w * f) / (rr * 1.55)) ** 2 + ((yy - (base - rr * .75)) / rr) ** 2 <= 1
        m[base, 2:w - 2] |= m[base - 1, 2:w - 2]
        shade = np.clip(1.0 - (yy / max(1, h - 1)) * .38, 0, 1)
        slot = (i * 0.618) % 1.0  # golden-ratio spacing keeps them spread out
        return {"m": m, "s": shade, "x": slot * self.span, "y": rnd.randint(-2, 7),
                "v": rnd.uniform(.75, 1.25)}

    # -------------------------------------------------------------- the sky
    def _colors(self, wx):
        sun = wx["sun"]
        s = min(max(sun, SKY[0][0]), SKY[-1][0])
        for a, b in zip(SKY, SKY[1:]):
            if s <= b[0]:
                u = (s - a[0]) / (b[0] - a[0])
                top, bot = _mix(a[1], b[1], u), _mix(a[2], b[2], u)
                break
        light = min(1.0, max(0.0, (sun + 35) / 80))   # 0 night .. 1 day
        kind, amt, _ = classify(wx["code"])
        grey = max(0.0, (wx["clouds"] - 45) / 55)
        if kind != "clear":
            grey = max(grey, .8 if kind != "fog" else .95)
        dark = {"storm": .45, "rain": .8 - .25 * amt, "sleet": .75, "snow": .95, "fog": 1}.get(kind, 1)
        gt = _mix((9, 11, 20), _scale((88, 102, 124), dark), light)
        gb = _mix((17, 19, 31), _scale((128, 142, 160), dark), light)
        return _mix(top, gt, grey), _mix(bot, gb, grey), light, grey, kind, amt, dark

    def _background(self, wx):
        """Everything that does not move: sky gradient, hills, trees, house."""
        key = (wx["code"], wx["clouds"] // 4, round(wx["sun"]), wx["snow_ground"])
        if key == self._bg_key:
            return
        self._bg_key = key
        top, bot, light, grey, kind, amt, dark = self._colors(wx)
        W, H = self.dw, self.dh
        u = (np.linspace(0, 1, H) ** 1.2)[:, None, None]
        sky = np.array(top) * (1 - u) + np.array(bot) * u
        self._bg = np.repeat(sky, W, axis=1).astype(np.float32)
        self.info = (light, grey, kind, amt, dark)

        lit = .36 + .64 * light * (1 - .35 * grey)
        snowy = wx["snow_ground"]
        if snowy:
            far, near, edge = (120, 140, 175), (205, 218, 238), (235, 242, 255)
        else:
            far, near, edge = (30, 84, 62), (38, 112, 44), (74, 150, 58)
        land = np.zeros((H, W, 3), np.float32)
        mask = np.zeros((H, W), bool)
        for x in range(W):
            land[self.far[x]:, x] = _scale(far, lit * .8)
            land[self.near[x]:, x] = _scale(near, lit)
            land[self.near[x], x] = _scale(edge, lit)
            mask[self.far[x]:, x] = True
        glow = light < .55 or kind in ("storm",)
        cap = (225, 235, 250) if snowy else None
        pal = {
            "H": _scale((190, 150, 110), lit), "r": _scale(cap or (150, 50, 44), lit),
            "c": _scale((120, 70, 60), lit), "D": _scale((90, 50, 30), lit),
            "Y": (255, 196, 70) if glow else _scale((120, 170, 205), lit),
            "g": _scale((44, 122, 58), lit), "G": _scale((22, 82, 42), lit),
            "n": _scale(cap or (44, 122, 58), lit), "T": _scale((96, 62, 36), lit),
        }
        if self.wide:
            items = [(HOUSE, .5), (TREE, .425), (TREE_SMALL, .575), (TREE, .96), (TREE_SMALL, .03)]
        else:
            items = [(HOUSE, .78), (TREE_SMALL, .6), (TREE_SMALL, .95)]
        self.smoke = None
        for art, fx in items:
            x0 = int(fx * W) - len(art[0]) // 2
            gy = self.near[min(W - 1, max(0, x0 + len(art[0]) // 2))]
            y0 = gy - len(art) + 1
            for j, row in enumerate(art):
                for i, c in enumerate(row):
                    if c != "." and 0 <= x0 + i < W and 0 <= y0 + j < H:
                        land[y0 + j, x0 + i] = pal[c]
                        mask[y0 + j, x0 + i] = True
            if art is HOUSE:
                self.smoke = (x0 + 8, y0 - 1)
        self.land, self.landmask = land, mask

    def _orb(self, a, wx, t, light, grey):
        """Sun by day, moon by night, in the open sky between the text blocks."""
        W = self.dw
        lo, hi = (.40, .62) if self.wide else (.46, .66)
        arc = min(1, max(0, wx["arc"]))
        cx = (lo + (hi - lo) * arc) * W
        cy = 15 - 9.5 * math.sin(math.pi * arc)
        yy, xx = np.mgrid[0:self.dh, 0:W]
        d = np.hypot(xx - cx, yy - cy)
        clear = max(0.0, 1 - grey * 1.15)
        if clear <= .02:
            return
        if wx["sun"] > -5:
            low = max(0, 1 - max(0, wx["sun"]) / 60)
            col = np.array(_mix((255, 226, 90), (255, 140, 40), low), np.float32)
            pulse = 1 + .1 * math.sin(t * 1.3)
            halo = np.clip(1 - d / (13 * pulse), 0, 1) ** 2 * .6 * clear
            al = np.maximum(halo, np.clip(4.4 - d, 0, 1) * clear)
            X, Y = int(round(cx)), int(round(cy))
            grow = int(t * .8) % 2                # straight rays, breathing in and out
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                for r in ((6, 7 + grow) if dx * dy == 0 else (4, 4 + grow)):
                    if 0 <= X + dx * r < W and 0 <= Y + dy * r < self.dh:
                        al[Y + dy * r, X + dx * r] = max(al[Y + dy * r, X + dx * r], .7 * clear)
            al = al[..., None]
            a[:] = a * (1 - al) + col * al
        else:
            r = 3.6
            ph = wx["moon"]                       # 0 new, .5 full, 1 new
            k = math.cos(2 * math.pi * ph)        # terminator position
            half = np.sqrt(np.maximum(0, r * r - (yy - cy) ** 2))
            lit = (xx - cx) > k * half if ph <= .5 else (xx - cx) < -k * half
            disc = np.clip(r + .5 - d, 0, 1) * clear
            col = np.where(lit[..., None], (236, 234, 208), (34, 38, 62)).astype(np.float32)
            halo = (np.clip(1 - d / 10, 0, 1) ** 2 * .22 * clear * abs(math.sin(math.pi * ph)))[..., None]
            a[:] = a * (1 - halo) + np.array((190, 200, 235), np.float32) * halo
            a[:] = a * (1 - disc[..., None]) + col * disc[..., None]

    def _clouds(self, a, wx, light, grey, kind, dark):
        cover = wx["clouds"]
        if kind != "clear":
            cover = max(cover, 90)
        warm = max(0, 1 - abs(wx["sun"] - 5) / 45) * (1 - grey)
        base = _mix((38, 42, 62), _scale((236, 240, 248), dark if kind != "clear" else 1 - .3 * grey), light)
        base = np.array(_mix(base, (255, 168, 120), warm * .6), np.float32)
        H, W = self.dh, self.dw
        off = self.cloud_x
        if grey > .05:                            # solid deck for overcast skies
            idx = (np.arange(W) - int(off * .6)) % self.span
            m = self.deck[:, idx]
            fall = np.clip(1.25 - np.arange(H) / (H * .72), 0, 1)[:, None]
            al = (np.clip((m - .3) * 2.2, 0, 1) * fall * grey * .5)[..., None]
            a[:] = a * (1 - al) + base * al
        if cover < 12:
            n = 0
        else:
            n = max(1, round(len(self.puffs) * min(1, cover / 85)))
        for p in self.puffs[:n]:
            h, w = p["m"].shape
            x = int((p["x"] + off * p["v"]) % self.span) - 30
            for x0 in (x, x + self.span, x - self.span):
                l, r = max(0, x0), min(W, x0 + w)
                tp, bt = max(0, p["y"]), min(H, p["y"] + h)
                if l >= r or tp >= bt:
                    continue
                sl = (slice(tp - p["y"], bt - p["y"]), slice(l - x0, r - x0))
                al = (p["m"][sl] * (.86 - .4 * grey))[..., None]
                a[tp:bt, l:r] = a[tp:bt, l:r] * (1 - al) + base * p["s"][sl][..., None] * al

    def _bolt(self, a, t):
        """One soft strike every several seconds: a bolt and a slow fade, no strobing."""
        period = 7.0
        n, ph = divmod(t, period)
        rnd = random.Random(int(n) * 7 + 3)
        ph -= rnd.uniform(0, 3)
        if not 0 <= ph < .9:
            return
        fade = 1 - ph / .9
        a += (np.array((120, 130, 170), np.float32) - a * .3) * (.32 * fade)
        if ph < .4:
            x = rnd.uniform(.36, .64) * self.dw if self.wide else rnd.uniform(.4, .7) * self.dw
            for y in range(4, self.dh - 7):
                x += rnd.choice((-1, -1, 0, 1, 1))
                X = int(x)
                if 0 <= X < self.dw:
                    a[y, X] = (255, 250, 200)
                    if X + 1 < self.dw and y % 3:
                        a[y, X + 1] = (190, 190, 235)

    def _precip(self, a, t, kind, amt, light, slant, code):
        W, H = self.dw, self.dh
        n = int(len(self.drops) * (.15 + .85 * amt))
        rain = _mix((74, 104, 160), (165, 200, 240), light)
        snow = _mix((188, 198, 226), (255, 255, 255), light)
        for i, (x0, y0, v, ph) in enumerate(self.drops[:n]):
            flake = kind == "snow" or (kind == "sleet" and i % 2)
            hail = code in (96, 99) and i % 9 == 0
            if flake:
                fall = t * 6.5 * v
                x = x0 + fall * slant * 1.6 + math.sin(t * .9 + ph) * 1.2
            else:
                fall = t * (34 + 16 * amt) * v
                x = x0 + fall * slant
            y = (y0 + fall) % (H + 3) - 2
            X, Y = int(x % W), int(y)
            g = self.near[X]
            if Y > g + (2 if flake else 0) or Y < 0:
                continue
            if flake or hail:
                a[Y, X] = snow
                if amt > .5 and i % 7 == 0 and not hail and Y:
                    a[Y - 1, X] = _scale(snow, .8)
            else:
                a[Y, X] = rain
                if Y > 0:
                    a[Y - 1, int(X - slant) % W] = _scale(rain, .72)
                if amt > .35 and Y > 1:
                    a[Y - 2, int(X - 2 * slant) % W] = _scale(rain, .5)
                if Y >= g - 1 and i % 2:          # splash
                    for dx in (-1, 1):
                        if 0 <= X + dx < W:
                            a[max(0, g - 1), X + dx] = _scale(rain, .9)

    # ---------------------------------------------------------------- text
    @staticmethod
    def _stamp(px, W, H, pts, color):
        for x, y in pts:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if 0 <= x + dx < W and 0 <= y + dy < H and (x + dx, y + dy) not in pts:
                        r, g, b = px[x + dx, y + dy]
                        px[x + dx, y + dy] = (r // 7, g // 7, b // 6)
        for x, y in pts:
            if 0 <= x < W and 0 <= y < H:
                px[x, y] = color

    def _glyphs(self, font, s, x, y, on):
        pts = set()
        for ch in s:
            g = font.get(ch)
            if g is None:
                continue
            for j, row in enumerate(g):
                for i, c in enumerate(row):
                    if c == on:
                        pts.add((x + i, y + j))
            x += len(g[0]) + 1
        return pts

    def _text(self, img, text):
        px = img.load()
        W, H = img.size
        white, soft = (255, 255, 255), (255, 214, 110)

        def small(s, x, y, color):
            self._stamp(px, W, H, self._glyphs(FONT, s.upper(), x, y, "1"), color)

        label, details = text.get("label") or "", text.get("details") or []
        temp = text.get("temp")
        x = 3
        if temp is not None:
            self._stamp(px, W, H, self._glyphs(BIG, temp + "°", x, 3, "#"), white)
        if self.wide:
            room = int(W * .42)
            if text_width(label) > room:          # "PARTLY CLOUDY" on a tight panel
                label = label.split()[-1]
            small(label, x, 17 if temp is not None else 3, white)
            for i, s in enumerate(details[:3]):
                small(s, W - 3 - text_width(s), 3 + i * 7, soft if i == 0 else white)
        else:
            if text_width(label) > W - 6:
                label = label.split()[-1]
            small(label, x, 17 if temp is not None else 3, white)
            left = x + (_big_width(temp) + 6 if temp else 0)
            fit = [s for s in details if W - 2 - text_width(s) > left][:2]
            for i, s in enumerate(fit):
                small(s, W - 2 - text_width(s), 3 + i * 7, soft if i == 0 else white)

    # -------------------------------------------------------------- render
    def render(self, t, wx, text):
        t *= self.speed
        dt = 0 if self._last_t is None else min(1.0, max(0.0, t - self._last_t))
        self._last_t = t
        # Facing north: a west wind (270) blows things to the right.
        across = -math.sin(math.radians(wx["wind_dir"]))
        push = across * min(40, wx["wind"])
        self.cloud_x += dt * ((1.2 if push >= 0 else -1.2) + push * .22)
        slant = max(-1.1, min(1.1, push / 26))

        self._background(wx)
        light, grey, kind, amt, dark = self.info
        a = self._bg.copy()
        W, H = self.dw, self.dh
        if light < .5:
            vis = (1 - light * 2) * max(0, 1 - grey * 1.2)
            for x, y, f, ph in self.stars:
                b = vis * (.45 + .4 * math.sin(t * f + ph))
                if b > .05:
                    a[y, x] = np.maximum(a[y, x], np.array((225, 230, 255)) * b)
        self._orb(a, wx, t, light, grey)
        self._clouds(a, wx, light, grey, kind, dark)
        if kind == "storm" and self.lightning:
            self._bolt(a, t)
        a[self.landmask] = self.land[self.landmask]
        if self.smoke:                            # chimney smoke leans with the wind
            sx, sy = self.smoke
            for i in range(4):
                p = (t * .45 + i / 4) % 1
                X, Y = int(sx + slant * p * 9 + math.sin(p * 6 + i) * .8), int(sy - p * 6)
                if 0 <= X < W and 0 <= Y < H:
                    a[Y, X] = a[Y, X] * (.45 + .55 * p) + np.array((150, 150, 160)) * (.55 * (1 - p)) * (.35 + .65 * light)
        if kind in ("rain", "sleet", "snow", "storm"):
            self._precip(a, t, "rain" if kind == "storm" else kind, amt, light, slant, wx["code"])
        if kind == "fog":
            col = np.array(_mix((52, 56, 72), (184, 192, 202), light), np.float32)
            for i, f in enumerate(self.fogs):
                d = t * (2.2 + 1.6 * i) * (1 if push >= 0 else -1)
                m = f[:, (np.arange(W) - int(d)) % self.span]
                lift = np.linspace(.35, 1, H)[:, None]
                al = (np.clip(m * 1.5 - .25, 0, 1) * lift * .62)[..., None]
                a = a * (1 - al) + col * al
        if wx["wind"] >= 20 and kind != "fog":    # gusts: streaks low over the hill
            d = 1 if push >= 0 else -1
            for i in range(3 if self.wide else 2):
                hd = (t * (38 + 9 * i) + i * 57) % (W + 60) - 20
                y = H - 13 + i * 3
                for j in range(12):
                    X = int(hd - j) if d > 0 else int(W - hd + j)
                    Y = y + (1 if math.sin((X + i * 9) * .22) > 0 else 0)
                    if 0 <= X < W and 0 <= Y < H:
                        a[Y, X] += (np.array((215, 225, 235)) * (.35 + .65 * light) - a[Y, X]) * (.5 * (1 - j / 12))
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        self._text(img, text)
        if self.k > 1:
            img = img.resize((W * self.k, H * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
