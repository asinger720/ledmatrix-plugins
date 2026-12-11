"""
Surf Kid - scene renderer.

A kid paddles into a building wave, pops up and surfs it: carves up and down
the face, launches an air off the lip, gets barreled as the lip throws over
him and shoots out with the spit. Most rides end with a shaka as he rides off;
some end in a wipeout, with the board cartwheeling and the kid popping back up
to paddle away. Clouds, gulls and the far sea scroll past to sell the speed.

Pure Pillow + NumPy, no LEDMatrix imports, so it can be previewed anywhere.
Drawn at a 32px-tall design scale and doubled for 64px-tall panels.
"""

import math
import random

import numpy as np
from PIL import Image

CYCLE = 14.0  # seconds per ride at speed 1.0

# ---------------------------------------------------------------- sprites
# Facing right. h hair  S skin  e eye  R rash guard  B board shorts
STAND = [
    ".....hhh...",
    "....hhhhS..",
    "....hhSeS..",
    ".....SSS...",
    "...RRRRR...",
    "..SRRRRRR..",
    ".S..RRRR.SS",
    "S...BBBB...",
    "...BB..BB..",
    "..SS....SS.",
    ".SS......SS",
]
STAND_B = [  # arms shift while carving
    ".....hhh...",
    "....hhhhS..",
    "....hhSeS..",
    ".....SSS...",
    "...RRRRR.SS",
    "..SRRRRRS..",
    ".S..RRRR...",
    "S...BBBB...",
    "...BB..BB..",
    "..SS....SS.",
    ".SS......SS",
]
CROUCH = [
    ".....hhh...",
    "....hhhhS..",
    "....hhSeS..",
    ".....SSS...",
    "..SRRRRRSS.",
    ".S.RRRRR...",
    "...BBBBB...",
    "..BB...BB..",
    ".SS.....SS.",
]
SHAKA = [
    "..........S",
    ".....hhh.SS",
    "....hhhhSS.",
    "....hhSeS..",
    ".....SSSS..",
    "...RRRRR...",
    "..SRRRRR...",
    ".S..RRRR...",
    "....BBBB...",
    "...BB..BB..",
    "..SS....SS.",
    ".SS......SS",
]
PADDLE_A = [
    "........hhh.",
    "SSBBBRRRRhSe",
    "......S.....",
]
PADDLE_B = [
    "........hhh.",
    "SSBBBRRRRhSe",
    "..........S.",
]
HEAD = [  # popping up after a wipeout
    ".hhh.",
    "hhSeS",
    "S.S.S",
]
GULL_A = ["w...w", ".w.w.", "..w.."]
GULL_B = [".....", "wwwww", "..w.."]


def _smooth(a, b, x):
    if x <= a:
        return 0.0
    if x >= b:
        return 1.0
    u = (x - a) / (b - a)
    return u * u * (3 - 2 * u)


def _mix(c0, c1, f):
    return tuple(int(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))


def _cloud_band(L, h, y0, y1, n, rnd):
    a = np.zeros((h, L))
    xs = np.arange(L)
    for _ in range(n):
        cx, cy = rnd.uniform(0, L), rnd.uniform(y0, y1)
        rx, ry = rnd.uniform(5, 11), rnd.uniform(1.3, 2.4)
        dx = np.minimum(np.abs(xs - cx), L - np.abs(xs - cx))[None, :]
        dy = (np.arange(h) - cy)[:, None]
        a = np.maximum(a, 1 - (dx / rx) ** 2 - (dy / ry) ** 2)
    return np.clip(a * 2.2, 0, 1)


