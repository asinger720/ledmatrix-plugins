"""100 metre sprint: a heat, then the final, with a running clock.

Four sprinters come out of the blocks; you run in the near lane. The last
strides play in slow motion, then the time and place go up on the board.
"""

import math
import random

from track_kit import (CHEER, GOLD, GREEN, JERSEYS, STAND, WHITE, TrackScene, blend, draw_athlete, draw_text,
                       ease, make_look, mix, reach, run_pose, text_width)

V = 80.0             # LEDs per second at full speed
SET = 2.6            # seconds before the gun
RUN = 9.4            # race seconds, on the scene's own clock
SLOW = 0.45          # slow motion starts this long before the line...
RATE = 0.35          # ...at this speed
LAG = SLOW / RATE - SLOW
OUTRO = 4.2
RACE = SET + RUN + LAG + OUTRO
LANES = (20, 23, 26, 29)
CROUCH = dict(lean=78, nt=72, ns=-52, ft=22, fs=-74, na=8, nw=4, fa=14, fw=8)
SETPOS = dict(lean=98, nt=56, ns=-40, ft=8, fs=-50, na=0, nw=0, fa=4, fw=2)
PUFF = dict(lean=46, nt=20, ns=-12, ft=-4, fs=-24, na=30, nw=10, fa=26, fw=8)
WIN = dict(na=112, nw=162, fa=-112, fw=-162)


def _slant(y):
    """The track is drawn at an angle: rows further away sit further right."""
    return int((29 - y) * 2.2)


def _dist(tau):
    if tau <= 0:
        return 0.0
    return V * (tau - 1.0 * (1 - math.exp(-tau / 1.0)))


FINISH = _dist(RUN)


