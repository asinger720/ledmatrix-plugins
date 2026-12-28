"""4x100 relay: crouch, gun, four legs with baton hand-offs, and the tape.

Your team runs in the near lane. Every team's position is a function of time,
so the lead can swing back and forth and still finish on cue.
"""

import math
import random

from track_kit import (CHEER, GOLD, GREEN, JERSEYS, STAND, WHITE, TrackScene, blend, draw_athlete,
                       ease, make_look, mix, reach, run_pose)

V = 78.0             # LEDs per second at full speed
SET = 2.4            # seconds before the gun
LEG = 5.6            # seconds per leg
RUN = LEG * 4
OUTRO = 4.6
WARM = 0.95          # how long the next runner accelerates before the hand-off
ZONE = 27.0          # LEDs covered while doing it
CROUCH = dict(lean=78, nt=72, ns=-52, ft=22, fs=-74, na=8, nw=4, fa=14, fw=8)
SETPOS = dict(lean=96, nt=58, ns=-40, ft=10, fs=-52, na=0, nw=0, fa=4, fw=2)
WAITING = dict(lean=24, nt=34, ns=-14, ft=-22, fs=-44, na=-62, nw=-70, fa=30, fw=80)
STAGGER = 13         # LEDs between the lanes' start lines
BATON = (255, 235, 60)


def _dist(tau):
    if tau <= 0:
        return 0.0
    return V * (tau - .7 * (1 - math.exp(-tau / .7)))


