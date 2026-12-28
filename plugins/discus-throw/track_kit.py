"""Shared track-and-field kit: jointed pixel athlete, stadium, text and base scene.

The same file ships in long-jump, triple-jump, discus-throw and relay-race so
each plugin folder works on its own. Art is drawn for 32px-tall panels and
scaled up by whole pixels on taller ones.
"""

import math
import random

from PIL import Image, ImageDraw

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
    "U": ["101", "101", "101", "101", "111"], "V": ["101", "101", "101", "101", "010"],
    "W": ["10001", "10001", "10101", "11011", "10001"],
    "X": ["101", "101", "010", "101", "101"], "Y": ["101", "101", "010", "010", "010"],
    "Z": ["111", "001", "010", "100", "111"],
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
    "!": ["1", "1", "1", "0", "1"], ".": ["0", "0", "0", "0", "1"],
    "'": ["1", "1", "0", "0", "0"], '"': ["101", "101", "000", "000", "000"],
    "/": ["001", "001", "010", "100", "100"], " ": ["00", "00", "00", "00", "00"],
}
OUTLINE = (8, 10, 24)
GOLD, WHITE, RED, GREEN = (255, 210, 40), (255, 255, 255), (255, 50, 45), (70, 255, 100)

JERSEYS = {
    "red": (240, 40, 45), "blue": (40, 110, 255), "orange": (255, 130, 20),
    "green": (30, 200, 80), "yellow": (255, 215, 30), "purple": (175, 70, 250),
    "white": (240, 240, 250),
}
SKINS = [(255, 205, 165), (225, 165, 115), (170, 110, 70), (125, 78, 50)]
HAIRS = [(60, 35, 20), (25, 20, 25), (225, 180, 70), (150, 70, 30)]


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return tuple(int(p + (q - p) * k) for p, q in zip(a, b))


def text_width(s):
    s = [c for c in s.upper() if c in FONT]
    return sum(len(FONT[c][0]) + 1 for c in s) - 1 if s else 0


def draw_text(img, s, x, y, color, scale=1, outline=True):
    px, (w, h) = img.load(), img.size
    pts, cx = [], int(x)
    for ch in s.upper():
        g = FONT.get(ch)
        if not g:
            continue
        for gy, row in enumerate(g):
            for gx, bit in enumerate(row):
                if bit == "1":
                    pts += [(cx + gx * scale + i, int(y) + gy * scale + j)
                            for i in range(scale) for j in range(scale)]
        cx += (len(g[0]) + 1) * scale
    if outline:
        for gx, gy in pts:
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    if 0 <= gx + i < w and 0 <= gy + j < h:
                        px[gx + i, gy + j] = OUTLINE
    for gx, gy in pts:
        if 0 <= gx < w and 0 <= gy < h:
            px[gx, gy] = color


