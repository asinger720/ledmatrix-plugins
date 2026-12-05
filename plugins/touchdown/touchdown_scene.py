"""
Touchdown - scene renderer.

Side view of a football play from the 35-yard line. Every play is either a
deep pass (QB drops back, the receiver beats his man, makes the catch and
outruns the corner's dive) or a run (handoff, cut through the line, juke the
linebacker, stiff-arm past the safety). The camera follows the ball all the
way to the end zone; then the ref signals touchdown, the scorer spikes it,
the crowd jumps and TOUCHDOWN! flashes with fireworks.

Pure Pillow, no LEDMatrix imports. Laid out at a 32px-tall design scale and
multiplied up for taller panels. render(t) is deterministic.
"""

import math

from PIL import Image, ImageDraw

# ------------------------------------------------------------------ sprites
# Face RIGHT; mirrored for the defense. Bottom row = feet.
# h helmet  f facemask  s skin  j jersey  n number/trim  p pants  k cleats
RUN_A = [
    "...hhh...",
    "..hhhhf..",
    "..hhhsf..",
    "...hhh...",
    "..jjjjj..",
    ".jjjnjjj.",
    ".sjjnjjs.",
    "..jjjjj..",
    "..ppppp..",
    "..pp.pp..",
    ".pp...pp.",
    ".p.....p.",
    "kk.....kk",
]
RUN_B = [
    "...hhh...",
    "..hhhhf..",
    "..hhhsf..",
    "...hhh...",
    "..jjjjj..",
    ".jjjnjjj.",
    "..sjnjs..",
    "..jjjjj..",
    "..ppppp..",
    "...ppp...",
    "...pp....",
    "...p.p...",
    "..kk.kk..",
]
STAND = [
    "...hhh...",
    "..hhhhf..",
    "..hhhsf..",
    "...hhh...",
    "..jjjjj..",
    ".jjjnjjj.",
    ".sjjnjjs.",
    ".sjjjjjs.",
    "..ppppp..",
    "..pp.pp..",
    "..pp.pp..",
    "..p...p..",
    ".kk...kk.",
]
STANCE = [
    "...hhh...",
    "..hhhhf..",
    ".jjhhhf..",
    "jjjjjjs..",
    "jnjjjj.s.",
    "ppjjj..s.",
    "pp.pp....",
    "p...pp...",
    "kk...kk..",
]
BLOCK = [
    "....hhh..",
    "...hhhhf.",
    "...hhhsf.",
    "..jjjhh..",
    ".jjjjjjss",
    ".jnjjjj..",
    "..jjjjj..",
    "..ppppp..",
    "..pp.pp..",
    ".pp...pp.",
    "pp.....p.",
    "k......kk",
]
THROW = [
    "s........",
    "s..hhh...",
    ".shhhhf..",
    "..shhhf..",
    "..jjjj...",
    ".jjjnjj..",
    ".jjjnjjs.",
    "..jjjjj..",
    "..ppppp..",
    "..pp.pp..",
    ".pp...pp.",
    ".p.....p.",
    "kk.....kk",
]
CATCH = [
    "..s...s..",
    "..s...s..",
    "..shhhs..",
    "..hhhhf..",
    "..hhhsf..",
    "...hhh...",
    "..jjjjj..",
    ".jjjnjj..",
    "..jjnjj..",
    "..ppppp..",
    "..pp.pp..",
    ".pp...pp.",
    "kk.....kk",
]
STIFF = [   # stiff-arm: arm straight out front
    "...hhh...",
    "..hhhhf..",
    "..hhhsf..",
    "...hhh...",
    "..jjjjjss",
    ".jjjnjj..",
    ".sjjnjj..",
    "..jjjjj..",
    "..ppppp..",
    "..pp.pp..",
    ".pp...pp.",
    ".p.....p.",
    "kk.....kk",
]
DIVE = [
    "........hhh.",
    "kpppjjjjhhhf",
    "kpp.jjjjjhhf",
    "....jjjj.ss.",
]
REF = [
    "...www...",
    "..wwwww..",
    "...sss...",
    "...sss...",
    ".szZzZzs.",
    "s.ZzZzZ.s",
    "..zZzZz..",
    "..ZzZzZ..",
    "..bbbbb..",
    "..bb.bb..",
    "..bb.bb..",
    "..bb.bb..",
    ".kk..kk..",
]
REF_TD = [
    "s.......s",
    "s..www..s",
    "s.wwwww.s",
    "s..sss..s",
    ".s.sss.s.",
    "..zZzZz..",
    "..ZzZzZ..",
    "..zZzZz..",
    "..ZzZzZ..",
    "..bbbbb..",
    "..bb.bb..",
    "..bb.bb..",
    "..bb.bb..",
    ".kk..kk..",
]
REF_PAL = {"w": (240, 240, 240), "s": (241, 194, 160), "z": (20, 20, 20),
           "Z": (235, 235, 235), "b": (25, 25, 30), "k": (15, 15, 15)}
