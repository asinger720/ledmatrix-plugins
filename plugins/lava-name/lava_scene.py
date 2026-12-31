"""Lava lamp name renderer. Pillow + numpy only, no LEDMatrix imports."""

import colorsys
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "TitanOne-Regular.ttf")

# theme: (liquid, wax edge, wax core)
THEMES = {
    "classic": ((92, 0, 120), (255, 30, 0), (255, 170, 20)),
    "ocean": ((0, 28, 140), (0, 120, 255), (90, 255, 235)),
    "slime": ((0, 84, 78), (30, 190, 0), (200, 255, 40)),
    "galaxy": ((52, 0, 150), (225, 0, 170), (255, 130, 225)),
    "sunset": ((120, 0, 78), (255, 60, 40), (255, 215, 60)),
    "blue and orange": ((0, 44, 160), (255, 75, 0), (255, 160, 30)),
}
STYLES = ("inside", "behind", "lamp")


def rainbow(t):
    """Theme colors that drift through the whole wheel about once a minute."""
    def c(h, s, v):
        return tuple(int(255 * x) for x in colorsys.hsv_to_rgb(h % 1, s, v))
    h = t / 60.0
    return c(h + .55, 1, .45), c(h, 1, 1), c(h + .09, .75, 1)


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Lava:
    """Metaballs that sink, warm up, rise and cool, over a w x h area."""

    def __init__(self, w, h, amount=1.0, seed=None):
        rng = random.Random(seed)
        self.w, self.h = w, h
        self.xs = np.arange(w, dtype=np.float32)[None, :] + .5
        self.ys = np.arange(h, dtype=np.float32)[:, None] + .5
        unit = h / 32.0
        n = max(2, int(round(w / (9.5 * unit) * amount)))
        order = list(range(n))
        rng.shuffle(order)
        self.blobs = []
        for i in range(n):
            self.blobs.append((
                (i + .5) * w / n + rng.uniform(-2, 2) * unit,       # home x
                min(rng.uniform(4.6, 7.8) * unit, w * .3),          # radius
                rng.uniform(13, 22),                                # seconds per round trip
                (order[i] + rng.random() * .6) / n,                 # phase, spread so some always rise
                rng.uniform(1, 3.5) * unit, rng.uniform(17, 31), rng.uniform(0, 6.28)))

    def field(self, t):
        f = np.zeros((self.h, self.w), dtype=np.float32)
        for x0, r, period, phase, sway, sp, sph in self.blobs:
            # flattened cosine: it lingers at the hot bottom and cool top
            c = math.cos(6.2832 * (t / period + phase))
            c = math.copysign(abs(c) ** .75, c)
            y = self.h * (.5 + .5 * c)
            x = x0 + sway * math.sin(6.2832 * t / sp + sph)
            speed = 1 - c * c                                       # stretch while moving
            rx, ry = r * (1 - .12 * speed), r * (1 + .28 * speed)
            f += np.exp(-1.4 * (((self.xs - x) / rx) ** 2 + ((self.ys - y) / ry) ** 2))
        return f

    def colors(self, t, theme):
        liquid, edge, core = (np.array(c, dtype=np.float32) for c in theme)
        f = self.field(t)
        wax = _smooth((f - .25) / .14)[..., None]
        hot = _smooth((f - .38) / .6)[..., None]
        depth = (.7 + .6 * self.ys / self.h)[..., None]             # bulb is at the bottom
        return liquid * depth * (1 - wax) + (edge + (core - edge) * hot) * wax


