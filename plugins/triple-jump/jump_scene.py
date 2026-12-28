"""Long jump and triple jump: run-up, take-off board, flight, sand and the tape.

The same file ships in both plugins; `kind` picks the event. Three attempts
make a round, and the best one is tracked in the corner.
"""

import math

from track_kit import (CHEER, GOLD, GREEN, RED, STAND, WHITE, TrackScene, blend, distance_text,
                       draw_athlete, ease, make_look, mix, pose_at, reach, run_pose)
import random

PXM = 9.0            # LEDs per metre
V = 84.0             # run-up speed, LEDs per second

READY = dict(lean=14, nt=28, ns=-4, ft=-22, fs=-34, na=-25, nw=30, fa=40, fw=95)
DRIVE = dict(lean=2, nt=88, ns=8, ft=-34, fs=-46, na=-30, nw=30, fa=130, fw=165)
HANG = dict(lean=-10, nt=-4, ns=-52, ft=-20, fs=-66, na=165, nw=178, fa=150, fw=170)
PIKE = dict(lean=34, nt=88, ns=62, ft=80, fs=54, na=100, nw=92, fa=88, fw=84)
SIT = dict(lean=30, nt=112, ns=38, ft=104, fs=30, na=95, nw=100, fa=80, fw=88)
SQUAT = dict(lean=42, nt=78, ns=-48, ft=66, fs=-56, na=75, nw=85, fa=60, fw=75)
HOP = dict(lean=6, nt=-28, ns=-88, ft=74, fs=0, na=70, nw=150, fa=-65, fw=0)
HOP2 = dict(lean=6, nt=70, ns=18, ft=-30, fs=-80, na=-60, nw=10, fa=70, fw=140)
STEP = dict(lean=4, nt=-40, ns=-86, ft=88, fs=12, na=95, nw=140, fa=-70, fw=-10)
STEP2 = dict(lean=8, nt=-46, ns=-70, ft=62, fs=26, na=30, nw=90, fa=-20, fw=40)