BALL = ["bwb", "bbb"]
BALL_PAL = {"b": (150, 80, 30), "w": (245, 245, 245)}

FONT = {
    "T": ["111", "010", "010", "010", "010"],
    "O": ["0110", "1001", "1001", "1001", "0110"],
    "U": ["1001", "1001", "1001", "1001", "0110"],
    "C": ["0111", "1000", "1000", "1000", "0111"],
    "H": ["1001", "1001", "1111", "1001", "1001"],
    "D": ["1110", "1001", "1001", "1001", "1110"],
    "W": ["10001", "10001", "10101", "11011", "10001"],
    "N": ["1001", "1101", "1011", "1001", "1001"],
    "!": ["1", "1", "1", "0", "1"],
}
DIGITS = {
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
}

CYCLE = 12.0           # seconds per play at speed 1.0
T_SNAP = 1.0
SKINS = [(255, 212, 178), (241, 194, 160), (150, 100, 70), (205, 150, 110),
         (110, 70, 45), (255, 220, 190), (180, 125, 85)]
CROWD_SHIRTS = [(220, 40, 40), (30, 70, 160), (240, 240, 240), (250, 200, 40),
                (40, 150, 70), (150, 60, 170), (240, 120, 30)]
FIREWORK_COLORS = [(255, 70, 70), (80, 160, 255), (255, 220, 60), (120, 255, 120),
                   (255, 120, 230), (255, 255, 255)]


def _clamp(v):
    return max(0, min(255, int(v)))


def _mix(a, b, f):
    return tuple(_clamp(a[i] + (b[i] - a[i]) * f) for i in range(3))


def _dim(c, f):
    return tuple(_clamp(x * f) for x in c)


def _rnd(i, salt=0):
    v = (i * 2654435761 + salt * 40503 + 12345) & 0xFFFFFFFF
    v ^= v >> 15
    v = (v * 2246822519) & 0xFFFFFFFF
    v ^= v >> 13
    return (v & 0xFFFF) / 65535.0