def distance_text(metres, units):
    if units == "meters":
        return "%.2fM" % metres
    inches = int(metres / 0.0254)
    return "%d'%d\"" % (inches // 12, inches % 12)


# ------------------------------------------------------------------ athlete
# Angles in degrees: 0 hangs straight down, 90 points forward, 180 up.
# n* is the near side, f* the far side; t/s = thigh/shin, a/w = arm/forearm.
STAND = dict(lean=2, nt=4, ns=0, ft=-6, fs=-8, na=8, nw=25, fa=-8, fw=10)
CHEER = dict(lean=-4, nt=12, ns=4, ft=-14, fs=-14, na=112, nw=162, fa=-112, fw=-162)
TORSO, THIGH, SHIN, ARM, FORE = 5.0, 3.8, 4.0, 2.6, 2.7


def blend(a, b, k):
    k = ease(k)
    return {n: a[n] + (b[n] - a[n]) * k for n in STAND}


def pose_at(keys, t):
    """keys: [(time, pose), ...]"""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t < t1:
            return blend(a, b, (t - t0) / (t1 - t0))
    return keys[-1][1]


def run_pose(phase, effort=1.0, lean=10):
    """Sprint cycle; one full stride per 2*pi."""
    def leg(p):
        thigh = 14 * effort + 44 * effort * math.sin(p)
        knee = 14 + 88 * effort * max(0.0, math.cos(p + 0.25)) ** 1.2
        return thigh, thigh - knee
    nt, ns = leg(phase)
    ft, fs = leg(phase + math.pi)
    a = 52 * effort * math.sin(phase)
    return dict(lean=lean * effort, nt=nt, ns=ns, ft=ft, fs=fs,
                na=-a, nw=-a + 85, fa=a, fw=a + 85)


def _vec(deg, n):
    r = math.radians(deg)
    return math.sin(r) * n, math.cos(r) * n


def reach(p):
    """How far below the hip the lowest foot is."""
    return max(_vec(p["nt"], THIGH)[1] + _vec(p["ns"], SHIN)[1],
               _vec(p["ft"], THIGH)[1] + _vec(p["fs"], SHIN)[1])


def _line(out, a, b, color, thick=False):
    n = max(1, int(math.ceil(max(abs(b[0] - a[0]), abs(b[1] - a[1])) * 1.3)))
    for i in range(n + 1):
        x = int(math.floor(a[0] + (b[0] - a[0]) * i / n + .5))
        y = int(math.floor(a[1] + (b[1] - a[1]) * i / n + .5))
        out[x, y] = color
        if thick:
            out[x + 1, y] = color


def draw_athlete(img, hx, hy, p, look, near_len=1.0, far_len=1.0, near_item=None, far_item=None):
    """Draw at hip (hx, hy). look = dict(skin, hair, shirt, shorts, shoe).

    *_item is a colour for a baton held in that hand. Returns both hands.
    """
    skin, shirt = look["skin"], look["shirt"]
    dim = lambda c: mix(c, (0, 0, 0), 0.38)
    out = {}
    lx, ly = _vec(p["lean"], TORSO)
    sh = (hx + lx, hy - ly)

    def leg(t, s, f):
        kx, ky = _vec(t, THIGH)
        fx, fy = _vec(s, SHIN)
        k = (hx + kx, hy + ky)
        foot = (k[0] + fx, k[1] + fy)
        _line(out, k, foot, f(skin))
        _line(out, (hx, hy), k, f(look["shorts"]), True)
        tx, ty = _vec(s + 90, 1.4)
        _line(out, foot, (foot[0] + tx, foot[1] + ty * .6), f(look["shoe"]))

    def arm(a, w, f, n, item):
        ax, ay = _vec(a, ARM * n)
        wx, wy = _vec(w, FORE * n)
        e = (sh[0] + ax, sh[1] + 1 + ay)
        hand = (e[0] + wx, e[1] + wy)
        _line(out, (sh[0], sh[1] + 1), e, f(skin))
        _line(out, e, hand, f(skin))
        if item:
            bx, by = _vec(w + 60, 1.8)
            _line(out, (hand[0] - bx * .6, hand[1] - by * .6), (hand[0] + bx, hand[1] + by), item)
        return hand

    same = lambda c: c
    far = arm(p["fa"], p["fw"], dim, far_len, far_item)
    leg(p["ft"], p["fs"], dim)
    leg(p["nt"], p["ns"], same)
    _line(out, (hx, hy), sh, shirt, True)
    _line(out, (hx - 1, hy), (sh[0] - 1, sh[1]), shirt)
    head = (sh[0] + lx * .42, sh[1] - 2.6)
    cx, cy = int(math.floor(head[0] + .5)), int(math.floor(head[1] + .5))
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            out[cx + i, cy + j] = skin
    for q in ((-1, -1), (0, -1), (1, -1), (-1, 0)):
        out[cx + q[0], cy + q[1]] = look["hair"]
    near = arm(p["na"], p["nw"], same, near_len, near_item)

    px, (w, h) = img.load(), img.size
    edge = {(x + i, y + j) for x, y in out for i, j in ((-1, 0), (1, 0), (0, -1), (0, 1))}
    for x, y in edge:
        if 0 <= x < w and 0 <= y < h and (x, y) not in out:
            px[x, y] = OUTLINE
    for (x, y), c in out.items():
        if 0 <= x < w and 0 <= y < h:
            px[x, y] = c
    return near, far


def make_look(rnd, shirt):
    return dict(skin=rnd.choice(SKINS), hair=rnd.choice(HAIRS), shirt=shirt,
                shorts=mix(shirt, (20, 20, 50), 0.6), shoe=(255, 245, 120))


# ------------------------------------------------------------------- scene
class TrackScene:
    """Scaling, stadium backdrop, confetti and the wipe between rounds."""

    def __init__(self, width, height, speed=1.0, show_hud=True, jersey="blue",
                 units="feet", seed=None):
        self.out = (width, height)
        self.s = max(1, height // 32)
        self.w, self.h = -(-width // self.s), -(-height // self.s)
        self.oy = self.h - 32                # extra sky on odd heights
        self.speed = max(0.1, float(speed))
        self.show_hud = show_hud
        self.shirt = JERSEYS.get(jersey, JERSEYS["blue"])
        self.units = "meters" if units == "meters" else "feet"
        self.seed = random.randrange(1 << 30) if seed is None else seed
        self._bg = {}
        self._cache = (None, None)

    # subclasses: _plan(n), _length(plan), _draw(img, d, plan, t, night)
    def _round(self, n):
        if self._cache[0] != n:
            self._cache = (n, self._plan(n, random.Random(self.seed * 7919 + n)))
        return self._cache[1]

    ROUND = 30.0

    def render(self, t, night=False):
        t *= self.speed
        n = int(t // self.ROUND)
        plan = self._round(n)
        img = Image.new("RGB", (self.w, self.h))
        self._draw(img, ImageDraw.Draw(img), plan, t - n * self.ROUND, night)
        if self.s > 1:
            img = img.resize((self.w * self.s, self.h * self.s), Image.NEAREST)
        return img if img.size == self.out else img.crop((0, 0) + self.out)

    def _stadium(self, night, cheer):
        key = (night, cheer)
        if key in self._bg:
            return self._bg[key]
        rnd = random.Random(11)
        W, H, oy = 256, self.h, self.oy
        im = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(im)
        top, low = ((6, 8, 34), (22, 24, 70)) if night else ((50, 130, 235), (150, 210, 250))
        for y in range(oy + 6):
            d.line([(0, y), (W, y)], fill=mix(top, low, y / (oy + 6)))
        if night:
            for x in (30, 94, 158, 222):
                d.line([(x + 3, oy + 1), (x + 3, oy + 6)], fill=(70, 74, 100))
                for i in range(0, 8, 2):
                    d.point([(x + i, oy + 1), (x + i, oy)], fill=(255, 250, 215))
        d.line([(0, oy + 5), (W, oy + 5)], fill=(90, 94, 125) if night else (205, 212, 228))
        d.rectangle([0, oy + 6, W, oy + 16], fill=(26, 26, 46) if night else (58, 60, 88))
        shirts = [(200, 70, 70), (215, 190, 80), (80, 130, 215), (205, 205, 215), (90, 170, 110), (190, 110, 180)]
        bright = random.Random(5 + cheer)
        for r in range(4):
            for x in range(W // 3):
                c = rnd.choice(shirts)
                gap = rnd.random() < 0.12
                up = bright.random() < 0.35
                if gap:
                    continue
                y = oy + 7 + r * 2 + (0 if not up else 0)
                X = x * 3 + (r % 2)
                k = 0.52 if night else 0.36
                im.putpixel((X % W, y), mix(mix(c, (255, 255, 255), .15 if up else 0), (30, 30, 52), k - (.12 if up else 0)))
        # wall with coloured panels
        for x in range(0, W, 32):
            c = [(35, 70, 150), (150, 40, 50), (30, 110, 80), (120, 85, 25)][x // 32 % 4]
            d.rectangle([x, oy + 15, x + 31, oy + 17], fill=mix(c, (0, 0, 0), .25 if night else 0))
        self._bg[key] = im
        return im

    def backdrop(self, img, camx, night, excite, t):
        """Stands scroll slower than the field. excite 0..1 = how much they bounce."""
        cheer = int(t * (7 if excite > .5 else 1.6)) % 2
        im = self._stadium(night, cheer)
        off = int(camx * 0.4) % im.width
        x = -off
        while x < self.w:
            img.paste(im, (x, 0))
            x += im.width
        if excite > .5:        # camera flashes
            rnd = random.Random(int(t * 12))
            px = img.load()
            for _ in range(max(2, self.w // 32)):
                a, b = rnd.randrange(self.w), self.oy + 7 + rnd.randrange(7)
                px[a, b] = (255, 255, 255)

    def grass(self, d, camx, y0, y1, night, stripe=18):
        a, b = ((22, 92, 44), (18, 78, 38)) if night else ((52, 165, 62), (44, 146, 54))
        x = -(int(camx) % (stripe * 2))
        d.rectangle([0, y0, self.w, y1], fill=b)
        while x < self.w:
            d.rectangle([x, y0, x + stripe - 1, y1], fill=a)
            x += stripe * 2

    def confetti(self, d, e, seed):
        rnd = random.Random(seed)
        for i in range(self.w // 2):
            x = rnd.uniform(0, self.w) + math.sin(e * 3 + i) * 2
            y = rnd.uniform(-1.1, 0) * self.h + e * rnd.uniform(12, 20)
            if 0 <= y < self.h:
                d.point([(int(x), int(y))], fill=rnd.choice(
                    [(255, 80, 80), GOLD, (80, 200, 255), (100, 255, 130), (255, 120, 230)]))

    def title(self, img, txt, color, y=None, side=False):
        """Big centred text, or tucked to the right with side=True."""
        big = 2 if text_width(txt) * 2 <= self.w * (.6 if side else 1) - 4 else 1
        x = self.w - text_width(txt) * big - 3 if side else (self.w - text_width(txt) * big) // 2
        draw_text(img, txt, x, self.oy + 2 if y is None else y, color, big)

    def left(self, img, txt, color=WHITE):
        draw_text(img, txt, 2, self.oy + 2, color)

    def right(self, img, txt, color=WHITE):
        draw_text(img, txt, self.w - text_width(txt) - 2, self.oy + 2, color)

    def wipe(self, d, t, length):
        """Diagonal lane-striped wipe at both ends of a round."""
        for k, closing in ((1 - (length - t) / .35, True), (1 - t / .35, False)):
            if k <= 0:
                continue
            span = self.w + self.h
            for i, c in enumerate(((200, 75, 50), (235, 235, 240), (175, 60, 42))):
                a = (span + 12) * ease(k) - i * 5
                pts = ([(0, 0), (a, 0), (a - self.h, self.h), (0, self.h)] if closing else
                       [(self.w, 0), (self.w - a + self.h, 0), (self.w - a, self.h), (self.w, self.h)])
                if a > 0:
                    d.polygon(pts, fill=c)