class SurfScene:
    """Deterministic, time-driven scene. Call render(t) with seconds elapsed."""

    def __init__(self, width, height, speed=1.0, sky="day", board_color=(255, 215, 40),
                 stripe_color=(230, 50, 50), shirt_color=(235, 55, 60),
                 shorts_color=(255, 150, 30), skin_color=(235, 180, 130),
                 hair_color=(110, 60, 25), show_gulls=True, wipeouts=True, seed=11):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.show_gulls = show_gulls
        self.wipeouts = wipeouts
        self.board = tuple(board_color)
        self.stripe = tuple(stripe_color)
        self.pal = {"h": tuple(hair_color), "S": tuple(skin_color), "e": (30, 20, 20),
                    "R": tuple(shirt_color), "B": tuple(shorts_color)}
        rnd = random.Random(seed)

        self.horizon = 11
        self.sea = self.dh - 6          # flat water line in the foreground
        self.amax = self.sea - 10       # tallest the wave gets (crest near the horizon)
        self.face_w = 16.0
        sunset = str(sky).lower() == "sunset"
        self.sunset = sunset

        ys = np.arange(self.dh)[:, None].astype(float)
        u = np.clip(ys / self.horizon, 0, 1)[..., None]
        if sunset:
            top, low = np.array([70, 40, 120]), np.array([255, 160, 90])
            far0, far1 = np.array([150, 100, 130]), np.array([40, 50, 110])
            self.sun = (int(self.dw * 0.80), self.horizon - 2, 4, (255, 220, 120))
            self.cloud_col = (255, 150, 160)
            self.water = ((40, 120, 150), (15, 40, 90), (255, 170, 120))
        else:
            top, low = np.array([30, 110, 225]), np.array([160, 215, 255])
            far0, far1 = np.array([80, 160, 220]), np.array([25, 85, 165])
            self.sun = (int(self.dw * 0.86), 4, 3, (255, 245, 170))
            self.cloud_col = (255, 255, 255)
            self.water = ((40, 175, 195), (10, 60, 125), (120, 235, 215))
        sky_c = top * (1 - u) + low * u
        f = np.clip((ys - self.horizon) / max(1, self.dh - self.horizon), 0, 1)[..., None]
        far = far0 * (1 - f) + far1 * f
        col = np.where((ys >= self.horizon)[..., None], far, sky_c)
        self.bg = np.repeat(col, self.dw, axis=1)

        # sun disc + glow, baked into the background
        sx, sy, sr, sc = self.sun
        xx = np.arange(self.dw)[None, :]
        d = np.sqrt((xx - sx) ** 2 + (ys - sy) ** 2)
        above = ys < self.horizon
        glow = np.clip(1 - d / 16, 0, 1) * above
        self.bg += glow[..., None] * np.array([70, 55, 20])
        self.bg[(d <= sr) & above] = sc
        self.bg = np.clip(self.bg, 0, 255)

        self.L = 256
        self.clouds_hi = _cloud_band(self.L, self.dh, 1.5, 4.5, 5, rnd)
        self.clouds_lo = _cloud_band(self.L, self.dh, 6, 9, 7, rnd)
        self.glints = [(rnd.uniform(0, 200), rnd.randrange(self.horizon + 1, self.sea - 1),
                        rnd.uniform(0.6, 1.0)) for _ in range(max(10, self.dw // 5))]
        self.gulls = [(rnd.uniform(0, 300), rnd.uniform(2, self.horizon - 4),
                       rnd.uniform(4, 7), rnd.uniform(0, 6)) for _ in range(3)]
        self.X = np.arange(self.dw, dtype=float)
        self.Y = np.arange(self.dh, dtype=float)[:, None]

    # ------------------------------------------------------------ the wave
    def _wave(self, tc):
        """Amplitude, crest x, lip progress, how broken it is (0..1), collapse."""
        a_small = 4.0
        grow = _smooth(0.0, 2.8, tc)
        collapse = _smooth(10.8, 13.2, tc)
        amp = a_small + (self.amax - a_small) * grow
        amp = amp - (amp - a_small) * collapse
        xc = self.dw * 0.40 + math.sin(tc * 0.5) * 2.0
        lip = _smooth(6.3, 7.2, tc)
        broke = _smooth(7.0, 9.0, tc)
        return amp, xc, lip, broke, collapse

    def _surface(self, x, amp, xc):
        """Water surface height (y, down is +) at x; works on floats or arrays."""
        u = np.asarray(x, dtype=float) - xc
        back = np.exp(-(u / 24.0) ** 2)
        fw = self.face_w
        front = np.where(u < fw, (1 - np.clip(u, 0, fw) / fw) ** 2, 0.0)
        g = np.where(u < 0, back, front)
        return self.sea - amp * g

    def _ys(self, x, amp, xc):
        return float(self._surface(x, amp, xc))

    def _slope(self, x, amp, xc):
        return (self._ys(x + 1, amp, xc) - self._ys(x - 1, amp, xc)) / 2.0

    def _lip_pts(self, amp, xc, lip):
        """Bezier from the crest out and down to where the lip lands."""
        reach = 15.0 * (amp / self.amax) * lip
        if reach < 1.0:
            return [], xc
        y0 = self._ys(xc, amp, xc)
        tip_x = xc + reach
        land = self._ys(xc + 15.0 * amp / self.amax, amp, xc)
        tip_y = y0 - 1 + (land - y0 + 1) * lip ** 2
        cx, cy = xc + reach * 0.75, y0 - 2.5
        pts = []
        for i in range(41):
            s = i / 40.0
            x = (1 - s) ** 2 * xc + 2 * (1 - s) * s * cx + s * s * tip_x
            y = (1 - s) ** 2 * y0 + 2 * (1 - s) * s * cy + s * s * tip_y
            pts.append((x, y, s))
        return pts, tip_x

    # ---------------------------------------------------------- the surfer
    def _rider(self, tc, n, amp, xc):
        """Where the kid is and what he's doing this frame."""
        wipe = self.wipeouts and n % 3 == 2
        air = n % 2 == 0
        fw = self.face_w

        def on_face(s):
            return xc + 2 + (1 - s) * (fw + 1)

        st = {"mode": "stand", "x": 0.0, "lift": 0.0, "tilt": None, "sprite": STAND}
        if tc < 2.6:  # paddle in from the left
            p = _smooth(0.0, 2.6, tc)
            st.update(mode="paddle", x=-14 + (on_face(0.45) + 14) * p,
                      sprite=PADDLE_A if int(tc * 5) % 2 else PADDLE_B)
        elif tc < 3.1:  # pop up
            st.update(x=on_face(0.45), sprite=CROUCH if tc < 2.9 else STAND)
        elif tc < 5.0 or (not air and tc < 6.2):  # carving
            ph = (tc - 3.1) / 2.0 * 2 * math.pi
            s = 0.5 - 0.42 * math.cos(ph)
            st.update(x=on_face(s), sprite=STAND if math.sin(ph) > 0 else STAND_B)
        elif tc < 6.2:  # air off the lip
            tau = tc - 5.0
            if tau < 0.25:
                s = 0.84 + 0.16 * (tau / 0.25)
                st.update(x=on_face(s), sprite=CROUCH)
            else:
                a = tau - 0.25
                x0 = on_face(1.0)
                y0 = self._ys(x0, amp, xc)
                x = x0 + 9 * a
                y = y0 - (22 * a - 24 * a * a)
                ys = self._ys(x, amp, xc)
                if y < ys:
                    st.update(mode="air", x=x, lift=ys - y, tilt=-0.9 + 1.8 * a,
                              sprite=CROUCH if a < 0.6 else STAND)
                else:
                    st.update(x=x, sprite=CROUCH)
        elif tc < 7.6:  # set up in the tube
            p = _smooth(6.2, 7.0, tc)
            st.update(x=on_face(0.5 + 0.15 * p), sprite=CROUCH if p > 0.5 else STAND)
        elif not wipe:
            if tc < 8.6:  # shoot out with the spit
                p = _smooth(7.6, 8.5, tc)
                st.update(x=on_face(0.65) + 12 * p, sprite=CROUCH if p < 0.6 else STAND)
            elif tc < 10.6:  # carve the shoulder
                ph = (tc - 8.6) / 1.6 * 2 * math.pi
                base = on_face(0.65) + 12
                st.update(x=base + 2 * math.sin(ph),
                          sprite=STAND if math.sin(ph) > 0 else STAND_B)
            else:  # ride off throwing a shaka
                p = _smooth(10.6, 13.0, tc)
                st.update(x=on_face(0.65) + 12 + (self.dw + 16 - on_face(0.65) - 12) * p,
                          sprite=SHAKA)
        else:
            x0 = on_face(0.65)
            if tc < 8.0:  # too deep: the lip catches him
                p = _smooth(7.6, 8.0, tc)
                st.update(x=x0 + 3 * p, sprite=CROUCH)
            elif tc < 8.6:  # tumbling in the whitewater
                st.update(mode="tumble", x=x0 + 3 - 6 * (tc - 8.0), lift=(tc - 8.0) * 8)
            elif tc < 10.4:
                st.update(mode="under", x=x0 + 1)
            elif tc < 11.2:
                st.update(mode="head", x=x0 + 1)
            else:
                p = _smooth(11.2, 13.4, tc)
                st.update(mode="paddle", x=x0 + 6 + (self.dw + 16 - x0 - 6) * p,
                          sprite=PADDLE_A if int(tc * 5) % 2 else PADDLE_B)
        return st

    # --------------------------------------------------------------- draw
    def _put(self, px, x, y, c, a=1.0):
        X, Y = int(round(x)), int(round(y))
        if 0 <= X < self.dw and 0 <= Y < self.dh:
            if a >= 1.0:
                px[X, Y] = c
            else:
                q = px[X, Y]
                px[X, Y] = _mix(q, c, a)

    def _blit(self, px, art, x0, y0, pal, flip_v=False):
        x0, y0 = int(round(x0)), int(round(y0))
        rows = art[::-1] if flip_v else art
        for yy, row in enumerate(rows):
            for xx, ch in enumerate(row):
                if ch != ".":
                    self._put(px, x0 + xx, y0 + yy, pal[ch])

    def _board(self, px, cx, cy, slope, length=13):
        slope = max(-1.3, min(1.3, slope))
        n = math.hypot(1, slope)
        dx, dy = 1 / n, slope / n
        for i in range(length):
            o = i - (length - 1) / 2
            x, y = cx + o * dx, cy + o * dy
            c = self.stripe if abs(o) < 0.6 else self.board
            if i == length - 1:
                c = _mix(self.board, (255, 255, 255), 0.4)  # nose
            self._put(px, x, y, c)
            if 1 <= i <= length - 3:
                self._put(px, x, y + 1, _mix(self.board, (0, 0, 0), 0.45))

    def _burst(self, px, x0, y0, age, seed, n=12, vx=(-12, 12), vy=(-22, -6),
               life=0.9, color=(240, 250, 255)):
        if age < 0 or age > life:
            return
        rnd = random.Random(seed)
        for _ in range(n):
            ax, ay = rnd.uniform(*vx), rnd.uniform(*vy)
            x = x0 + ax * age
            y = y0 + ay * age + 30 * age * age
            self._put(px, x, y, color, 1 - age / life)

    def render(self, t):
        t *= self.speed
        n = int(t // CYCLE)
        tc = t % CYCLE
        amp, xc, lip, broke, collapse = self._wave(tc)
        frame = self.bg.copy()
        X, Y = self.X, self.Y

        # clouds drift (camera tracks the rider to the right)
        for band, spd in ((self.clouds_hi, 1.5), (self.clouds_lo, 3.0)):
            cols = (np.arange(self.dw) + int(t * spd)) % self.L
            a = band[:, cols][..., None] * 0.85
            frame = frame * (1 - a) + np.array(self.cloud_col) * a

        # foreground water
        ys = self._surface(X, amp, xc)
        d = Y - ys[None, :]
        wet = d >= 0
        face, deep, glow = self.water
        depth = np.clip(d / 7.0, 0, 1)[..., None]
        col = np.array(face) * (1 - depth) + np.array(deep) * depth
        hgt = np.clip((self.sea - Y) / max(amp, 1.0), 0, 1) * np.clip((X[None, :] - xc + 14) / 14, 0, 1)
        col = col * (1 - hgt[..., None] * 0.55) + np.array(glow) * hgt[..., None] * 0.55
        streak = (np.sin(0.5 * X[None, :] + 1.7 * d - t * 5.0) > 0.93) & (d > 1.2)
        col = np.where(streak[..., None], col * 0.7 + 255 * 0.3, col)
        col = np.where((d < 1)[..., None], np.array([205, 245, 245]), col)
        frame = np.where(wet[..., None], col, frame)

        # tube: the hollow under the lip
        pts, tip_x = self._lip_pts(amp, xc, lip)
        fade = 1 - collapse
        if pts and fade > 0.05:
            lo = {}
            for (x, y, s) in pts:
                xi = int(round(x))
                lo[xi] = max(lo.get(xi, -99), y + (2.5 - s) * 0.9)
            for xi, yl in lo.items():
                if xc + 1 <= xi <= tip_x - 1 and 0 <= xi < self.dw:
                    y_a, y_b = int(math.ceil(yl)), int(ys[xi])
                    for yy in range(max(0, y_a), min(self.dh, y_b)):
                        f = (yy - y_a) / max(1, y_b - y_a)
                        c = np.array(face) * 0.45 * (1 - f) + np.array(deep) * 0.8 * f
                        frame[yy, xi] = frame[yy, xi] * (1 - fade) + c * fade

        # whitewater: churn behind the break, spreading as the wave dies
        foam_l = xc - 4 - 26 * broke - self.dw * collapse
        foam_r = (tip_x if pts else xc) + 2 + self.dw * collapse * 0.6
        hsh = np.sin(X[None, :] * 12.9898 + Y * 78.233 + math.floor(t * 9) * 37.719) * 43758.5453
        hsh = hsh - np.floor(hsh)
        strength = max(broke, collapse * 0.8)
        band = (X[None, :] >= foam_l) & (X[None, :] <= foam_r)
        top = band & (d >= -1.5) & (d < 2.5) & (hsh < 0.75 * strength)
        low = band & (d >= 2.5) & (d < 5.5) & (hsh < 0.35 * strength)
        frame = np.where(top[..., None], np.array([240, 250, 255]), frame)
        frame = np.where(low[..., None], np.array([175, 220, 235]), frame)
        if collapse > 0.85:  # foam thins out before the next swell
            thin = (d >= -1) & (d < 1.5) & (hsh < (1.0 - collapse) * 3)
            frame = np.where(thin[..., None], np.array([220, 240, 250]), frame)

        img = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), "RGB")
        px = img.load()

        # far-sea glints and a sun path
        for (gx, gy, b) in self.glints:
            x = (gx - t * (3 + (gy - self.horizon) * 0.8)) % (self.dw + 20) - 10
            if gy < self._ys(x, amp, xc):
                self._put(px, x, gy, (230, 245, 255), b * 0.8)
                self._put(px, x + 1, gy, (230, 245, 255), b * 0.5)
        sx = self.sun[0]
        for yy in range(self.horizon + 1, self.sea):
            w = max(0, 3 - (yy - self.horizon) // 3)
            for dx in range(-w, w + 1):
                if (dx + yy + int(t * 4)) % 3 == 0:
                    x = sx + dx + int(math.sin(t * 2 + yy) * 1.2)
                    if yy < self._ys(x, amp, xc):
                        self._put(px, x, yy, self.sun[3], 0.6)

        # gulls
        if self.show_gulls:
            for (gx, gy, gs, gp) in self.gulls:
                x = (gx - t * gs) % (self.dw + 30) - 10
                y = gy + math.sin(t * 1.1 + gp) * 1.2
                art = GULL_A if int(t * 3 + gp) % 2 else GULL_B
                c = (40, 40, 60) if self.sunset else (250, 250, 250)
                self._blit(px, art, x, y, {"w": c})

        # surfer
        st = self._rider(tc, n, amp, xc)
        x = st["x"]
        mode = st["mode"]
        ysx = self._ys(x, amp, xc) if -20 < x < self.dw + 20 else self.sea
        slope = self._slope(x, amp, xc)
        if mode in ("stand", "air"):
            by = ysx - 1 - st["lift"]
            tilt = st["tilt"] if st["tilt"] is not None else slope
            # wake/spray off the tail while carving on the face
            if mode == "stand" and tc > 3.1:
                for i in range(4):
                    age = (t * 3 + i / 4) % 1.0
                    self._put(px, x - 6 - age * 6, ysx - 1 - age * 3 + age * age * 4,
                              (240, 250, 255), 1 - age)
            self._board(px, x, by, tilt)
            art = st["sprite"]
            self._blit(px, art, x - 5, by - len(art), self.pal)
        elif mode == "paddle":
            by = ysx - 1 + math.sin(t * 5) * 0.4
            self._board(px, x + 1, by, slope)
            art = st["sprite"]
            self._blit(px, art, x - 5, by - len(art) + 1, self.pal)
            for i in range(3):  # little splashes from the arms
                age = (t * 2.5 + i / 3) % 1.0
                self._put(px, x + 2 - age * 5, ysx - 1 - age * 2, (240, 250, 255), 1 - age)
        elif mode == "tumble":
            art = CROUCH if int(tc * 8) % 2 else STAND
            self._blit(px, art, x - 5, ysx - len(art) + st["lift"] - 2, self.pal,
                       flip_v=int(tc * 8) % 2 == 0)
        elif mode == "head":
            self._blit(px, HEAD, x - 2, ysx - 2, self.pal)
        # board cartwheeling and floating after a wipeout
        if mode in ("tumble", "under", "head"):
            a = tc - 8.0
            bx0 = self.face_w * 0.35 + xc + 2 + 3
            if a < 0.9:
                bx = bx0 + 8 * a
                by = self._ys(bx0, amp, xc) - (26 * a - 28 * a * a)
                ang = a * 9.0
                length = 13
                for i in range(length):
                    o = i - (length - 1) / 2
                    self._put(px, bx + o * math.cos(ang), by + o * math.sin(ang) * 0.9,
                              self.stripe if abs(o) < 0.6 else self.board)
            else:
                bx = bx0 + 8 * 0.9
                self._board(px, bx, self._ys(bx, amp, xc) - 0.5 + math.sin(t * 4) * 0.4,
                            self._slope(bx, amp, xc))

        # the lip, drawn over the rider so he disappears behind the curtain
        if pts and fade > 0.05:
            for (lx, ly, s) in pts:
                thick = 3.0 - 1.6 * s
                for j in range(int(math.ceil(thick))):
                    c = glow if j else (225, 250, 250)
                    self._put(px, lx, ly + j, c, fade)
            # feathering spray off the crest as it pitches
            if lip < 1:
                for i in range(5):
                    age = (t * 4 + i / 5) % 1.0
                    self._put(px, xc - 1 - age * 4 + i, self._ys(xc, amp, xc) - 1 - age * 3,
                              (240, 250, 255), (1 - age) * 0.8)

        # splashes
        land = xc + 15.0 * amp / self.amax
        self._burst(px, land, self._ys(land, amp, xc), tc - 7.15, seed=n * 7 + 1, n=14)
        if not (self.wipeouts and n % 3 == 2):
            # spit blowing out of the tube behind him
            self._burst(px, land - 1, self._ys(land, amp, xc) - 3, tc - 8.1, seed=n * 7 + 2,
                        n=18, vx=(10, 30), vy=(-10, 2), life=0.7)
            if n % 2 == 0:  # landing the air
                x0 = xc + 2 + 9 * 0.8
                self._burst(px, x0, self._ys(x0, amp, xc), tc - 6.0, seed=n * 7 + 3, n=10)
        else:
            x0 = xc + 2 + 0.35 * (self.face_w + 1) + 3
            self._burst(px, x0, self._ys(x0, amp, xc), tc - 8.0, seed=n * 7 + 4, n=36,
                        vx=(-20, 20), vy=(-34, -10), life=1.1)
            self._burst(px, x0 + 3, self._ys(x0 + 3, amp, xc), tc - 10.4, seed=n * 7 + 5,
                        n=8, vy=(-12, -4), life=0.6)

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