def _path(t, keys):
    """Piecewise-linear value at time t from [(time, value), ...]."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            f = (t - t0) / max(1e-6, t1 - t0)
            return v0 + (v1 - v0) * f
    return keys[-1][1]


class TouchdownScene:

    def __init__(self, width, height, speed=1.0,
                 offense_color=(30, 90, 200), offense_pants=(235, 235, 240),
                 defense_color=(200, 40, 45), defense_pants=(235, 235, 240),
                 star_skin=(255, 212, 178), play_type="mix", sky_mode="night",
                 show_fireworks=True, show_text=True):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.play_type = play_type
        self.sky_mode = sky_mode
        self.night = sky_mode == "night"
        self.show_fireworks = show_fireworks
        self.show_text = show_text

        dh = self.dh
        self.horizon = dh - 15           # top of the field (far sideline)
        self.feet0 = self.horizon + 5    # feet of a player at depth 0 (far)
        self.yard = 4                    # px per yard
        self.goal = self._yx(100)
        self.end_line = self._yx(110)
        self.los = self._yx(65)          # snap from the opponent's 35
        self.cam_max = self.end_line + 14 - self.dw

        oc, dc = tuple(offense_color), tuple(defense_color)

        def pal(team_c, pants, skin):
            return {"h": team_c, "f": (170, 170, 180), "s": skin, "j": team_c,
                    "n": (245, 245, 245), "p": tuple(pants), "k": (20, 20, 25)}
        self.pal_o = [pal(oc, offense_pants, SKINS[i % len(SKINS)]) for i in range(8)]
        self.pal_d = [pal(dc, defense_pants, SKINS[(i + 3) % len(SKINS)]) for i in range(8)]
        self.pal_star = pal(oc, offense_pants, tuple(star_skin))
        self.offense_c, self.defense_c = oc, dc

        self.fans = [{"x": x + (r % 2) * 2, "row": r,
                      "shirt": _dim(CROWD_SHIRTS[int(_rnd(x * 7 + r, 3) * 7) % 7], 0.55),
                      "skin": _dim(SKINS[int(_rnd(x * 7 + r, 4) * 7) % 7], 0.75),
                      "ph": _rnd(x + r * 31, 5) * 6.28}
                     for x in range(0, self.end_line + 40, 4) for r in range(3)]
        self.stars = [(int(_rnd(i, 7) * (self.dw + 40)), int(_rnd(i, 8) * max(1, self.horizon - 11)))
                      for i in range(max(8, self.dw // 8))]

    def _yx(self, yards):
        return 20 + yards * self.yard

    def _feet(self, depth):
        return self.feet0 + depth * 2.2

    # ------------------------------------------------------------ the play
    def _kind(self, i):
        if self.play_type in ("pass", "run"):
            return self.play_type
        return "pass" if _rnd(i, 21) < 0.5 else "run"

    def _play(self, kind, t):
        """Everyone's position/pose at time t, plus where the ball is."""
        L, G = self.los, self.goal
        P = {}   # role -> dict(x, d, pose, face, team, pal)

        def put(role, x, d, team, pose=None, face=None, pal=None, xs=None):
            P[role] = {"x": x, "d": d, "team": team, "pose": pose,
                       "face": face if face is not None else (1 if team == "o" else -1),
                       "pal": pal, "xs": xs}

        snap = t >= T_SNAP
        # --- lines: three blockers vs three rushers, at different depths
        for j, d in enumerate((0.0, 2.0, 4.0)):
            if not snap:
                put("ol%d" % j, L - 6, d, "o", "stance", pal=self.pal_o[j])
                put("dl%d" % j, L + 6, d, "d", "stance", pal=self.pal_d[j])
            else:
                push = min(1.0, (t - T_SNAP) / 0.4)
                wob = math.sin(t * 9 + j) * 0.8
                put("ol%d" % j, L - 6 + 3 * push + wob, d, "o", "block", pal=self.pal_o[j])
                put("dl%d" % j, L + 6 - 3 * push + wob, d, "d", "block", pal=self.pal_d[j])

        ball = None
        carrier = None
        if kind == "run":
            qb_x = _path(t, [(0, L - 14), (T_SNAP + 0.3, L - 14), (T_SNAP + 0.7, L - 16),
                             (T_SNAP + 1.4, L - 18)])
            put("qb", qb_x, 2.0, "o", "stand" if t > T_SNAP + 0.9 else None, pal=self.pal_o[3])
            rb_keys = [(0, L - 24), (T_SNAP + 0.3, L - 24), (T_SNAP + 0.7, L - 17),
                       (T_SNAP + 1.4, L + 2), (T_SNAP + 2.2, L + 26), (T_SNAP + 3.3, L + 70),
                       (T_SNAP + 4.6, G + 2), (T_SNAP + 5.4, G + 22), (T_SNAP + 6.0, G + 26)]
            rb_d = _path(t, [(0, 3.0), (T_SNAP + 1.0, 3.0), (T_SNAP + 1.4, 1.0),
                             (T_SNAP + 2.0, 1.0), (T_SNAP + 2.3, 3.5), (T_SNAP + 3.6, 3.5),
                             (T_SNAP + 4.0, 2.0)])
            rb_x = _path(t, rb_keys)
            t_juke, t_stiff = T_SNAP + 2.15, T_SNAP + 3.7
            pose = None
            if t_stiff - 0.2 <= t < t_stiff + 0.35:
                pose = "stiff"
            put("rb", rb_x, rb_d, "o", pose, pal=self.pal_star)
            carrier = "rb"
            # linebacker reads it, dives where the runner was before the cut
            lb_x = _path(t, [(0, L + 22), (T_SNAP + 1.2, L + 22), (t_juke - 0.15, L + 25)])
            if t >= t_juke - 0.15:
                k = min(1.0, (t - (t_juke - 0.15)) / 0.35)
                put("lb", lb_x - 5 * k, 1.0, "d", "dive", pal=self.pal_d[3])
            else:
                put("lb", lb_x, _path(t, [(0, 3.0), (T_SNAP + 1.2, 2.0), (t_juke, 1.0)]),
                    "d", None, pal=self.pal_d[3])
            # safety comes up, gets stiff-armed and falls off
            s_x = _path(t, [(0, L + 62), (T_SNAP + 1.0, L + 62), (t_stiff, rb_x_at(rb_keys, t_stiff) + 8)])
            if t >= t_stiff + 0.1:
                k = min(1.0, (t - t_stiff - 0.1) / 0.4)
                put("s", s_x - 4 * k, 3.5 + 0.5 * k, "d", "dive", pal=self.pal_d[4])
            else:
                put("s", s_x, 3.5, "d", None, pal=self.pal_d[4])
            # corner and receiver run their routes on the far side
            put("wr", _path(t, [(0, L - 8), (T_SNAP, L - 8), (T_SNAP + 2.5, L + 50),
                                (T_SNAP + 5, L + 90)]), 0.0, "o", None, pal=self.pal_o[4])
            put("cb", _path(t, [(0, L + 10), (T_SNAP, L + 10), (T_SNAP + 2.5, L + 54),
                                (T_SNAP + 5, L + 88)]), 0.5, "d", None, face=-1 if t < T_SNAP + 0.3 else 1,
                pal=self.pal_d[5])
            # ball
            if t < T_SNAP:
                ball = (L - 2, self._feet(2) - 1)
            elif t < T_SNAP + 0.3:
                f = (t - T_SNAP) / 0.3
                ball = (L - 2 + (qb_x + 4 - (L - 2)) * f, self._feet(2) - 1 - 6 * math.sin(f * math.pi))
            elif t < T_SNAP + 0.7:
                ball = None
                carrier = "qb"
            score_t = _path_time(rb_keys, G)
        else:
            qb_x = _path(t, [(0, L - 14), (T_SNAP + 0.3, L - 14), (T_SNAP + 1.1, L - 22),
                             (T_SNAP + 3.0, L - 22)])
            t_throw = T_SNAP + 1.45
            pose = None
            if T_SNAP + 1.1 <= t < t_throw:
                pose = "throw"
            elif t >= T_SNAP + 1.1:
                pose = "stand"
            put("qb", qb_x, 2.0, "o", pose, pal=self.pal_o[3])
            put("rb", _path(t, [(0, L - 24), (T_SNAP, L - 24), (T_SNAP + 0.8, L - 12)]), 3.0, "o",
                "block" if t > T_SNAP + 0.8 else None, pal=self.pal_o[5])
            put("lb", _path(t, [(0, L + 22), (T_SNAP, L + 22), (T_SNAP + 0.9, L + 8)]), 3.0, "d",
                "block" if t > T_SNAP + 0.9 else None, pal=self.pal_d[3])
            t_catch = T_SNAP + 3.25
            wr_keys = [(0, L - 8), (T_SNAP, L - 8), (T_SNAP + 0.5, L + 4), (t_catch, L + 92),
                       (t_catch + 1.35, G + 4), (t_catch + 2.0, G + 22), (t_catch + 2.5, G + 26)]
            wr_x = _path(t, wr_keys)
            wr_d = _path(t, [(0, 0.0), (T_SNAP + 1.0, 0.0), (t_catch, 1.5)])
            pose = "catch" if t_catch - 0.25 <= t < t_catch + 0.1 else None
            put("wr", wr_x, wr_d, "o", pose, pal=self.pal_star)
            # corner trails the receiver and dives after the catch, missing
            cb_x = _path(t, [(0, L + 10), (T_SNAP, L + 10), (T_SNAP + 0.6, L + 12),
                             (t_catch, L + 84), (t_catch + 0.3, L + 96)])
            if t >= t_catch + 0.3:
                k = min(1.0, (t - t_catch - 0.3) / 0.35)
                put("cb", cb_x + 6 * k, 1.0, "d", "dive", face=1, pal=self.pal_d[5])
            else:
                put("cb", cb_x, _path(t, [(0, 0.5), (t_catch, 1.0)]), "d", None,
                    face=-1 if t < T_SNAP + 0.3 else 1, pal=self.pal_d[5])
            # safety comes over too late
            put("s", _path(t, [(0, L + 62), (T_SNAP + 1.5, L + 62), (t_catch + 1.2, G - 6)]),
                _path(t, [(0, 4.0), (t_catch, 3.0)]), "d", None,
                face=-1 if t < T_SNAP + 1.5 else 1, pal=self.pal_d[4])
            # ball: snap, held, thrown in a high arc, caught
            if t < T_SNAP:
                ball = (L - 2, self._feet(2) - 1)
            elif t < T_SNAP + 0.3:
                f = (t - T_SNAP) / 0.3
                ball = (L - 2 + (qb_x + 4 - (L - 2)) * f, self._feet(2) - 1 - 6 * math.sin(f * math.pi))
            elif t < t_throw:
                carrier = "qb"
            elif t < t_catch:
                f = (t - t_throw) / (t_catch - t_throw)
                x0, y0 = _path(t_throw, [(0, L - 14), (T_SNAP + 0.3, L - 14), (T_SNAP + 1.1, L - 22),
                                         (T_SNAP + 3.0, L - 22)]) + 2, self._feet(2) - 14
                x1, y1 = _path(t_catch, wr_keys) + 4, self._feet(1.5) - 14
                ball = (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f - (y0 - 2) * math.sin(f * math.pi))
            else:
                carrier = "wr"
            score_t = _path_time(wr_keys, G)
        if carrier is None and ball is None:
            carrier = "rb" if kind == "run" else "wr"
        return P, ball, carrier, score_t

    # ------------------------------------------------------------ drawing
    def _put(self, px, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < self.dw and 0 <= y < self.dh:
            px[x, y] = c

    def _blit(self, px, art, x0, y0, pal, flip=False):
        for y, row in enumerate(art):
            if flip:
                row = row[::-1]
            for x, ch in enumerate(row):
                if ch != ".":
                    self._put(px, int(round(x0)) + x, int(round(y0)) + y, pal[ch])

    def _text(self, px, s, y, color, font=FONT):
        width = sum(len(font[ch][0]) + 1 for ch in s) - 1
        x = (self.dw - width) // 2
        for pass_, col in ((1, (0, 0, 0)), (0, color)):
            xx = x
            for ch in s:
                g = font[ch]
                for gy, row in enumerate(g):
                    for gx, bit in enumerate(row):
                        if bit == "1":
                            self._put(px, xx + gx + pass_, y + gy + pass_, col)
                xx += len(g[0]) + 1

    def _small(self, px, s, x, y, color):
        for ch in s:
            for gy, row in enumerate(DIGITS[ch]):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        self._put(px, x + gx, y + gy, color)
            x += 4

    def _background(self, img, px, cam, t, cheer_t):
        dw, dh, hz = self.dw, self.dh, self.horizon
        draw = ImageDraw.Draw(img)
        night = self.night
        top, low = ((3, 5, 22), (22, 30, 70)) if night else ((60, 130, 230), (165, 210, 250))
        stands_top = hz - 9
        for y in range(stands_top):
            draw.line((0, y, dw - 1, y), fill=_mix(top, low, y / max(1, stands_top - 1)))
        if night:
            for sx, sy in self.stars:
                self._put(px, int((sx - cam * 0.08) % (dw + 40)) - 20, sy, (150, 150, 180))
        # light banks on poles above the stands (slow parallax)
        for i in range(-1, 4):
            lx = int(i * 90 - cam * 0.5) % (dw + 90) - 45
            for y in range(max(0, stands_top - 6), stands_top):
                self._put(px, lx, y, (110, 110, 120))
            for dx in range(-3, 4):
                self._put(px, lx + dx, max(0, stands_top - 7),
                          (255, 250, 220) if night else (215, 215, 205))
        # stands + crowd (parallax slightly slower than the field)
        for y in range(stands_top, hz - 1):
            draw.line((0, y, dw - 1, y), fill=(38, 38, 52) if y % 2 else (30, 30, 42))
        draw.line((0, hz - 1, dw - 1, hz - 1), fill=(70, 70, 80))
        pcam = cam * 0.9
        for f in self.fans:
            vx = f["x"] - pcam
            if not -1 <= vx < dw:
                continue
            y = stands_top + 1 + f["row"] * 3
            hop = 0
            if cheer_t is not None and cheer_t >= 0:
                hop = 1 if math.sin(cheer_t * 14 + f["ph"]) > 0 else 0
            self._put(px, vx, y - hop, f["skin"])
            self._put(px, vx, y + 1 - hop, f["shirt"])
        # field with yard stripes
        for vx in range(dw):
            wx = vx + cam
            if self.goal <= wx < self.end_line:
                col = _mix(self.offense_c, (20, 100, 40), 0.45)       # end zone
            else:
                col = (34, 135, 50) if (int((wx - 20) // (5 * self.yard)) % 2) else (30, 120, 45)
            draw.line((vx, hz, vx, dh - 1), fill=col)
            if wx >= self.end_line + 6:
                draw.line((vx, hz, vx, dh - 1), fill=(30, 30, 40))
        # yard lines every 5 yards, goal line and end line brighter
        for yd in range(0, 111, 5):
            vx = self._yx(yd) - cam
            if 0 <= vx < dw:
                c = (255, 255, 255) if yd in (100, 110) else (215, 230, 215)
                draw.line((vx, hz, vx, dh - 1), fill=c)
        # yard numbers along the far side
        for yd in range(10, 100, 10):
            n = str(yd if yd <= 50 else 100 - yd)
            vx = self._yx(yd) - cam - 3
            if -8 <= vx < dw:
                self._small(px, n, int(vx), hz + 1, (225, 235, 225))
        # goalpost at the end line
        gx = self.end_line - cam
        post = (250, 210, 40)
        if -6 <= gx < dw + 6:
            for y in range(int(self._feet(0)) - 12, int(self._feet(1.5))):
                self._put(px, gx, y, post)
            cross = int(self._feet(0)) - 12
            for dx in range(-3, 4):
                self._put(px, gx + dx, cross, post)
            for y in range(cross - 9, cross):
                self._put(px, gx - 3, y, post)
                self._put(px, gx + 3, y, post)

    def _fireworks(self, px, dt):
        horizon = self.horizon - 9
        for b in range(8):
            age = dt - (0.35 + b * 0.55)
            if not 0 <= age < 1.1:
                continue
            cx = 8 + _rnd(b, 11) * (self.dw - 16)
            cy = 3 + _rnd(b, 12) * max(2, horizon - 6)
            col = FIREWORK_COLORS[int(_rnd(b, 13) * len(FIREWORK_COLORS)) % len(FIREWORK_COLORS)]
            if age < 0.25:
                self._put(px, cx, horizon + (cy - horizon) * (age / 0.25), (255, 230, 180))
                continue
            r = (age - 0.25) / 0.85
            rad, fadef = 1 + r * 6, max(0.0, 1 - r * r)
            for k in range(12):
                a = k * math.pi / 6 + b
                self._put(px, cx + math.cos(a) * rad, cy + math.sin(a) * rad * 0.8 + r * 2,
                          _dim(col, fadef))
            if r < 0.3:
                self._put(px, cx, cy, (255, 255, 255))

    # ------------------------------------------------------------- render
    def render(self, t):
        t = t * self.speed
        i = int(t // CYCLE)
        if self.sky_mode == "alternate":
            self.night = i % 2 == 1
        else:
            self.night = self.sky_mode == "night"
        t = t % CYCLE
        kind = self._kind(i)
        P, ball, carrier, score_t = self._play(kind, t)

        # camera: follow the ball (or whoever has it)
        if ball is not None:
            focus = ball[0]
        else:
            focus = P[carrier]["x"] + 4
        cam = int(max(0, min(self.cam_max, focus - self.dw * 0.45)))
        cheer = t - score_t if t >= score_t else None

        img = Image.new("RGB", (self.dw, self.dh))
        px = img.load()
        self._background(img, px, cam, t, cheer)

        # referee in the end zone signals the score
        rx = self.goal + 14 - cam
        ref = REF_TD if cheer is not None and cheer > 0.15 else REF
        self._blit(px, ref, rx, self._feet(0.3) - len(ref), REF_PAL)

        # players, far to near (speed from a short look behind/ahead)
        Pa = self._play(kind, max(0.0, t - 0.04))[0]
        Pb = self._play(kind, t + 0.04)[0]
        for role, p in sorted(P.items(), key=lambda kv: kv[1]["d"]):
            x, d = p["x"], p["d"]
            pose = p["pose"]
            if pose is None:
                # pick from motion (look a little ahead)
                if t < T_SNAP or abs(Pb[role]["x"] - Pa[role]["x"]) / 0.08 < 6:
                    art = STAND
                else:
                    art = RUN_A if int((t + d) * 8) % 2 == 0 else RUN_B
            else:
                art = {"stance": STANCE, "block": BLOCK, "throw": THROW, "catch": CATCH,
                       "stiff": STIFF, "dive": DIVE, "stand": STAND}[pose]
            if role == carrier and cheer is not None and cheer > 0.4:
                art = CATCH                                     # celebrates
            feet = self._feet(d)
            self._blit(px, art, x - 4 - cam, feet - len(art), p["pal"], flip=p["face"] < 0)
            if role == carrier and ball is None and not (cheer is not None and cheer > 0.3):
                self._blit(px, BALL, x - cam + (2 if p["face"] > 0 else -5), feet - 8, BALL_PAL)

        # spike after the score: ball bounces up out of the carrier's hand
        if cheer is not None and cheer > 0.3:
            c = P[carrier]
            q = cheer - 0.3
            bx = c["x"] + 6 + q * 6
            by = self._feet(c["d"]) - 3 - abs(math.sin(q * 6)) * 6 * max(0.0, 1 - q / 1.5)
            self._blit(px, BALL, bx - cam, by, BALL_PAL)
        if ball is not None:
            self._blit(px, BALL, ball[0] - 1 - cam, ball[1] - 1, BALL_PAL)

        if cheer is not None:
            if self.show_fireworks:
                self._fireworks(px, cheer)
            if self.show_text and cheer > 0.2:
                cols = [(255, 220, 60), (255, 255, 255), self.offense_c]
                self._text(px, "TOUCHDOWN!", 2, _mix(cols[int(cheer * 5) % 3], (255, 255, 255), 0.15))

        fade = 1.0
        if t < 0.3:
            fade = t / 0.3
        elif t > CYCLE - 0.6:
            fade = max(0.0, (CYCLE - t) / 0.6)
        if fade < 1.0:
            img = Image.eval(img, lambda v: int(v * fade))
        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img


def rb_x_at(keys, t):
    return _path(t, keys)


def _path_time(keys, x):
    """First time a (monotonic) x path reaches x."""
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if v0 < x <= v1:
            return t0 + (x - v0) / (v1 - v0) * (t1 - t0)
    return keys[-1][0]