class JumpScene(TrackScene):

    def __init__(self, width, height, kind="long", **kw):
        super().__init__(width, height, **kw)
        self.triple = kind == "triple"
        self.WAIT, self.RUNUP = 0.9, 3.3
        self.FLY = 2.75 if self.triple else 1.55
        self.AFTER = 3.6
        self.TRY = self.WAIT + self.RUNUP + self.FLY + self.AFTER
        self.ROUND = self.TRY * 3
        self.pit = 12.4 * PXM if self.triple else 2.6 * PXM

    # ------------------------------------------------------------ planning
    def _plan(self, n, rnd):
        lo, hi, top = (15.2, 17.6, 18.4) if self.triple else (6.7, 8.3, 8.9)
        tries, best = [], 0.0
        foul_at = rnd.choice([None, None, 0, 1])
        for i in range(3):
            foul = i == foul_at
            m = rnd.uniform(lo, hi)
            if i == 2 and rnd.random() < 0.6:     # save the big one for last
                m = min(top, max(best, lo) + rnd.uniform(0.12, 0.5))
            tries.append(dict(m=m, foul=foul, before=best, best=not foul and m > best,
                              seed=rnd.randrange(1 << 20)))
            if not foul:
                best = max(best, m)
        return dict(tries=tries, look=make_look(rnd, self.shirt))

    # -------------------------------------------------------------- motion
    def _runup(self, u):
        """Hip x at u seconds into the run-up; reaches the board at RUNUP."""
        tau = 1.0
        f = lambda q: V * (q - tau * (1 - math.exp(-q / tau)))
        return f(u) - f(self.RUNUP)

    def _hops(self, a):
        """[(t0, t1, x0, x1, height, poses)] for each airborne phase."""
        end = a["m"] * PXM
        if not self.triple:
            T = self.FLY
            return [(0, T, 0, end - 6, 8.0,
                     [(0, DRIVE), (T * .42, HANG), (T * .6, HANG), (T * .88, PIKE), (T, PIKE)])]
        x1, x2 = end * .37, end * .66
        return [(0, .82, 0, x1, 5.0, [(0, DRIVE), (.35, HOP), (.6, HOP2), (.82, HOP2)]),
                (.90, 1.52, x1 + 2, x2, 4.0, [(0, HOP2), (.2, STEP), (.42, STEP), (.62, STEP2)]),
                (1.60, self.FLY, x2 + 2, end - 6, 7.5,
                 [(0, DRIVE), (.45, HANG), (.65, HANG), (1.0, PIKE), (1.15, PIKE)])]

    def _state(self, a, t):
        """(hip x, height above ground, pose, phase name)"""
        if t < self.WAIT:
            k = .5 + .5 * math.sin(t * 7)
            return self._runup(0), 0, blend(STAND, READY, k), "wait"
        u = t - self.WAIT
        over = 5 if a["foul"] else -1
        if u < self.RUNUP:
            x = self._runup(u)
            return x + over * (u / self.RUNUP), 0, run_pose(x / 5.6, min(1, .45 + u * .5)), "run"
        u -= self.RUNUP
        if a["foul"]:         # steps over the line and runs it out through the pit
            q = min(u, 1.7)
            x = 5 + V * .8 * (q - q * q / 3.4)
            if q < 1.7:
                return x, 0, run_pose(x / 5.6, 1 - q / 2.2), "foul"
            return x, 0, dict(STAND, na=70, nw=165, fa=-70, fw=-165), "foul"
        for t0, t1, x0, x1, hgt, keys in self._hops(a):
            if u < t0:        # brief ground contact between phases
                return x0 - 1, 0, blend(keys[0][1], STEP2, .3), "contact"
            if u < t1:
                k = (u - t0) / (t1 - t0)
                return x0 + (x1 - x0) * k, hgt * 4 * k * (1 - k), pose_at(keys, u - t0), "fly"
        u -= self.FLY
        end = a["m"] * PXM
        if u < .28:
            return end - 6 + u / .28 * 2, 0, blend(PIKE, SIT, u / .28), "land"
        if u < .75:
            return end - 4 + (u - .28) / .47 * 5, 0, blend(SIT, SQUAT, (u - .28) / .47), "land"
        happy = CHEER if a["best"] else dict(STAND, na=40, nw=110)
        k = (u - .75) / .5
        x = end + 1 + 6 * ease(k)
        p = blend(SQUAT, happy, k)
        jump = abs(math.sin((u - 1.25) * 7)) * 2.2 if a["best"] and u > 1.25 else 0
        return x, jump, p, "done"

    # ------------------------------------------------------------- drawing
    def _draw(self, img, d, plan, t, night):
        i = min(2, int(t / self.TRY))
        a = plan["tries"][i]
        t -= i * self.TRY
        x, up, pose, phase = self._state(a, t)
        fly0 = self.WAIT + self.RUNUP
        landed = t - fly0 - self.FLY
        end = a["m"] * PXM
        # camera: athlete left of centre, then settle on the measured jump
        cam = x - self.w * .36
        if not a["foul"]:
            mid = end / 2 - self.w / 2 if end < self.w - 16 else end - self.w * .72
            cam += (mid - cam) * ease((t - fly0) / (self.FLY + .6))
        cam = int(round(cam))
        excite = 1 if (0 < landed < 2.6 and a["best"]) or phase == "fly" else 0
        self.backdrop(img, cam, night, excite, t)
        gy = self.oy + 27
        self._runway(img, d, cam, gy, night, a, t, landed)

        # shadow, athlete, sand
        sx = int(x - cam)
        w = max(1, 4 - int(up / 3))
        d.line([(sx - w, gy + 1), (sx + w, gy + 1)], fill=(95, 30, 24) if x < self.pit else (150, 120, 75))
        sink = 1 if x > self.pit and up < 1 else 0
        hy = gy - reach(pose) - up + sink
        if phase == "land":
            hy = gy - 2.0 - 2.5 * ease((landed - .28) / .47)
        draw_athlete(img, x - cam, hy, pose, plan["look"])
        rnd = random.Random(a["seed"])
        if 0 <= landed < 1.0 and not a["foul"]:
            self._spray(img, rnd, end - cam, gy, landed, 34, (250, 222, 160))
        if self.triple and not a["foul"]:
            for h in self._hops(a)[1:]:
                self._spray(img, rnd, h[2] - 2 - cam, gy, t - fly0 - h[0] + .08, 8, (225, 120, 95))
        if phase == "run" and t - self.WAIT > .8:       # speed puffs
            for q in range(3):
                k = (t * 5 + q / 3) % 1
                d.point([(int(sx - 6 - k * 9 - q * 2), int(gy - k * 3))], fill=(225, 140, 115))
        if not a["foul"] and landed > 1.1:
            self._tape(d, cam, gy, end, landed - 1.1)
        self._flag(d, cam, gy, a, t - fly0)
        self._hud(img, d, a, i, t, landed, phase)
        self.wipe(d, t, self.TRY)

    def _runway(self, img, d, cam, gy, night, a, t, landed):
        dim = .35 if night else 0
        c = lambda col: mix(col, (0, 0, 20), dim)
        self.grass(d, cam, self.oy + 18, self.h, night)
        d.rectangle([0, gy - 2, self.w, gy + 3], fill=c((198, 78, 56)))
        d.line([(0, gy - 3), (self.w, gy - 3)], fill=c((240, 240, 240)))
        d.line([(0, gy + 3), (self.w, gy + 3)], fill=c((240, 240, 240)))
        for m in range(-40, 0, 2):                       # step marks on the run-up
            X = int(m * PXM) - cam
            if 0 <= X < self.w:
                d.line([(X, gy + 2), (X, gy + 2)], fill=c((245, 225, 120)))
        # board and foul line
        d.rectangle([-3 - cam, gy - 2, 0 - cam, gy + 2], fill=(250, 250, 250))
        d.line([(1 - cam, gy - 2), (1 - cam, gy + 2)], fill=(60, 230, 90) if not a["foul"] else (255, 40, 40))
        # sand pit
        p0, p1 = int(self.pit) - cam, int(self.pit + (8.2 if self.triple else 9.6) * PXM) - cam
        if p1 > 0 and p0 < self.w:
            sand = c((236, 203, 138))
            d.rectangle([p0, gy - 3, p1, gy + 3], fill=c((150, 118, 74)))
            d.rectangle([p0 + 1, gy - 2, p1 - 1, gy + 2], fill=sand)
            rnd = random.Random(3)
            for _ in range(46):
                X = p0 + 2 + rnd.randrange(max(1, p1 - p0 - 3))
                d.point([(X, gy - 2 + rnd.randrange(5))], fill=c(rnd.choice([(214, 178, 112), (250, 224, 168)])))
            if landed > .05 and not a["foul"]:
                X = int(a["m"] * PXM) - cam
                d.ellipse([X - 4, gy - 1, X + 5, gy + 2], fill=c((190, 152, 92)))

    @staticmethod
    def _spray(img, rnd, x, gy, e, n, col):
        px = img.load()
        for _ in range(n):
            vx, vy = rnd.uniform(-22, 42), rnd.uniform(14, 48)
            if not 0 <= e < 1:
                continue
            X, Y = int(x + vx * e), int(gy - vy * e + 55 * e * e)
            if Y <= gy + 1 and 0 <= X < img.width and 0 <= Y < img.height:
                px[X, Y] = col if rnd.random() < .7 else mix(col, (120, 90, 50), .4)

    def _tape(self, d, cam, gy, end, e):
        """Measuring tape back to the board."""
        k = ease(e / .7)
        x1 = int(end) - cam
        x0 = int(end - (end - 1) * k) - cam
        d.line([(x0, gy + 1), (x1, gy + 1)], fill=(255, 255, 255))
        for m in range(1, int(end / PXM) + 1):
            X = int(m * PXM) - cam
            if x0 <= X <= x1:
                d.point([(X, gy)], fill=GOLD)
        d.line([(x1, gy + 1), (x1, gy - 5)], fill=(255, 255, 255))
        d.rectangle([x1 + 1, gy - 5, x1 + 3, gy - 3], fill=RED)

    def _flag(self, d, cam, gy, a, e):
        """Official by the board: white flag for fair, red for foul."""
        X = -14 - cam
        if not -8 < X < self.w + 8:
            return
        by = self.oy + 23
        d.rectangle([X, by - 5, X + 1, by - 2], fill=(35, 60, 120))
        d.rectangle([X, by - 1, X + 1, by], fill=(215, 215, 220))
        d.rectangle([X, by - 7, X + 1, by - 6], fill=(225, 165, 115))
        if e > .5:
            d.line([(X + 2, by - 4), (X + 4, by - 9)], fill=(230, 230, 230))
            d.rectangle([X + 4, by - 11, X + 8, by - 9], fill=RED if a["foul"] else WHITE)

    def _hud(self, img, d, a, i, t, landed, phase):
        if not self.show_hud:
            return
        e = t - self.WAIT - self.RUNUP
        if a["foul"] and e > .5:
            self.title(img, "FOUL!", RED, side=True)
        elif landed > 1.3 and not a["foul"]:
            k = ease((landed - 1.3) / .6)
            col = (GOLD if int(t * 5) % 2 or landed > 3 else WHITE) if a["best"] and k >= 1 else WHITE
            self.title(img, distance_text(a["m"] * k, self.units), col)
            if a["best"] and a["before"] and k >= 1:
                self.confetti(d, landed - 1.9, a["seed"])
        elif self.triple and 0 <= e < self.FLY and not a["foul"]:
            h = self._hops(a)
            word = "HOP" if e < h[1][0] else ("STEP" if e < h[2][0] else "JUMP!")
            self.title(img, word, {"HOP": WHITE, "STEP": GREEN, "JUMP!": GOLD}[word], side=True)
        elif e < 0:
            self.left(img, "TRY %d" % (i + 1) if self.w < 96 else "TRY %d/3" % (i + 1))
            if a["before"]:
                txt = distance_text(a["before"], self.units)
                self.right(img, txt if self.w < 96 else "BEST " + txt, GOLD)
