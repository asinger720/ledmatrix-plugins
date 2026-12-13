"""Strike Cam: a bowling throw seen from inside the ball.

The camera rides the ball: laid down past the foul line, rolling over the
boards, dots and arrows, hooking into the pocket in slow motion and blasting
the pins, or sliding into the gutter. Leftover pins get a second ball.

The lane, gutters, neighbouring lanes and the pit are ray-cast per pixel with
numpy (a camera ~11 cm off the floor); pins are drawn as polygons from a pin
profile, so they grow from specks at 60 ft to filling the panel at impact.
"""

import math
import random

import numpy as np
from PIL import Image, ImageDraw

from strike_font import draw_text, text_width

# ---- lane geometry (metres, Z = distance past the foul line)
LANE_HALF = 0.53          # 41.5 in lane
GUTTER = 0.24
PITCH = 2 * (LANE_HALF + GUTTER) + 0.25   # lane + gutters + capping
BOARD = 2 * LANE_HALF / 39
HEAD_Z = 18.29            # 60 ft to the head pin
ROW_DZ = 0.2639
DECK_START = 17.75
DECK_END = 19.45
WALL_Z = 19.95
BALL_R = 0.109
PIN_H = 0.38
HIT_Z = HEAD_Z - BALL_R - 0.06

PINS = {1: (0.0, 0), 2: (-0.1524, 1), 3: (0.1524, 1), 4: (-0.3048, 2),
        5: (0.0, 2), 6: (0.3048, 2), 7: (-0.4572, 3), 8: (-0.1524, 3),
        9: (0.1524, 3), 10: (0.4572, 3)}
PIN_POS = {n: (x, HEAD_Z + r * ROW_DZ) for n, (x, r) in PINS.items()}

# pin outline: (height fraction, radius m)
PROFILE = [(0.0, 0.026), (0.08, 0.045), (0.22, 0.060), (0.38, 0.055),
           (0.55, 0.036), (0.66, 0.023), (0.74, 0.026), (0.86, 0.032),
           (0.95, 0.025), (1.0, 0.0)]

WOOD = np.array([214, 150, 78], np.float32)
DECK = np.array([235, 196, 140], np.float32)
APPROACH = np.array([186, 128, 66], np.float32)
GUTTER_C = np.array([34, 36, 46], np.float32)
CAPPING = np.array([70, 74, 92], np.float32)

GOLD = (255, 210, 40)
WHITE = (255, 255, 255)
RED = (230, 30, 40)
CYAN = (40, 220, 255)
PINK = (255, 60, 200)


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _smooth_path(u, x0, xm, x1):
    """Quadratic Bezier: out toward the boards, then hooking back."""
    return (1 - u) ** 2 * x0 + 2 * u * (1 - u) * xm + u * u * x1


def _dpath(u, x0, xm, x1):
    return 2 * (1 - u) * (xm - x0) + 2 * u * (x1 - xm)


