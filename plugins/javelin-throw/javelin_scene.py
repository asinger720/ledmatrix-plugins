"""Javelin: run up, plant, throw, and follow the spear until it sticks.

Three throws make a round. A throw that lands flat doesn't count.
"""

import math
import random

from track_kit import (ARM, FORE, TORSO, GOLD, OUTLINE, RED, STAND, WHITE, TrackScene, _vec, blend, distance_text,
                       draw_athlete, draw_text, ease, make_look, mix, pose_at, reach, run_pose)

PXM = 4.0            # LEDs per metre down the field
V = 66.0             # run-up speed
WAIT = 0.8
RUNUP = 2.9          # run, then draw the arm back
DRAW = 0.75          # length of the draw-back and crossover steps
THROW = 0.42         # plant and whip
FLY = 3.0
AFTER = 3.6
REL = WAIT + RUNUP + THROW
X0 = -10.0           # where the front foot plants
REL_H = 17.0
HALF = 6.5           # half the javelin's length

PLANT = dict(lean=-16, nt=-26, ns=-50, ft=44, fs=30, na=-95, nw=-96, fa=80, fw=95)
WHIP = dict(lean=2, nt=-34, ns=-56, ft=30, fs=8, na=-150, nw=-118, fa=30, fw=70)
RELEASE = dict(lean=16, nt=-30, ns=-62, ft=22, fs=2, na=-196, nw=-188, fa=-30, fw=20)
FOLLOW = dict(lean=40, nt=26, ns=-24, ft=-16, fs=-34, na=-300, nw=-312, fa=-60, fw=-40)
FOLLOW2 = dict(FOLLOW, na=60, nw=48)     # same pose, unwound