class RelayScene(TrackScene):

    ROUND = SET + RUN + OUTRO

    def _plan(self, n, rnd):
        mine = [k for k, c in JERSEYS.items() if c == self.shirt][0]
        others = [k for k in JERSEYS if k != mine and not (mine == "red" and k == "orange")
                  and not (mine == "orange" and k == "red")]
        rnd.shuffle(others)
        place = rnd.choices([1, 2, 3], [62, 24, 14])[0]
        finish = _dist(RUN)
        ex = [finish * k / 4 for k in (1, 2, 3)]
        teams = []
        # far lane first so nearer runners overlap it
        for lane in range(3):
            ours = lane == 2
            if ours:
                keys = [(0, 0), (RUN, 0)]
            else:
                ahead = (place == 3) or (place == 2 and lane == 0)
                end = rnd.uniform(10, 24) if ahead else -rnd.uniform(9, 26)
                # close racing: swap ends, bunch up before the line
                keys = [(0, STAGGER * (2 - lane)), (3.2, rnd.uniform(-6, 9))]
                for k in range(1, 4):
                    keys.append((LEG * k + rnd.uniform(-1, 1.2), rnd.uniform(6, 34) * rnd.choice([1, 1, -1])))
                keys += [(RUN - 2.6, -end * .25 + rnd.uniform(-5, 5)), (RUN, end), (RUN + 9, end)]
            shirt = self.shirt if ours else JERSEYS[others[lane]]
            team = dict(keys=keys, lane=lane, shirt=shirt, looks=[make_look(rnd, shirt) for _ in range(4)],
                        ph=rnd.uniform(0, 6))
            # when does this team's baton reach each exchange point?
            team["swap"] = []
            for x in ex:
                lo, hi = 0.0, RUN + 3
                for _ in range(40):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if self._baton(team, mid) < x + ZONE else (lo, mid)
                team["swap"].append(lo)
            teams.append(team)
        return dict(place=place, teams=teams, finish=finish, ex=ex, seed=rnd.randrange(1 << 20))

    @staticmethod
    def _baton(team, tau):
        """How far this team's baton has travelled."""
        keys, off = team["keys"], 0.0
        for (t0, a), (t1, b) in zip(keys, keys[1:]):
            if tau <= t1:
                off = a + (b - a) * ease((tau - t0) / (t1 - t0))
                break
        else:
            off = keys[-1][1]
        return _dist(tau) + off

    # ------------------------------------------------------------- runners
    def _runners(self, plan, team, tau):
        """Yield (x, pose, look, near item, far item) for runners of one team."""
        X = self._baton(team, tau)
        leg = sum(tau >= s for s in team["swap"])
        # after the finish the anchor eases down
        done = None
        for k in range(max(0, leg - 1), min(4, leg + 2)):
            look = team["looks"][k]
            if k == leg:                                     # has the baton
                x = X
                if k:
                    x += 6 * (1 - ease((tau - team["swap"][k - 1]) / .7))
                if k == 0 and tau <= 0:
                    p = CROUCH if tau < -1.0 else blend(CROUCH, SETPOS, (tau + 1.0) / .35)
                    yield x, p, look, BATON, None
                    continue
                p = run_pose(x / 5.6 + team["ph"], 1.0, 12)
                if k == 0 and tau < .8:
                    p = blend(SETPOS, p, .35 + tau / .8)
                    p = dict(p, lean=60 - 48 * ease(tau / .8))
                if k < 3:                                    # reaching for the hand-off
                    r = ease((tau - team["swap"][k] + .42) / .2)
                    if r > 0:
                        p = dict(p, na=p["na"] + (82 - p["na"]) * r, nw=p["nw"] + (88 - p["nw"]) * r)
                if k and tau - team["swap"][k - 1] < .3:     # hand still trailing after the grab
                    r = 1 - ease((tau - team["swap"][k - 1]) / .3)
                    p = dict(p, na=p["na"] + (-78 - p["na"]) * r, nw=p["nw"] + (-84 - p["nw"]) * r)
                yield x, p, look, BATON, None
            elif k == leg + 1 and k < 4:                     # waiting, then accelerating away
                te = team["swap"][k - 1]
                x0 = plan["ex"][k - 1] + 6
                u = tau - (te - WARM)
                if u <= 0:
                    p = dict(WAITING, lean=24 + 2 * math.sin(tau * 9 + k))
                    yield x0, p, look, None, None
                else:
                    x = x0 + ZONE * (u / WARM) ** (V * WARM / ZONE)
                    p = run_pose(x / 5.6 + team["ph"], .45 + .55 * u / WARM, 14)
                    r = ease((u - WARM + .45) / .2)
                    p = dict(p, na=p["na"] + (-78 - p["na"]) * r, nw=p["nw"] + (-84 - p["nw"]) * r)
                    yield x, p, look, None, None
            elif k == leg - 1:                               # just passed it on, slowing down
                te = team["swap"][k]
                u = tau - te
                q = min(u, 1.3)
                x = plan["ex"][k] + ZONE + V * .92 * (q - q * q / 2.6)
                p = run_pose(x / 5.6 + team["ph"], max(.25, 1 - u / 1.5), 6) if u < 1.3 else \
                    blend(run_pose(x / 5.6 + team["ph"], .25), CHEER, (u - 1.3) / .3)
                yield x, p, look, None, None

    def _anchor_end(self, plan, team, tau):
        """After its own finish a team coasts to a stop and celebrates or puffs."""
        lo, hi = RUN - 2, RUN + 3
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self._baton(team, mid) < plan["finish"] else (lo, mid)
        return lo

    # ------------------------------------------------------------- drawing
    def _draw(self, img, d, plan, t, night):
        tau = t - SET
        us = plan["teams"][2]
        X = self._baton(us, tau)
        # camera leans toward whoever is around us
        pack = sum(max(-40, min(40, self._baton(q, tau) - X)) for q in plan["teams"]) / 3
        look = self.w * (.44 if tau > 0 else .36)
        cam = X + pack * .45 * min(1, max(0, tau)) - look
        if tau > RUN:
            stop = plan["finish"] + 39 - self.w * .24
            cam = cam + (stop - cam) * ease((tau - RUN) / 1.0)
        cam = int(round(cam))
        excite = 1 if tau > RUN - 2.5 and tau < RUN + 3.5 else 0
        self.backdrop(img, cam, night, excite, t)
        self._track(d, cam, plan, night)
        if tau > 0:
            self._tape(d, cam, plan, tau)
        for team in plan["teams"]:
            gy = self.oy + 21 + team["lane"] * 4
            if "end" not in team:
                team["end"] = self._anchor_end(plan, team, tau)
            if tau > team["end"]:
                u = tau - team["end"]
                q = min(u, 1.1)
                x = plan["finish"] + V * (q - q * q / 2.2) * (.5 + .25 * team["lane"])
                first = team["end"] == min(q2.get("end", 1e9) for q2 in plan["teams"])
                rest = CHEER if first or team["lane"] == 2 and plan["place"] == 1 else \
                    dict(lean=44, nt=20, ns=-12, ft=-4, fs=-24, na=30, nw=10, fa=26, fw=8)
                p = run_pose(x / 5.6 + team["ph"], max(.3, 1 - u / 1.6), 4)
                up = 0
                if first:
                    p = dict(p, na=112, nw=162, fa=-112, fw=-162)
                if u > 1.1:
                    p = blend(p, rest, (u - 1.1) / .3)
                    up = abs(math.sin(u * 7)) * 2 if first else 0
                self._one(img, d, x - cam, gy - up, p, team["looks"][3], BATON, gy)
                continue
            for x, p, lk, near, far in self._runners(plan, team, tau):
                if -14 < x - cam < self.w + 14:
                    self._one(img, d, x - cam, gy, p, lk, near, gy)
        self._hud(img, d, plan, tau, X)
        self.wipe(d, t, self.ROUND)

    @staticmethod
    def _one(img, d, x, gy, p, look, item, ground):
        d.line([(x - 3, ground + 1), (x + 3, ground + 1)], fill=(92, 32, 24))
        draw_athlete(img, x, gy - reach(p), p, look, near_item=item)

    def _track(self, d, cam, plan, night):
        dim = .38 if night else 0
        c = lambda col: mix(col, (0, 0, 20), dim)
        oy = self.oy
        d.rectangle([0, oy + 18, self.w, self.h], fill=c((196, 74, 54)))
        d.line([(0, oy + 18), (self.w, oy + 18)], fill=c((245, 245, 245)))
        for y in (23, 27, 31):
            d.line([(0, oy + y), (self.w, oy + y)], fill=c((232, 196, 186)))
        # exchange zones: shaded with yellow marks
        for x in plan["ex"]:
            a, b = int(x - 4 - cam), int(x + ZONE + 16 - cam)
            if b > 0 and a < self.w:
                for y in (19, 24, 28):
                    d.rectangle([a, oy + y, b, oy + y + (3 if y == 19 else 2)], fill=c((172, 58, 82)))
                for q in (a, b):
                    d.line([(q, oy + 19), (q, self.h)], fill=c((255, 220, 60)))
        for x in range(int(cam // 40) * 40, int(cam + self.w) + 40, 40):     # speed ticks
            d.point([(x - cam, oy + 19)], fill=c((250, 225, 215)))
        for lane, (y0, y1) in enumerate(((19, 22), (24, 26), (28, 31))):     # staggered start
            s = int(8 + STAGGER * (2 - lane) - cam)
            d.line([(s, oy + y0), (s, oy + y1)], fill=WHITE)
        f = int(plan["finish"] + 3 - cam)
        if f < self.w + 4:
            for y in range(oy + 19, self.h):
                for i in range(4):
                    d.point([(f + i, y)], fill=(245, 245, 245) if (i // 2 + y // 2) % 2 else (20, 20, 26))
            d.line([(f + 5, oy + 6), (f + 5, oy + 18)], fill=(225, 225, 235))

    def _tape(self, d, cam, plan, tau):
        """The finishing tape: breaks across the winner's chest."""
        f = int(plan["finish"] + 5 - cam)
        lead = max(self._baton(q, tau) for q in plan["teams"]) - plan["finish"]
        if not -20 < f < self.w + 60 or lead > 70:
            return
        y0, y1 = self.oy + 11, self.oy + 20
        if lead < 0:
            d.line([(f + 3, y0), (f, y1)], fill=(255, 90, 90))
        else:
            for q in range(14):
                x = f + min(lead, 46) - q * .7 + 2 * math.sin(tau * 14 + q)
                d.point([(int(x), int(y0 + 3 + q * .5 + lead * .1))], fill=(255, 90, 90))

    def _hud(self, img, d, plan, tau, X):
        if not self.show_hud:
            return
        if tau < 0:
            if tau > -1.0:
                self.title(img, "SET", WHITE, side=True)
            elif tau > -2.0:
                self.left(img, "ON YOUR MARKS")
            return
        if tau < .8:
            self.title(img, "GO!", GREEN, side=True)
            return
        place = plan["place"]
        if tau > RUN + .25:
            txt = {1: "WINNERS!", 2: "2ND PLACE", 3: "3RD PLACE"}[place]
            e = tau - RUN
            col = {1: GOLD if int(e * 5) % 2 or e > 2 else WHITE, 2: (215, 225, 240), 3: (240, 160, 90)}[place]
            if place == 1:
                self.confetti(d, e - .2, plan["seed"])
            self.title(img, txt, col, side=True)
            return
        us = plan["teams"][2]
        now = 1 + sum(self._baton(q, min(tau, RUN)) > X for q in plan["teams"][:2])
        leg = 1 + sum(tau >= s for s in us["swap"])
        self.left(img, "LEG %d/4" % leg if self.w >= 96 else "%d/4" % leg)
        self.right(img, {1: "1ST", 2: "2ND", 3: "3RD"}[now], GOLD if now == 1 else WHITE)
        # how far round everyone is
        if self.w >= 96:
            x0, x1 = 38, self.w - 24
            y = self.oy + 4
            d.line([(x0, y), (x1, y)], fill=(30, 34, 60))
            for q in (1, 2, 3):
                d.point([(x0 + (x1 - x0) * q // 4, y)], fill=(150, 155, 180))
            for q in plan["teams"]:
                x = x0 + int((x1 - x0) * min(1, self._baton(q, tau) / plan["finish"]))
                d.rectangle([x, y - 1, x + 1, y + 1], fill=q["shirt"])