class LavaNameScene:

    def __init__(self, w, h, name="LAVA", style="inside", theme="classic", speed=1.0,
                 amount=1.0, custom=None, text_color=(255, 255, 255), seed=None):
        self.w, self.h = w, h
        self.style = style if style in STYLES else "inside"
        self.theme, self.custom = theme, custom
        self.speed = speed
        self.text_color = np.array(text_color, dtype=np.float32)
        name = " ".join(str(name).split())

        lamp_w = 0
        self.lamp = None
        if self.style == "lamp" and w >= 2 * h:
            lamp_w = int(h * .6)
            self._build_lamp(lamp_w, amount, seed)
        self.mask = np.zeros((h, w), dtype=np.float32)
        if name:
            self.mask[:, lamp_w:] = self._name_mask(name, w - lamp_w, h)
        self.lava = Lava(w, h, amount, seed)
        self.shade = self._outline(self.mask)
        # brighter rim just inside each letter, so the name reads from across the room
        self.rim = self.mask * self._outline(1 - np.pad(self.mask, 1))[1:-1, 1:-1]

    # ------------------------------------------------------------- lettering
    @staticmethod
    def _line(text, max_w, max_h):
        """One line of text as a float mask, as big as fits."""
        font = ImageFont.truetype(FONT, 200)
        track = 10                                  # keeps neighbours apart on the LEDs
        x, spots = 0, []
        for ch in text:
            spots.append((x, ch))
            x += font.getlength(ch) + track
        big = Image.new("L", (int(x) + 200, 420), 0)
        d = ImageDraw.Draw(big)
        for sx, ch in spots:
            d.text((sx + 80, 80), ch, fill=255, font=font)
        box = big.getbbox()
        if box is None:
            return np.zeros((1, 1), dtype=np.float32)
        big = big.crop(box)
        k = min(max_w / big.width, max_h / big.height)
        tw, th = big.width * k, big.height * k
        th = min(max_h, th * 1.45)                  # long names: taller letters read better
        tw = min(max_w, tw * 1.12)
        small = big.resize((max(1, int(tw)), max(1, int(th))), Image.BOX)
        a = np.asarray(small, dtype=np.float32) / 255
        return np.clip((a - .2) / .6, 0, 1)         # crisp edges, no grey fuzz

    def _name_mask(self, name, w, h):
        pad = max(1, h // 32)
        mw, mh = w - 2 * pad, h - 2 * pad
        if self.style == "behind":                  # leave room for the lava to show
            mw, mh = int(mw * .9), int(mh * .7)
        rows = [self._line(name, mw, mh)]
        words = name.split(" ")
        if len(words) > 1:                          # two lines when that makes bigger letters
            cut = min(range(1, len(words)), key=lambda i: max(
                len(" ".join(words[:i])), len(" ".join(words[i:]))))
            two = [self._line(" ".join(p), mw, (mh - pad) // 2) for p in (words[:cut], words[cut:])]
            if min(r.shape[0] for r in two) >= rows[0].shape[0] * .85:
                rows = two
        out = np.zeros((h, w), dtype=np.float32)
        total = sum(r.shape[0] for r in rows) + pad * (len(rows) - 1)
        y = (h - total) // 2
        for r in rows:
            x = (w - r.shape[1]) // 2
            out[y:y + r.shape[0], x:x + r.shape[1]] = r
            y += r.shape[0] + pad
        return out

    @staticmethod
    def _outline(mask):
        p = np.pad(mask, 1)
        h, w = mask.shape
        return np.max([p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
                       for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)

    # ------------------------------------------------------------------ lamp
    def _build_lamp(self, lw, amount, seed):
        """A little lava lamp: metal cap, tapered glass, metal base."""
        h, u = self.h, self.h / 32.0
        cx = lw / 2.0 + u
        glass = np.zeros((h, self.w), dtype=np.float32)
        metal = np.zeros((h, self.w, 3), dtype=np.float32)
        top, bottom = int(5 * u), int(23 * u)
        for y in range(h):
            if y < top:
                half = (2.0 + 1.0 * y / top) * u
            elif y < bottom:
                half = (3.0 + 4.0 * (y - top) / (bottom - top)) * u
            else:                                   # base pinches in, then flares out
                half = (4.2 + 2.8 * abs((y - bottom) / u - 4) / 4) * u
            for x in range(min(self.w, int(cx + 9 * u))):
                off = (x + .5 - cx) / half
                if abs(off) > 1:
                    continue
                if top <= y < bottom:
                    glass[y, x] = 1
                else:
                    metal[y, x] = np.array((150, 155, 175)) * (.95 - .6 * abs(off + .3))
        y0, x0 = top, max(0, int(cx - 7 * u))
        lava = Lava(int(14 * u), bottom - top, 1.5 * amount, seed)
        self.lamp = (glass, metal, lava, y0, x0)

    # ---------------------------------------------------------------- render
    def palette(self, t):
        if self.theme == "rainbow":
            return rainbow(t)
        if self.theme == "custom" and self.custom:
            return self.custom
        return THEMES.get(self.theme, THEMES["classic"])

    def render(self, t):
        t *= self.speed
        pal = self.palette(t)
        rgb = self.lava.colors(t, pal)
        m = self.mask[..., None]
        if self.style == "behind":
            dark = self.shade[..., None]
            out = rgb * (1 - dark) + self.text_color * m
        else:
            glow = np.array(pal[0], dtype=np.float32) * .75 + 22
            out = (rgb + glow * self.rim[..., None]) * m
        if self.lamp:
            glass, metal, lava, y0, x0 = self.lamp
            inner = np.zeros_like(out)
            c = lava.colors(t, pal)
            inner[y0:y0 + lava.h, x0:x0 + lava.w] = c
            out = np.maximum(out, metal) + inner * glass[..., None]
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