class JavelinScene(TrackScene):

    def __init__(self, width, height, **kw):
        super().__init__(width, height, **kw)
        self.TRY = REL + FLY + AFTER
        self.ROUND = self.TRY * 3

    def _plan(self, n, rnd):
        tries, best = [], 0.0
        flat_at = rnd.choice([None, None, 0, 1])
        for i in range(3):
            flat = i == flat_at
            m = rnd.uniform(68, 84)
            if i == 2 and rnd.random() < .6:
                m = min(92.0, max(best, 74) + rnd.uniform(.8, 4.5))
            tries.append(dict(m=m, flat=flat, before=best, best=not flat and m > best, seed=rnd.randrange(1 << 20)))
            if not flat:
                best = max(best, m)
        return dict(tries=tries, look=make_look(rnd, self.shirt))

    # -------------------------------------------------------------- motion
    @staticmethod
    def _run_x(u):
        f = lambda q: V * (q - .8 * (1 - math.exp(-q / .8)))
        return X0 + f(u) - f(RUNUP)

    def _thrower(self, t):
        """(x, pose, javelin angle in degrees, nose up)"""
        carry = dict(na=-128, nw=-205)             # hand up by the ear
        if t < WAIT:
            b = 2 * math.sin(t * 6)
            return self._run_x(0), dict(STAND, lean=2 + b, fa=30, fw=70, **carry), 8 + b
        u = t - WAIT
        if u < RUNUP:
            x = self._run_x(u)
            p = dict(run_pose(x / 5.4, min(1, .5 + u * .5), 6), **carry)
            k = ease((u - RUNUP + DRAW) / .4)
            if k > 0:                              # arm straight back, leaning away
                p = dict(p, lean=p["lean"] - 20 * k, na=-128 + 33 * k, nw=-205 + 109 * k,
                         fa=p["fa"] + (85 - p["fa"]) * k, fw=p["fw"] + (95 - p["fw"]) * k)
            return x, p, 8 + 20 * k
        u -= RUNUP
        x = X0 + 5 * ease(u / THROW)
        p = pose_at([(0, PLANT), (.2, PLANT), (.32, WHIP), (THROW, RELEASE), (THROW + .22, FOLLOW)], u)
        if u > THROW + .22:
            e = u - THROW - .22
            p = blend(FOLLOW2, dict(STAND, na=125, nw=170), (e - .5) / .4)
            x += 2 * ease(e / .3)
        return x, p, 28 + 4 * ease(u / THROW)

    @staticmethod
    def _flight(a, e):
        """(centre x, height, nose angle, seconds since landing) after release."""
        end = a["m"] * PXM
        start = X0 + 9
        nose = 3 if a["flat"] else -36
        cx = end - HALF * math.cos(math.radians(nose))
        ch = 1.0 if a["flat"] else HALF * math.sin(math.radians(36)) - .5
        if e < FLY:
            k = e / FLY
            x = start + (cx - start) * (1 - (1 - k) ** 1.1)
            h = REL_H + (ch - REL_H) * k + 4 * 8.5 * k * (1 - k)
            return x, h, 32 + (nose - 32) * k ** 1.25, -1
        q = e - FLY
        if a["flat"]:                              # slaps down and skids
            return cx + 20 * ease(q / .8), ch + 2.5 * abs(math.sin(q * 9)) * max(0, 1 - q / .6), nose, q
        return cx, ch, nose + 9 * math.sin(q * 38) * math.exp(-q * 3.2), q      # sticks and quivers

    # ------------------------------------------------------------- drawing
    @staticmethod
    def _javelin(img, x, y, deg):
        """Centre (x, y), nose raised by deg."""
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        pts = []
        n = int(HALF * 2)
        for i in range(n + 1):
            q = i - HALF
            pts.append((int(math.floor(x + q * c + .5)), int(math.floor(y - q * s + .5)), i))
        px, (w, h) = img.load(), img.size
        for X, Y, _ in pts:
            for i, j in ((0, -1), (0, 1), (1, 0), (-1, 0)):
                if 0 <= X + i < w and 0 <= Y + j < h:
                    px[X + i, Y + j] = OUTLINE
        for X, Y, i in pts:
            if 0 <= X < w and 0 <= Y < h:
                px[X, Y] = ((225, 230, 245) if i >= n - 2 else
                            (60, 220, 255) if n // 2 - 1 <= i <= n // 2 + 1 else (255, 205, 50))

    def _draw(self, img, d, plan, t, night):
        i = min(2, int(t / self.TRY))
        a = plan["tries"][i]
        t -= i * self.TRY
        e = t - REL
        gy = self.oy + 26
        end = a["m"] * PXM
        x, pose, nose = self._thrower(t)
        cam = x - self.w * .34
        jx = jh = 0
        down = -1
        if e > 0:
            jx, jh, nose, down = self._flight(a, e)
            follow = jx - self.w * (.4 + .12 * ease(e / FLY))
            home = X0 + 5 - self.w * .34
            cam = max(home, follow)
            if down >= 0:
                rest = end - self.w * .5
                cam = rest + (cam - rest) * (1 - ease(down / .8))
        cam = int(round(cam))
        excite = 1 if e > 0 and (e < FLY or a["best"]) and e < FLY + 2.6 else 0
        self.backdrop(img, cam, night, excite, t)
        self._field(img, d, cam, gy, night)

        if cam < 30:
            hy = gy - reach(pose)
            sx = x - cam
            d.line([(sx - 4, gy + 1), (sx + 4, gy + 1)], fill=(95, 30, 24))
            if e <= 0:
                lx, ly = _vec(pose["lean"], TORSO)
                ax, ay = _vec(pose["na"], ARM)
                wx, wy = _vec(pose["nw"], FORE)
                self._javelin(img, sx + lx + ax + wx, hy - ly + 1 + ay + wy - 1, nose)
            draw_athlete(img, sx, hy, pose, plan["look"])

        if e > 0:
            X, Y = jx - cam, gy - jh
            if down < 0:
                d.line([(X - 5, gy + 1), (X + 5, gy + 1)], fill=(8, 40, 22) if night else (20, 74, 34))
                for q in range(1, 9):              # trail
                    tx, th, tn, _ = self._flight(a, max(0, e - q * .03))
                    r = math.radians(tn)
                    d.point([(int(tx - cam - HALF * math.cos(r)), int(gy - th + HALF * math.sin(r)))],
                            fill=mix((255, 240, 170), (70, 90, 110), q / 9))
            self._javelin(img, X, Y, nose)
            if down >= 0:
                self._landed(d, a, end - cam, gy, down)
        self._hud(img, d, a, i, t, e, jx, down)
        self.wipe(d, t, self.TRY)

    @staticmethod
    def _landed(d, a, x, gy, down):
        rnd = random.Random(a["seed"])
        for _ in range(14):
            vx, vy = rnd.uniform(-16, 16), rnd.uniform(10, 32)
            if down < .7:
                X, Y = x + vx * down, gy - vy * down + 52 * down * down
                if Y <= gy + 1:
                    d.point([(int(X), int(Y))], fill=rnd.choice([(120, 82, 45), (70, 190, 80), (90, 62, 35)]))
        if down > .8:                              # flag: white counts, red doesn't
            fx, fy = int(x) + 5, int(gy - 14 * (1 - ease((down - .8) / .25)))
            d.line([(fx, fy), (fx, fy - 8)], fill=(235, 235, 240))
            d.rectangle([fx + 1, fy - 8, fx + 5, fy - 6], fill=RED if a["flat"] else WHITE)

    def _field(self, img, d, cam, gy, night):
        self.grass(d, cam, self.oy + 18, self.h, night, stripe=25)
        line = (165, 185, 175) if night else (245, 250, 245)
        d.line([(0, self.oy + 19), (self.w, self.oy + 19)], fill=mix(line, (40, 120, 60), .35))
        step = 10 if self.units == "meters" else 25
        for n in range(step, 400, step):
            x = int((n if self.units == "meters" else n * .3048) * PXM - cam)
            if n > step and -30 < x < self.w + 30:
                d.line([(x - 2, self.oy + 19), (x, gy - 2), (x + 1, gy + 1), (x, self.h)], fill=line)
                if n % (step * 2) == 0:
                    draw_text(img, str(n), x + 3, self.h - 6, line, outline=False)
        r = int(-cam)                              # runway up to the throwing arc
        if r >= 0:
            red = mix((198, 78, 56), (0, 0, 20), .35 if night else 0)
            d.rectangle([0, gy - 2, r, gy + 3], fill=red)
            for y in (gy - 3, gy + 4):
                d.line([(0, y), (r, y)], fill=line)
            d.line([(r - 1, gy - 3), (r + 1, gy), (r + 1, gy + 1), (r - 1, gy + 4)], fill=WHITE, width=2)
            for m in range(-240, 0, 16):
                if 0 <= m - cam < r:
                    d.point([(m - cam, gy + 2)], fill=(245, 225, 120))

    def _hud(self, img, d, a, i, t, e, jx, down):
        if not self.show_hud:
            return
        if down > .9:
            if a["flat"]:
                self.title(img, "FLAT!", RED)
                return
            k = ease((down - .9) / .5)
            col = (GOLD if int(t * 5) % 2 or down > 2.6 else WHITE) if a["best"] and k >= 1 else WHITE
            self.title(img, distance_text(a["m"] * k, self.units), col)
            if a["best"] and a["before"] and k >= 1:
                self.confetti(d, down - 1.4, a["seed"])
        elif e > .3:
            m = min(a["m"], max(0, (jx + HALF) / PXM))
            self.right(img, "%dM" % m if self.units == "meters" else "%d FT" % (m / .3048), GOLD)
        elif e < 0:
            self.left(img, "THROW %d/3" % (i + 1) if self.w >= 96 else "%d/3" % (i + 1))
            if a["before"]:
                txt = distance_text(a["before"], self.units)
                self.right(img, txt if self.w < 120 else "BEST " + txt, GOLD)