class StrikeScene:

    def __init__(self, width, height, speed=1.0, show_hud=True, seed=None):
        self.w, self.h = width, height
        self.s = height / 32.0
        self.speed = max(0.1, float(speed))
        self.show_hud = show_hud
        self.f = 110.0 * self.s
        self.cx = width / 2.0
        self.yh = 7.0 * self.s
        self.rng = random.Random(seed)
        self.balls = []          # planned throws, appended as time goes on
        self.frame_no = 0
        self.streak = 0

        ys = np.arange(height, dtype=np.float32) + 0.5
        xs = np.arange(width, dtype=np.float32) + 0.5
        self.sx = (xs[None, :] - self.cx) / self.f          # (1, W)
        self.ys = ys[:, None]
        self.yh0 = self.yh
        # per-board shade (39 boards), stable
        r = random.Random(7)
        self.board_tone = np.array([1.0 + r.uniform(-0.07, 0.07) for _ in range(64)], np.float32)
        # stars on the masking unit
        self.star_seed = np.array([r.random() for _ in range(997)], np.float32)

    # ------------------------------------------------------------ planning
    def _plan_frame(self):
        """One bowling frame: one or two balls with outcomes."""
        rnd = self.rng
        self.frame_no = self.frame_no % 10 + 1
        r = rnd.random()
        if r < 0.45:
            first = ("strike", set())
        elif r < 0.75:
            first = ("count", {rnd.choice([10, 10, 10, 7, 7, 4, 6, 8, 9])})
        elif r < 0.85:
            first = ("count", set(rnd.choice([(4, 7), (6, 10), (2, 8), (3, 9), (5, 9)])))
        elif r < 0.93:
            first = ("split", {7, 10})
        else:
            first = ("gutter", set(PINS))
        balls = [self._ball(1, set(PINS), first[0], first[1])]
        if first[0] != "strike":
            left = first[1]
            if first[0] == "split":
                p = rnd.random()
                after = set() if p < 0.12 else ({7} if p < 0.6 else {7, 10})
            else:
                after = set() if rnd.random() < 0.72 else set(left)
                if after and first[0] == "gutter":
                    after = {rnd.choice([10, 7, 4, 6])}
                if after and len(left) > 1 and rnd.random() < 0.5:
                    after = {sorted(left)[0]}
            balls.append(self._ball(2, left, "second", after))
        return balls

    def _ball(self, n, standing, kind, left):
        """A single throw: path, timing and which pins fall."""
        rnd = self.rng
        knocked = sorted(set(standing) - set(left))
        b = {"n": n, "frame": self.frame_no, "standing": sorted(standing),
             "knocked": knocked, "left": sorted(left), "kind": kind, "miss": False}
        if kind == "gutter":
            b.update(x0=0.30, xm=0.95, x1=0.68, gutter=True)
        else:
            b["gutter"] = False
            if knocked:
                xs = [PIN_POS[p][0] for p in knocked]
                if kind == "strike" or (kind == "second" and len(knocked) == 10):
                    tx = 0.065
                elif kind == "split":
                    tx = 0.0
                elif kind == "count":
                    tx = {10: 0.095, 7: 0.035, 4: 0.12, 6: 0.02, 8: 0.075, 9: 0.05}.get(
                        sorted(left)[0] if len(left) == 1 else 0, 0.07)
                    if len(left) > 1:
                        tx = 0.11 if min(left) in (4, 2) else 0.02
                else:  # pickup
                    tx = sum(xs) / len(xs)
                    if len(knocked) == 1:
                        tx = xs[0]
                b.update(x0=0.28 if tx > -0.2 else 0.05, xm=tx + 0.32, x1=tx)
                if kind == "second" and tx < -0.2:
                    b.update(x0=-0.05, xm=tx + 0.15)
                first_z = min(PIN_POS[p][1] for p in knocked)
                b["hit_z"] = first_z - BALL_R - 0.06
            else:  # missed the leftover pins entirely
                xs = [PIN_POS[p][0] for p in standing]
                tx = sum(xs) / len(xs)
                side = 0.27 if tx < 0.1 else -0.27
                if abs(tx + side) > 0.48:
                    side = -side
                b.update(x0=0.25, xm=tx + side + 0.2, x1=tx + side, miss=True)
                b["hit_z"] = None
        # pin flight: velocity, delay and spin for every pin that falls
        bx = b["x1"]
        fly = {}
        for p in knocked:
            px_, pz = PIN_POS[p]
            lat = px_ - bx
            delay = max(0.0, (pz - HEAD_Z) * 0.35 + abs(lat) * 0.15 + rnd.uniform(0, 0.04))
            vx = (1.0 if lat >= 0 else -1.0) * rnd.uniform(1.2, 2.8) + lat * 3.0
            fly[p] = dict(delay=delay, vx=vx, vy=rnd.uniform(0.5, 1.9),
                          vz=rnd.uniform(2.0, 4.5), spin=rnd.choice([-1, 1]) * rnd.uniform(5, 14),
                          tip=rnd.uniform(1.5, 5.0))
        b["fly"] = fly
        # timings (seconds)
        b["t_release"] = 0.7
        b["t_slow"] = 3.3
        b["t_hit"] = 4.6
        b["dur"] = 7.6 if knocked or kind == "gutter" else 6.4
        return b

    def _ball_at(self, t):
        start = 0.0
        i = 0
        while True:
            if i >= len(self.balls):
                self.balls.extend(self._with_labels(self._plan_frame()))
            b = self.balls[i]
            if t < start + b["dur"]:
                return b, t - start
            start += b["dur"]
            i += 1
            if i > 40:              # keep the list short on long runs
                drop = self.balls[:20]
                self.balls = self.balls[20:]
                i -= 20
                # time already consumed is folded into a base offset
                self._base = getattr(self, "_base", 0.0) + sum(x["dur"] for x in drop)
                start -= sum(x["dur"] for x in drop)

    def _with_labels(self, balls):
        for b in balls:
            down_total = 10 - len(b["left"])
            if b["kind"] == "strike":
                self.streak += 1
                b["label"] = {1: "STRIKE!", 2: "DOUBLE!", 3: "TURKEY!"}.get(self.streak, "STRIKE!")
                b["color"] = GOLD
            elif b["kind"] == "gutter":
                self.streak = 0
                b["label"], b["color"] = "GUTTER!", (150, 150, 170)
            elif b["kind"] == "split":
                self.streak = 0
                b["label"], b["color"] = "SPLIT!", PINK
            elif b["kind"] == "count":
                self.streak = 0
                b["label"], b["color"] = "%d PINS" % down_total, CYAN
            else:
                if not b["left"]:
                    b["label"], b["color"] = "SPARE!", CYAN
                else:
                    b["label"], b["color"] = "OPEN %d" % down_total, (200, 200, 210)
        return balls

    # ------------------------------------------------------------- camera
    def _camera(self, b, c):
        """Camera X, Z, height and yaw at c seconds into a throw."""
        tr, ts, th = b["t_release"], b["t_slow"], b["t_hit"]
        hit_z = b.get("hit_z") or HIT_Z
        z_slow = hit_z - 1.5
        if c < tr:                      # carried, then laid down past the line
            u = _ease(c / tr)
            z = -1.3 + 1.6 * u
            h = 0.55 - 0.44 * u
        elif c < ts:
            u = (c - tr) / (ts - tr)
            z = 0.3 + (z_slow - 0.3) * u
            h = BALL_R
            if c - tr < 0.25:           # thump on the lane
                h += 0.03 * math.sin((c - tr) / 0.25 * math.pi) * (1 - (c - tr) / 0.25)
        elif c < th or b["miss"] or b["gutter"]:
            u = (c - ts) / (th - ts)
            if b["miss"] or b["gutter"]:
                z = z_slow + 1.5 * u if c < th else hit_z + (c - th) * 1.6
            else:
                z = z_slow + 1.5 * (1 - (1 - u) ** 1.6)
            h = BALL_R
        else:                           # after impact: deflect and stop
            u = min(1.0, (c - th) / 0.7)
            z = hit_z + 0.12 * (1 - (1 - u) ** 2)
            h = BALL_R
        L = hit_z
        uu = max(0.0, min(1.0, (z - 0.0) / L))
        x = _smooth_path(uu, b["x0"], b["xm"], b["x1"])
        yaw = _dpath(uu, b["x0"], b["xm"], b["x1"]) / L
        if z > L:                       # past the hit point: deflect outward
            k = z - L
            x = b["x1"] + k * (0.5 if b["x1"] >= 0 else -0.5) * (0 if b["miss"] or b["gutter"] else 1)
            yaw *= 0.5
        if b["gutter"]:
            x = min(x, 0.70)
            if abs(x) > LANE_HALF + 0.04:
                h = 0.06
                yaw *= 0.2
        return x, z, h, yaw

    # ------------------------------------------------------------- world
    def _floor(self, xc, zc, h, yaw):
        H, W = self.h, self.w
        img = np.zeros((H, W, 3), np.float32)
        dy = self.ys - self.yh
        below = dy > 0.05
        d = np.where(below, self.f * h / np.maximum(dy, 0.05), 1e6)          # (H,1)
        X = xc + (self.sx + yaw) * d                                        # (H,W)
        Z = zc + d * np.ones_like(X)
        lane_k = np.round(X / PITCH)
        local = X - lane_k * PITCH
        al = np.abs(local)
        on_lane = al <= LANE_HALF
        in_gutter = (al > LANE_HALF) & (al <= LANE_HALF + GUTTER)
        board = np.clip(((local + LANE_HALF) / BOARD).astype(np.int32), 0, 63)
        tone = self.board_tone[board]
        bw_px = self.f * BOARD / np.maximum(d, 1e-3)
        tone = 1.0 + (tone - 1.0) * np.clip(bw_px - 0.4, 0, 1)
        base = np.where((Z < 0)[..., None], APPROACH, np.where((Z > DECK_START)[..., None], DECK, WOOD))
        col = base * tone[..., None]
        # oil sheen: overhead lights reflected in the lane, sweeping toward us
        sheen = np.clip(1 - np.abs(((Z - 1.2) % 3.0) - 1.5) / 0.35, 0, 1) * (Z > 0) * (Z < DECK_START)
        col = col + sheen[..., None] * 55
        # markings: dots at 7 ft, arrows ~13-16 ft, range finders 40-50 ft, foul line
        bx = (local + LANE_HALF) / BOARD
        mark = np.zeros_like(Z, bool)
        for bd in (3, 5, 8, 11, 14, 25, 28, 31, 34, 36):
            mark |= ((bx - bd) ** 2 * BOARD * BOARD + (Z - 2.13) ** 2 < 0.018 ** 2 * 4)
        for i, bd in enumerate((5, 10, 15, 20, 25, 30, 35)):
            tip = 4.0 + (3 - abs(i - 3)) * 0.30
            v = (tip - Z) / 0.32
            mark |= (v > 0) & (v < 1) & (np.abs(bx - bd) < 0.15 + v * 0.9)
        for bd in (10, 30):
            mark |= (np.abs(bx - bd) < 0.2) & (Z > 12.2) & (Z < 13.7)
        mark |= (np.abs(Z) < 0.025)
        col = np.where((mark & on_lane & (Z > -0.05))[..., None], np.array([60, 30, 20], np.float32), col)
        # gutters and capping between lanes
        gshade = 0.7 + 0.6 * np.abs((al - LANE_HALF - GUTTER / 2) / (GUTTER / 2))
        col = np.where(in_gutter[..., None], GUTTER_C * gshade[..., None], col)
        col = np.where((~on_lane & ~in_gutter)[..., None], CAPPING, col)
        # neighbours dimmer; far lane slightly darker toward the horizon
        col = col * np.where(lane_k == 0, 1.0, 0.55)[..., None]
        fog = np.clip(1.0 - (d - 4.0) / 60.0, 0.75, 1.0)
        col = col * fog[..., None]
        # the pit beyond the pin deck
        pit = (Z > DECK_END)
        col = np.where(pit[..., None], np.array([6, 6, 10], np.float32), col)
        img[:] = col * below[..., None]

        # above the horizon: back wall (pit curtain, masking unit, ceiling)
        dw = max(0.05, WALL_Z - zc)
        Yw = h + (-dy) / self.f * dw                                        # (H,1)
        Xw = xc + (self.sx + yaw) * dw
        wall = np.zeros((H, W, 3), np.float32)
        wall[:] = (10, 10, 22)
        mask_band = (Yw > 0.70) & (Yw < 1.40)
        mb = np.broadcast_to(mask_band, (H, W))
        grad = np.clip((Yw - 0.70) / 0.70, 0, 1)
        unit = np.stack([20 + 40 * grad, 18 + 0 * grad, 70 + 50 * grad], -1) * np.ones((1, W, 1))
        # neon lines and a star field that scales as we approach
        unit = np.where((np.abs(Yw - 0.78) < 0.022)[..., None] * np.ones((1, W, 1), bool), np.array(PINK, np.float32), unit)
        unit = np.where((np.abs(Yw - 1.32) < 0.022)[..., None] * np.ones((1, W, 1), bool), np.array(CYAN, np.float32), unit)
        cell = ((np.floor(Xw * 14) * 31 + np.floor(Yw * 14) * 17).astype(np.int64)) % 997
        star = self.star_seed[cell] > 0.93
        unit = np.where(star[..., None], np.array([255, 240, 160], np.float32), unit)
        wall = np.where(mb[..., None], unit, wall)
        curtain = np.broadcast_to(Yw <= 0.70, (H, W))
        wall = np.where(curtain[..., None], np.array([4, 4, 8], np.float32), wall)
        img = np.where(below[..., None] * np.ones((1, W, 1), bool), img, wall)
        return img

    # --------------------------------------------------------------- pins
    def _pin_poly(self, xc, zc, h, yaw, X, Y, Z, tilt, lean):
        d = Z - zc
        if d < 0.10:
            return None
        sc = self.f / d
        bx = self.cx + ((X - xc) / d - yaw) * self.f
        by = self.yh + (h - Y) * sc
        hgt = PIN_H * sc * max(0.15, math.cos(lean))
        ct, st = math.cos(tilt), math.sin(tilt)
        left, right = [], []
        for fz, r in PROFILE:
            for sgn, out in ((-1, left), (1, right)):
                px_ = sgn * r * sc
                py_ = -fz * hgt
                out.append((bx + px_ * ct - py_ * st, by + px_ * st + py_ * ct))
        return left, right, sc, (bx, by, hgt, ct, st)

    def _draw_pin(self, draw, poly, wobble=0.0):
        left, right, sc, (bx, by, hgt, ct, st) = poly
        if hgt < 2.2:                    # a speck at the far end
            draw.line([(bx, by), (bx - st * hgt, by - ct * hgt)], fill=(235, 235, 240))
            return
        outline = left + right[::-1]
        draw.polygon(outline, fill=(245, 245, 248))
        # shaded right half
        mid = [((l[0] + r[0]) / 2 + (r[0] - l[0]) * 0.18, (l[1] + r[1]) / 2) for l, r in zip(left, right)]
        draw.polygon(mid + right[::-1], fill=(196, 198, 210))
        if hgt >= 6:                     # red neck stripes
            for f0, f1 in ((0.60, 0.635), (0.665, 0.70)):
                pts = []
                for fz in (f0, f1):
                    r = self._radius(fz) * sc
                    py_ = -fz * hgt
                    pts.append((bx + -r * ct - py_ * st, by + -r * st + py_ * ct))
                    pts.append((bx + r * ct - py_ * st, by + r * st + py_ * ct))
                draw.polygon([pts[0], pts[1], pts[3], pts[2]], fill=RED)

    @staticmethod
    def _radius(fz):
        for (a, ra), (b, rb) in zip(PROFILE, PROFILE[1:]):
            if a <= fz <= b:
                return ra + (rb - ra) * (fz - a) / (b - a)
        return 0.0

    def _pins(self, b, c, xc, zc, h, yaw):
        """Every visible pin as (distance, poly)."""
        out = []
        th = b["t_hit"]
        hit = b.get("hit_z") is not None and not b["gutter"]
        for p in b["standing"]:
            X, Z = PIN_POS[p]
            Y, tilt, lean = 0.0, 0.0, 0.0
            if hit and p in b["fly"] and c >= th:
                fl = b["fly"][p]
                # slow motion for the first moments of the blast
                raw = c - th - fl["delay"]
                if raw > 0:
                    tau = raw * 0.6 if raw < 0.6 else 0.6 * 0.6 + (raw - 0.6)
                    X += fl["vx"] * tau
                    Z += fl["vz"] * tau
                    Y = fl["vy"] * tau - 4.9 * tau * tau
                    if Z < DECK_END:
                        Y = max(0.0, Y)
                    elif Y < -0.6:
                        continue
                    tilt = fl["spin"] * tau * 0.3
                    lean = min(1.45, fl["tip"] * tau)
            elif hit and c >= th and p in b["left"]:
                k = max(0.0, c - th - 0.15)
                tilt = 0.12 * math.sin(k * 11) * math.exp(-k * 1.6)
            poly = self._pin_poly(xc, zc, h, yaw, X, Y, Z, tilt, lean)
            if poly:
                out.append((Z - zc, poly))
        out.sort(key=lambda e: -e[0])
        return out

    # --------------------------------------------------------------- HUD
    def _pin_chart(self, img, b, c, x0, y0):
        px = img.load()
        th = b["t_hit"]
        down = set(b["knocked"]) if c > th + 0.8 else set()
        gone = set(PINS) - set(b["standing"])
        rows = [(7, 8, 9, 10), (4, 5, 6), (2, 3), (1,)]
        for ri, row in enumerate(rows):
            for i, p in enumerate(row):
                x = x0 + ri + i * 2
                y = y0 + ri * 2
                lit = p not in down and p not in gone
                col = WHITE if lit else (50, 50, 70)
                if 0 <= x < self.w and 0 <= y < self.h:
                    px[x, y] = col

    # ------------------------------------------------------------ render
    def render(self, t):
        t *= self.speed
        b, c = self._ball_at(t)
        xc, zc, h, yaw = self._camera(b, c)
        th = b["t_hit"]
        # tilt up to frame the pins as we close in, back down for the result
        up = _ease((c - b["t_slow"] + 0.4) / 1.0) if not (b["miss"] or b["gutter"]) else 0.0
        if c > th + 1.6:
            up *= 1 - _ease((c - th - 1.6) / 0.8)
        self.yh = self.yh0 + up * 13.0 * self.s
        hit = b.get("hit_z") is not None and not b["gutter"]
        # camera shake on impact
        shake = 0.0
        if hit and th <= c < th + 0.5:
            shake = (1 - (c - th) / 0.5) * 1.6 * self.s
        arr = self._floor(xc, zc, h, yaw)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
        draw = ImageDraw.Draw(img)
        for _, poly in self._pins(b, c, xc, zc, h, yaw):
            self._draw_pin(draw, poly)
        if hit and th <= c < th + 0.12:               # impact flash
            img = Image.blend(img, Image.new("RGB", img.size, WHITE), 0.55 * (1 - (c - th) / 0.12))
        if shake > 0:
            dx = int(round(math.sin(c * 90) * shake))
            dy = int(round(math.cos(c * 77) * shake))
            img = img.transform(img.size, Image.AFFINE, (1, 0, -dx, 0, 1, -dy))
        # into the pit / end of throw
        fade = 0.0
        end = b["dur"]
        if c > end - 0.5:
            fade = (c - (end - 0.5)) / 0.5
        if (b["miss"] or b["gutter"]) and zc > DECK_END - 0.3:
            fade = max(fade, min(1.0, (zc - (DECK_END - 0.3)) / 0.6))
        if c < 0.25:
            fade = max(fade, 1 - c / 0.25)
        if fade > 0:
            img = Image.blend(img, Image.new("RGB", img.size, (0, 0, 0)), min(1.0, fade))

        if self.show_hud:
            k = 2 if self.h >= 32 else 1
            label_t = (th + 0.9) if hit else (3.4 if b["gutter"] else 4.6)
            if c > label_t:
                txt = b["label"]
                big = max(1, int(round(2 * self.s)))
                tw = text_width(txt) * big
                if tw > self.w - 4:
                    big = 1
                    tw = text_width(txt)
                pop = min(1.0, (c - label_t) / 0.15)
                y = int(self.h / 2 - 5 * big / 2)
                x = int((self.w - tw) / 2)
                col = b["color"]
                if b["kind"] == "strike" and int(c * 8) % 2 == 0:
                    col = WHITE
                if pop >= 1.0 or int(c * 30) % 2 == 0:
                    draw_text(img, txt, x, y, col, scale=big)
                if self.w >= 96:
                    self._pin_chart(img, b, c, self.w - 9, 1)
            if 0.25 < c < 1.8 and b["n"] == 1:
                draw_text(img, "FRAME %d" % b["frame"], 2, 1, (255, 255, 255))
            elif 0.25 < c < 1.8:
                draw_text(img, "2ND BALL", 2, 1, (255, 255, 255))
        return img
