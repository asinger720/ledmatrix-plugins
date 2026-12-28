"""Discus: wind up, spin across the circle, and follow the disc down the field.

Three throws make a round. The camera rides with the disc over the distance
arcs until it lands, bounces and gets measured.
"""

import math
import random

from track_kit import (ARM, FORE, TORSO, GOLD, RED, STAND, WHITE, TrackScene, blend, distance_text, draw_athlete,
                       draw_text, ease, make_look, mix, reach, _vec)

PXM = 5.0            # LEDs per metre down the field
WIND = 1.5           # seconds of wind-up
SPIN = 1.7           # seconds of spinning
TURNS = 1.75
FLY = 3.1
AFTER = 3.7
REL_X, REL_H = 13.0, 13.0      # where the disc leaves the hand
FOLLOW = dict(lean=16, nt=30, ns=10, ft=-34, fs=-52, na=115, nw=120, fa=-60, fw=-40)


class DiscusScene(TrackScene):

    def __init__(self, width, height, **kw):
        super().__init__(width, height, **kw)
        self.TRY = WIND + SPIN + FLY + AFTER
        self.ROUND = self.TRY * 3

    def _plan(self, n, rnd):
        tries, best = [], 0.0
        net_at = rnd.choice([None, None, None, 0, 1])
        for i in range(3):
            net = i == net_at
            m = rnd.uniform(52, 66)
            if i == 2 and rnd.random() < 0.6:
                m = min(73.5, max(best, 58) + rnd.uniform(0.8, 4.0))
            tries.append(dict(m=m, net=net, before=best, best=not net and m > best, seed=rnd.randrange(1 << 20)))
            if not net:
                best = max(best, m)
        return dict(tries=tries, look=make_look(rnd, self.shirt))

    # -------------------------------------------------------------- motion
    @staticmethod
    def _yaw(t):
        """Body angle: 0 = throwing arm toward the field, pi = behind."""
        if t < WIND:
            return math.pi + 1.1 * math.sin(t / WIND * 2 * math.pi) * (1 - t / WIND * .3)
        k = min(1.0, (t - WIND) / SPIN)
        return math.pi + (2 * TURNS * math.pi - .5 * math.pi) * (k ** 1.7) + 1.0 * k * .5

    def _thrower(self, t):
        """(x, pose, near arm length, far arm length, disc in near hand?)"""
        rel = WIND + SPIN
        if t >= rel:
            k = (t - rel) / .5
            return 8 + 2 * ease(k), FOLLOW, 1, 1, None
        yaw = self._yaw(t)
        c, s = math.cos(yaw), math.sin(yaw)
        spin = ease((t - WIND) / .4)
        x = -9 + 17 * ease((t - WIND) / SPIN)
        near = s > 0
        a = 90 - 8 * s if c >= 0 else -90 + 8 * s
        b = -a * .95
        step = math.cos(yaw + .8)
        p = dict(lean=6 * c + 6 * spin * math.sin(yaw), nt=24 * step + 12, ns=24 * step - 22,
                 ft=-24 * step + 12, fs=-24 * step - 22, na=0, nw=0, fa=0, fw=0)
        ln = .25 + .85 * abs(c)
        if near:
            p.update(na=a, nw=a, fa=b, fw=b)
        else:
            p.update(fa=a, fw=a, na=b, nw=b)
        return x, p, ln, ln, near

    def _disc(self, a, e):
        """(x, height, spinning, landed for) e seconds after release."""
        if a["net"]:
            if e < .35:
                return REL_X - 70 * e, REL_H + 12 * e, True, -1
            k = min(1, (e - .35) / .55)
            return -11.5 + 4 * k, 17 * (1 - k * k) + 1, True, -1
        end = a["m"] * PXM
        if e < FLY:
            k = e / FLY
            x = REL_X + (end - REL_X) * (1 - (1 - k) ** 1.15)
            h = REL_H * (1 - k) + 4 * 9.0 * k * (1 - k) * (1 + .25 * (k - .5))
            return x, h, True, -1
        q = e - FLY                       # two low skips, then it lies flat
        hop = 4 * q / .4 * (1 - q / .4) * 3.5 if q < .4 else (
            4 * (q - .4) / .3 * (1 - (q - .4) / .3) * 1.5 if q < .7 else 0)
        return end + 16 * ease(q / .9), hop, q < .7, q

    # ------------------------------------------------------------- drawing
    def _draw(self, img, d, plan, t, night):
        i = min(2, int(t / self.TRY))
        a = plan["tries"][i]
        t -= i * self.TRY
        e = t - WIND - SPIN
        gy = self.oy + 26
        end = a["m"] * PXM
        home = -self.w * .4
        if e > 0:
            dx, dh, spinning, down = self._disc(a, e)
        else:
            dx = dh = 0
            down, spinning = -1, True
        if e <= 0 or a["net"]:
            cam = home
        else:
            cam = max(home, dx - self.w * (.4 + .12 * ease(e / FLY)))
            if down >= 0:
                cam = end - self.w * .52 + (cam - (end - self.w * .52)) * (1 - ease(down / .9))
        cam = int(round(cam))
        excite = 1 if e > 0 and not a["net"] and (e < FLY or a["best"]) and e < FLY + 2.6 else 0
        self.backdrop(img, cam, night, excite, t)
        self._field(img, d, cam, gy, night)
        near_circle = cam < 40

        if near_circle:
            self._cage(d, cam, gy, night, back=True, bulge=a["net"] and .3 < e < .8)
            x, pose, nl, fl, near = self._thrower(t)
            look = plan["look"]
            hop = 0
            if e > .9:
                pose = blend(FOLLOW, dict(STAND, na=150, nw=100, fa=-150, fw=-100) if a["net"] else
                             dict(STAND, na=120, nw=175), (e - .9) / .4)
            hy = gy - reach(pose) - hop
            d.line([(x - cam - 4, gy + 1), (x - cam + 4, gy + 1)], fill=(110, 110, 120))
            if near is False:            # throwing arm is on the far side
                hand = self._hand(x - cam, hy, pose, "f", fl)
                self._draw_disc(d, hand[0] + (1 if pose["fa"] > 0 else -1), hand[1], t, True)
            hands = draw_athlete(img, x - cam, hy, pose, look, nl, fl)
            if near:
                h = hands[0]
                self._draw_disc(d, h[0] + (1 if pose["na"] > 0 else -1), h[1], t, True)
            if WIND + .5 < t < WIND + SPIN:       # whirl lines
                k = (t - WIND) / SPIN
                yaw = self._yaw(t)
                for q in range(1, int(2 + 6 * k)):
                    c, s = math.cos(yaw - q * .22), math.sin(yaw - q * .22)
                    X, Y = int(x - cam + c * 8), int(hy - 4 + s * 1.6)
                    if s > -.2:
                        d.point([(X, Y)], fill=mix(GOLD, (60, 120, 60), q / 9))
            self._cage(d, cam, gy, night, back=False)

        if e > 0:
            X, Y = dx - cam, gy - 1 - dh
            d.line([(X - 2, gy + 1), (X + 2, gy + 1)], fill=(20, 74, 34) if not night else (8, 40, 22))
            if not a["net"] and down < 0:         # trail
                for q in range(1, 9):
                    tx, th, _, _ = self._disc(a, max(0, e - q * .035))
                    d.point([(int(tx - cam), int(gy - 1 - th))], fill=mix((255, 240, 170), (70, 90, 110), q / 9))
            self._draw_disc(d, X, Y, t, spinning)
            if down >= 0:
                rnd = random.Random(a["seed"])
                for _ in range(16):               # divot
                    vx, vy = rnd.uniform(-14, 26), rnd.uniform(12, 36)
                    if down < .8:
                        px, py = end - cam + vx * down, gy - vy * down + 52 * down * down
                        if py <= gy + 1:
                            d.point([(int(px), int(py))], fill=rnd.choice([(120, 82, 45), (70, 190, 80), (90, 62, 35)]))
                if down > .8:                     # marker flag drops in at the landing spot
                    k = ease((down - .8) / .25)
                    fx, fy = int(end - cam), int(gy - 14 * (1 - k))
                    d.line([(fx, fy), (fx, fy - 7)], fill=WHITE)
                    d.rectangle([fx + 1, fy - 7, fx + 4, fy - 5], fill=RED)
        self._hud(img, d, a, i, t, e, dx, down)
        self.wipe(d, t, self.TRY)

    @staticmethod
    def _hand(hx, hy, p, side, n):
        lx, ly = _vec(p["lean"], TORSO)
        a, w = _vec(p[side + "a"], ARM * n), _vec(p[side + "w"], FORE * n)
        return hx + lx + a[0] + w[0], hy - ly + 1 + a[1] + w[1]

    @staticmethod
    def _draw_disc(d, x, y, t, spinning):
        """A tilting disc: gold rim, pale plate."""
        x, y = int(round(x)), int(round(y))
        wob = int(t * 14) % 4 if spinning else 0
        rim, plate = (255, 190, 30), (255, 250, 225)
        d.rectangle([x - 2, y - 2, x + 2, y + 2], fill=(20, 22, 40))
        d.line([(x - 3, y), (x + 3, y)], fill=(20, 22, 40))
        d.line([(x - 2, y), (x + 2, y)], fill=rim)
        if wob in (0, 1):
            d.line([(x - 1, y - 1), (x + 1, y - 1)], fill=plate)
        else:
            d.line([(x - 1, y + 1), (x + 1, y + 1)], fill=plate)
        d.point([(x - 1 + wob, y)], fill=WHITE)

    def _field(self, img, d, cam, gy, night):
        self.grass(d, cam, self.oy + 18, self.h, night, stripe=25)
        line = (165, 185, 175) if night else (245, 250, 245)
        # sector line running away down the field
        d.line([(0, self.oy + 19), (self.w, self.oy + 19)], fill=mix(line, (40, 120, 60), .35))
        # distance arcs, numbered in the panel's units
        step = 10 if self.units == "meters" else 25
        for n in range(step, 300, step):
            x = (n if self.units == "meters" else n * .3048) * PXM
            X = int(x - cam)
            if x > 30 and -30 < X < self.w + 30:
                d.line([(X - 2, self.oy + 19), (X, gy - 2), (X + 1, gy + 1), (X, self.h)], fill=line)
                if n % (step * 2) == 0:
                    draw_text(img, str(n), X + 3, self.h - 6, line, outline=False)
        # throwing circle
        if cam < 30:
            d.rectangle([-15 - cam, gy - 1, 14 - cam, gy + 3], fill=(150, 152, 165) if not night else (88, 90, 108))
            d.rectangle([13 - cam, gy - 1, 14 - cam, gy + 3], fill=line)
            d.rectangle([-15 - cam, gy - 1, -14 - cam, gy + 3], fill=line)

    def _cage(self, d, cam, gy, night, back, bulge=False):
        top = self.oy + 4
        post = (120, 124, 145) if night else (190, 194, 210)
        net = (70, 76, 100) if night else (112, 120, 150)
        x0 = -20 - cam
        if back:
            for y in range(top + 1, gy, 3):
                for x in range(x0, x0 + 18, 3):
                    off = -2 if bulge and abs(y - (gy - 17)) < 5 and x < x0 + 8 else 0
                    d.point([(x + off + (y // 3 % 2), y)], fill=net)
            d.line([(x0 + 18, top), (x0 + 18, gy - 4)], fill=mix(post, (0, 0, 0), .35))
            d.line([(x0, top), (x0 + 18, top)], fill=post)
        else:
            d.line([(x0, top), (x0, gy + 3)], fill=post)

    def _hud(self, img, d, a, i, t, e, dx, down):
        if not self.show_hud:
            return
        if a["net"] and e > .4:
            self.title(img, "NET!", RED, side=True)
        elif down > .9:
            k = ease((down - .9) / .5)
            col = (GOLD if int(t * 5) % 2 or down > 2.6 else WHITE) if a["best"] and k >= 1 else WHITE
            self.title(img, distance_text(a["m"] * k, self.units), col)
            if a["best"] and a["before"] and k >= 1:
                self.confetti(d, down - 1.4, a["seed"])
        elif e > .25:                              # live distance as it flies
            m = min(a["m"], max(0, dx / PXM))
            self.right(img, "%dM" % m if self.units == "meters" else "%d FT" % (m / .3048), GOLD)
        elif e < 0:
            self.left(img, "THROW %d/3" % (i + 1) if self.w >= 96 else "%d/3" % (i + 1))
            if a["before"]:
                txt = distance_text(a["before"], self.units)
                self.right(img, txt if self.w < 120 else "BEST " + txt, GOLD)