class SprintScene(TrackScene):

    ROUND = RACE * 2

    def _plan(self, n, rnd):
        look = make_look(rnd, self.shirt)
        return dict(races=[self._race(rnd, look, final) for final in (False, True)])

    def _race(self, rnd, look, final):
        mine = [k for k, c in JERSEYS.items() if c == self.shirt][0]
        clash = {"red": "orange", "orange": "red"}.get(mine)
        others = [k for k in JERSEYS if k not in (mine, clash)]
        rnd.shuffle(others)
        # top two go through from the heat
        place = rnd.choices([1, 2, 3], [60, 26, 14])[0] if final else rnd.choice([1, 1, 2])
        ends = [4 + 6 * i + rnd.uniform(0, 2) for i in range(place - 1)]
        ends += [-(4 + 7 * i + rnd.uniform(0, 3)) for i in range(4 - place)]
        rnd.shuffle(ends)
        runners = []
        for i in range(3):
            keys = [(0, 0), (.35, rnd.uniform(-3, 3)), (2.4, rnd.uniform(-9, 12)),
                    (5.4, rnd.uniform(-14, 20)), (RUN - 1.1, ends[i] * .5 + rnd.uniform(-3, 5)),
                    (RUN, ends[i]), (RUN + 9, ends[i])]
            shirt = JERSEYS[others[i]]
            runners.append(dict(keys=keys, look=make_look(rnd, shirt), ph=rnd.uniform(0, 6), shirt=shirt))
        runners.append(dict(keys=[(0, 0), (RUN + 9, 0)], look=look, ph=0, shirt=self.shirt))
        for r in runners:                       # when each one crosses the line
            lo, hi = RUN - 2, RUN + 3
            for _ in range(36):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if self._at(r, mid) < FINISH else (lo, mid)
            r["end"] = lo
        clock = rnd.uniform(9.86, 10.35) if place == 1 else rnd.uniform(10.05, 10.6)
        return dict(runners=runners, place=place, final=final, clock=clock, seed=rnd.randrange(1 << 20))

    @staticmethod
    def _at(r, tau):
        if tau <= 0:
            return 0.0
        off = r["keys"][-1][1]
        for (t0, a), (t1, b) in zip(r["keys"], r["keys"][1:]):
            if tau <= t1:
                off = a + (b - a) * ease((tau - t0) / (t1 - t0))
                break
        return max(0.0, _dist(tau) + off)

    @staticmethod
    def _warp(t):
        """Scene seconds to race seconds, slowing for the finish."""
        a = RUN - SLOW
        if t <= a:
            return t
        if t <= a + SLOW / RATE:
            return a + (t - a) * RATE
        return RUN + (t - a - SLOW / RATE)

    # ------------------------------------------------------------- drawing
    def _draw(self, img, d, plan, t, night):
        i = min(1, int(t / RACE))
        race = plan["races"][i]
        t -= i * RACE
        tau = self._warp(t - SET)
        rs = race["runners"]
        X = self._at(rs[3], tau)
        pack = sum(max(-40, min(40, self._at(q, tau) - X)) for q in rs) / 4
        cam = X + pack * .45 - self.w * (.2 + .14 * ease(tau / 1.5))
        if tau > RUN:
            cam += (FINISH + 40 - self.w * .2 - cam) * ease(tau - RUN)
        cam = int(round(cam))
        self.backdrop(img, cam, night, 1 if RUN - 2.5 < tau < RUN + 3 else 0, t)
        self._track(img, d, cam, night, tau)
        first = min(r["end"] for r in rs)
        self._tape(d, cam, tau, first, rs)
        for lane, r in enumerate(rs):
            gy = self.oy + LANES[lane]
            x, up, p = self._runner(r, tau, r["end"] == first, lane)
            if -40 < x - cam < self.w + 14:
                sx = x - cam + _slant(LANES[lane])
                d.line([(sx - 3, gy + 1), (sx + 3, gy + 1)], fill=(92, 32, 24))
                draw_athlete(img, sx, gy - up - reach(p), p, r["look"])
        if 0 <= tau < .5:                       # puff from the starter's gun
            rad = 1 + tau * 7
            gx = 62 - cam
            c = mix((250, 250, 250), (120, 130, 150), tau * 2)
            d.ellipse([gx - rad, self.oy + 12 - rad, gx + rad, self.oy + 12 + rad], fill=c)
        self._hud(img, d, race, t, tau, X)
        self.wipe(d, t, RACE)

    def _runner(self, r, tau, first, lane):
        if tau <= 0:
            return 0, 0, CROUCH if tau < -1.0 else blend(CROUCH, SETPOS, (tau + 1) / .35)
        if tau < r["end"]:
            x = self._at(r, tau)
            p = run_pose(x / 5.6 + r["ph"], 1.08, 10)
            if tau < 1.1:                       # driving up out of the blocks
                p = blend(SETPOS, p, .3 + tau / .5)
                p = dict(p, lean=66 - 56 * ease(tau / 1.1))
            k = ease((tau - r["end"] + .16) / .14)
            return x, 0, dict(p, lean=p["lean"] + 24 * k)      # dip for the line
        u = tau - r["end"]
        q = min(u, 1.2)
        x = FINISH + V * (q - q * q / 2.4) * .75
        p = run_pose(x / 5.6 + r["ph"], max(.3, 1 - u / 1.6), 4)
        if first:
            p = dict(p, **WIN)
        up = 0
        if u > 1.2:
            p = blend(p, CHEER if first else PUFF, (u - 1.2) / .3)
            up = abs(math.sin(u * 7)) * 2 if first else 0
        return x, up, p

    def _track(self, img, d, cam, night, tau):
        dim = .38 if night else 0
        c = lambda col: mix(col, (0, 0, 20), dim)
        oy = self.oy
        d.rectangle([0, oy + 18, self.w, self.h], fill=c((196, 74, 54)))
        for y in (18, 21, 24, 27, 30):
            d.line([(0, oy + y), (self.w, oy + y)], fill=c((245, 245, 245) if y == 18 else (222, 160, 145)))
        for m in range(10, 100, 10):            # distance boards along the infield
            x = int(FINISH * m / 100 - cam) + 8 + _slant(19)
            if tau > .7 and -12 < x < self.w + 40:
                d.line([(x, oy + 19), (x - _slant(19) + _slant(31), oy + 31)], fill=c((214, 110, 90)))
                d.rectangle([x - 5, oy + 11, x + 5, oy + 17], fill=(20, 24, 50))
                draw_text(img, str(m), x - 3, oy + 12, (255, 235, 150), outline=False)
        s = int(8 - cam)
        if s > -40:
            d.line([(s + _slant(19), oy + 19), (s + _slant(31), oy + 31)], fill=WHITE, width=2)
            for gy in LANES:                    # starting blocks
                q = s + _slant(gy)
                d.line([(q - 14, oy + gy + 1), (q - 11, oy + gy - 1)], fill=(215, 220, 235))
        f = int(FINISH + 3 - cam)
        if -40 < f < self.w + 4:
            for y in range(oy + 19, self.h):
                for i in range(4):
                    d.point([(f + i + _slant(y - oy), y)], fill=(245, 245, 245) if (i // 2 + y // 2) % 2 else (20, 20, 26))

    def _tape(self, d, cam, tau, first, rs):
        f = int(FINISH + 5 - cam)
        if tau <= 0 or not -60 < f < self.w + 20:
            return
        top = f + 2 + _slant(18)
        d.line([(top, self.oy + 7), (top, self.oy + 18)], fill=(225, 225, 235))
        if tau < first:
            d.line([(top, self.oy + 10), (f, self.oy + 21)], fill=(255, 90, 90))
        elif tau < first + .9:
            u = tau - first
            for q in range(14):
                lane = [r["end"] for r in rs].index(first)
                x = f + _slant(LANES[lane]) + V * (u - u * u / 2.4) * .7 - q * .7 + 2 * math.sin(tau * 14 + q)
                d.point([(int(x), int(self.oy + LANES[lane] - 9 + q * .5 + u * 6))], fill=(255, 90, 90))

    def _hud(self, img, d, race, t, tau, X):
        if not self.show_hud:
            return
        place = race["place"]
        if tau < 0:
            if tau > -1.0:
                self.title(img, "SET", WHITE, side=True)
            else:
                self.title(img, "FINAL" if race["final"] else "HEAT", GOLD if race["final"] else WHITE, side=True)
            return
        if tau < .7:
            self.title(img, "GO!", GREEN, side=True)
            return
        if tau < RUN:
            now = 1 + sum(self._at(q, tau) > X for q in race["runners"][:3])
            self.left(img, ("1ST", "2ND", "3RD", "4TH")[now - 1], GOLD if now == 1 else WHITE)
            txt = "%.1f" % (race["clock"] * tau / RUN)
            self.right(img, txt)
            return
        e = tau - RUN
        time = "%.2f" % race["clock"]
        if e < 1.5:
            self.title(img, time, WHITE, side=True)
            return
        if race["final"]:
            txt = {1: "WINNER!", 2: "2ND", 3: "3RD"}[place]
            col = {1: GOLD if int(e * 5) % 2 or e > 3 else WHITE, 2: (215, 225, 240), 3: (240, 160, 90)}[place]
            if place == 1:
                self.confetti(d, e - 1.4, race["seed"])
        else:
            txt, col = "TO FINAL" if self.w >= 96 else "FINAL!", GREEN
        self.title(img, txt, col, side=True)
        if self.w >= 96:
            draw_text(img, time, self.w - text_width(time) - 3, self.oy + 15, WHITE)
