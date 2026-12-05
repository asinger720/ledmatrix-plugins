"""
Hoops Kid - full-court game renderer.

Two teams run the floor end to end: bring the ball up, maybe swing a pass,
shoot (twos and threes), make or miss, rebound, and go the other way. The
score is kept for both sides. Deterministic and time-driven: render(t) for
any t gives the same frame.

Pure PIL, no LEDMatrix imports. Drawn at a 32px-tall design scale; tall
panels are scaled up when that still leaves room for a full court.
"""

import math
from PIL import Image

# Legend: h hair  s skin  e eye  j jersey  n trim  p shorts  k sneaker
# Sprites face RIGHT; they are mirrored for players facing left.
RUN_A = [
    "..hhhh...",
    ".hhhhhh..",
    ".hhsses..",
    "..ssss...",
    "..nsn....",
    ".jjjjj...",
    "sjjnjjs..",
    "sjjjjj.s.",
    ".jjjjj..s",
    ".ppppp...",
    ".pp.pp...",
    ".ss..ss..",
    ".s....s..",
    "ss....ss.",
    "kk....kk.",
    "kkk...kkk",
]
RUN_B = [
    "..hhhh...",
    ".hhhhhh..",
    ".hhsses..",
    "..ssss...",
    "..nsn....",
    ".jjjjj...",
    "sjjnjjs..",
    "sjjjjj.s.",
    ".jjjjj..s",
    ".ppppp...",
    "..ppp....",
    "..sss....",
    "..s.s....",
    "..s.s....",
    ".kk.kk...",
    ".kkkkkk..",
]
STAND = [
    "..hhhh...",
    ".hhhhhh..",
    ".hhsses..",
    "..ssss...",
    "..nsn....",
    ".jjjjj...",
    "sjjnjjs..",
    "sjjjjjs..",
    ".jjjjj...",
    ".ppppp...",
    ".pp.pp...",
    ".ss.ss...",
    ".ss.ss...",
    ".ss.ss...",
    ".kk.kk...",
    "kkk.kkk..",
]
CROUCH = [
    "..hhhh...",
    ".hhhhhh..",
    ".hhsses..",
    "..ssss...",
    "..nsn.ss.",
    ".jjjjj.s.",
    "sjjnjjs..",
    ".sjjjj...",
    ".jjjjj...",
    ".ppppp...",
    ".pp.pp...",
    "ss...ss..",
    ".s...s...",
    "kk...kk..",
    "kkk..kkk.",
]
JUMP = [
    "......s..",
    "..hhhhs..",
    ".hhhhhhs.",
    ".hhsses..",
    "..ssss.s.",
    "..nsn.s..",
    ".jjjjjs..",
    ".jjnjj...",
    ".jjjjj...",
    ".ppppp...",
    ".pp.pp...",
    "..s..s...",
    "..s..s...",
    "..k..k...",
    ".kk..kk..",
]
SPRITE_W = 9

BALL = [".oo.", "oOoo", "ooOo", ".oo."]
BALL_PAL = {"o": (235, 110, 20), "O": (120, 45, 10)}

DIGITS = {
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
    "+": ["000", "010", "111", "010", "000"], "-": ["000", "000", "111", "000", "000"],
}

CYCLE = 6.0                  # seconds per possession at speed 1.0
# Extra players get a mix of looks so the teams don't read as clones.
EXTRA_LOOKS = [
    ((40, 30, 25), (241, 194, 160)), ((210, 160, 60), (255, 220, 190)),
    ((25, 20, 20), (150, 100, 70)), ((90, 50, 25), (205, 150, 110)),
]


def _clamp(v):
    return max(0, min(255, int(v)))


def _mix(a, b, f):
    return tuple(_clamp(a[i] + (b[i] - a[i]) * f) for i in range(3))


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _rnd(i, salt):
    v = (i * 2654435761 + salt * 40503 + 12345) & 0xFFFFFFFF
    v ^= v >> 15
    v = (v * 2246822519) & 0xFFFFFFFF
    v ^= v >> 13
    return (v & 0xFFFF) / 65535.0


class HoopsScene:

    def __init__(self, width, height, speed=1.0,
                 home_jersey=(30, 110, 230), away_jersey=(220, 40, 45),
                 hair=(120, 75, 35), skin=(255, 212, 178),
                 show_score=True, players_per_side="auto", jersey=None, **_):
        if jersey is not None:          # v1.0 setting name
            home_jersey = jersey
        self.w, self.h = width, height
        k = max(1, height // 32)
        while k > 1 and width // k < 64:
            k -= 1
        self.k = k
        self.dw = math.ceil(width / k)
        self.dh = math.ceil(height / k)
        self.speed = max(0.1, float(speed))
        self.show_score = show_score

        if players_per_side in (1, 2, "1", "2"):
            self.n = int(players_per_side)
        else:
            self.n = 2 if self.dw >= 100 else 1

        self.floor_y = self.dh - 4
        self.rim_y = max(10, self.floor_y - 16)
        self.left_lim = 17                      # sprite-center x range
        self.right_lim = self.dw - 17

        def team_pal(jersey_c, h, s):
            jersey_c = tuple(jersey_c)
            return {"h": tuple(h), "s": tuple(s), "e": (40, 30, 30), "j": jersey_c,
                    "n": (240, 240, 240), "p": _mix(jersey_c, (0, 0, 0), 0.4),
                    "k": (235, 235, 235)}

        # players: index 0..n-1 home, n..2n-1 away. Player 0 is "the kid".
        self.players = []
        for team, jersey_c in ((0, home_jersey), (1, away_jersey)):
            for j in range(self.n):
                if team == 0 and j == 0:
                    look = (hair, skin)
                else:
                    look = EXTRA_LOOKS[(team * 2 + j) % len(EXTRA_LOOKS)]
                self.players.append({"team": team, "pal": team_pal(jersey_c, *look)})
        self.score_cols = [tuple(home_jersey), tuple(away_jersey)]

        self._poss_cache = {}
        self._score_key, self._score_val = None, (0, 0)

    # ------------------------------------------------------------ the game
    def _plan(self, i):
        """Outcome of possession i (independent of the others)."""
        passes = self.n == 2 and _rnd(i, 1) < 0.4
        three = (not passes) and _rnd(i, 2) < 0.3
        make = _rnd(i, 3) < (0.5 if three else 0.68)
        shot_u = 0.57 if three else 0.72
        return {"pass": passes, "three": three, "make": make, "shot_u": shot_u,
                "pts": 3 if three else 2}

    def _ends(self, plan):
        """Where each role finishes the possession (u: 0 own end -> 1 attacking end)."""
        e = {"h": plan["shot_u"] if not plan["pass"] else 0.62,
             "dh": min(0.9, plan["shot_u"] + 0.1)}
        if self.n == 2:
            e["w"] = 0.84
            e["dw"] = 0.93
        else:
            e["dh"] = 0.9                       # 1v1: defender sits under the rim
        return e

    GAME_LEN = 40   # possessions per game (~4 min at speed 1), then 0-0 again

    def _roles(self, i):
        """Roles swap every possession and repeat every two."""
        if self.n == 2:
            return {"h": 0, "w": 1, "dh": 2, "dw": 3} if i % 2 == 0 else \
                   {"h": 3, "w": 2, "dh": 1, "dw": 0}
        return {"h": 0, "dh": 1} if i % 2 == 0 else {"h": 1, "dh": 0}

    def _possession(self, i):
        """Roles, start/end positions for possession i (closed form, any i)."""
        cached = self._poss_cache.get(i)
        if cached:
            return cached
        plan = self._plan(i)
        if i == 0:
            start = {"h": 0.08, "w": 0.2, "dh": 0.35, "dw": 0.5} if self.n == 2 \
                else {"h": 0.1, "dh": 0.4}
        else:
            pe = self._ends(self._plan(i - 1))
            if self.n == 2:
                start = {"h": 1 - pe["dw"], "w": 1 - pe["dh"],
                         "dh": 1 - pe["w"], "dw": 1 - pe["h"]}
            else:
                start = {"h": 1 - pe["dh"], "dh": 1 - pe["h"]}
        roles = self._roles(i)
        poss = {"roles": roles, "start": start, "end": self._ends(plan), "plan": plan,
                "dir": 1 if self.players[roles["h"]]["team"] == 0 else -1}
        if len(self._poss_cache) > 6:
            self._poss_cache.clear()
        self._poss_cache[i] = poss
        return poss

    def _score_before(self, i):
        """Score at the start of possession i, counted from the start of its game."""
        g0 = i - i % self.GAME_LEN
        key = (g0, i)
        if self._score_key == key:
            return self._score_val
        h = a = 0
        for j in range(g0, i):
            plan = self._plan(j)
            if plan["make"]:
                if self.players[self._roles(j)["h"]]["team"] == 0:
                    h += plan["pts"]
                else:
                    a += plan["pts"]
        self._score_key, self._score_val = key, (h, a)
        return h, a

    def _x(self, u, d):
        span = self.right_lim - self.left_lim
        return self.left_lim + u * span if d > 0 else self.right_lim - u * span

    # ------------------------------------------------------------ drawing
    def _blit(self, px, art, x0, y0, pal, flip=False):
        for y, row in enumerate(art):
            if flip:
                row = row[::-1]
            for x, ch in enumerate(row):
                if ch != ".":
                    X, Y = int(round(x0)) + x, int(round(y0)) + y
                    if 0 <= X < self.dw and 0 <= Y < self.dh:
                        px[X, Y] = pal[ch]

    def _text(self, px, s, x0, y0, color):
        x = x0
        for ch in s:
            g = DIGITS.get(ch)
            if g:
                for y, row in enumerate(g):
                    for dx, bit in enumerate(row):
                        if bit == "1" and 0 <= x + dx < self.dw and 0 <= y0 + y < self.dh:
                            px[x + dx, y0 + y] = color
            x += 4
        return x

    def _background(self, px):
        for y in range(self.dh):
            if y < self.floor_y:
                c = _mix((6, 8, 22), (18, 16, 30), y / max(1, self.floor_y))
            else:
                c = (150, 92, 45) if (y - self.floor_y) % 2 == 0 else (130, 78, 38)
            for x in range(self.dw):
                px[x, y] = c
        for x in range(3, self.dw, 7):
            for y in range(self.floor_y + 1, self.dh):
                px[x, y] = (115, 68, 32)
        for x in range(self.dw):
            px[x, self.floor_y] = (175, 115, 60)
        mid = self.dw // 2
        for y in range(self.floor_y, self.dh):
            px[mid, y] = (220, 220, 220)
        for x in (mid - 4, mid + 4):
            px[x, self.floor_y + 1] = (220, 220, 220)

    def _rim_x(self, side):
        """Left edge of the rim for side +1 (right hoop) or -1 (left hoop)."""
        return self.dw - 15 if side > 0 else 9

    def _rim_center(self, side):
        return self._rim_x(side) + 3

    def _hoop(self, px, side, net_stretch=0.0, rim_shake=0.0):
        rx = self._rim_x(side)
        bx = rx + 9 if side > 0 else rx - 3            # backboard column
        out = 1 if side > 0 else -1                    # toward the baseline
        pole = (90, 95, 110)
        for y in range(self.rim_y - 2, self.floor_y):
            for x in (bx + 3 * out, bx + 4 * out):
                if 0 <= x < self.dw:
                    px[x, y] = pole
        for dx in range(0, 4):
            x = bx + dx * out
            if 0 <= x < self.dw:
                px[x, self.rim_y - 2] = pole
        for y in range(self.rim_y - 9, self.rim_y + 2):
            edge = y in (self.rim_y - 9, self.rim_y + 1)
            px[bx, y] = (230, 230, 240)
            px[bx + out, y] = (230, 230, 240) if edge else (170, 175, 190)
        for y in (self.rim_y - 4, self.rim_y - 1):
            px[bx - out, y] = (220, 50, 40)
        ry = self.rim_y + int(round(rim_shake))
        x0, x1 = (rx, bx) if side > 0 else (bx + 1, rx + 7)
        for x in range(x0, x1):
            px[x, ry] = (240, 90, 30)
        for r in range(5 + int(net_stretch * 2)):
            y = ry + 1 + r
            inset = min(2, r // 2) - int(net_stretch * (r % 2))
            for x in range(x0 + inset, x1 - inset):
                if (x + r) % 2 == 0 and y < self.floor_y:
                    px[x, y] = (230, 230, 230) if r < 4 else (170, 170, 170)

    # ------------------------------------------------------------- render
    def render(self, t):
        t *= self.speed
        i = int(t // CYCLE)
        c = t % CYCLE
        P = self._possession(i)
        plan, roles, d = P["plan"], P["roles"], P["dir"]
        fy = self.floor_y
        hoop_side = d                                   # attacking hoop

        img = Image.new("RGB", (self.dw, self.dh))
        px = img.load()
        self._background(px)

        # ---- player positions (sprite-center x) over the possession
        dur = {"h": 3.0, "w": 2.4, "dh": 2.2, "dw": 1.8}
        pos, vel = {}, {}
        for role, pid in roles.items():
            s_u, e_u = P["start"][role], P["end"][role]
            T = dur[role]
            if role == "h" and plan["pass"]:
                T = 2.4
            u = s_u + (e_u - s_u) * _ease(c / T)
            u2 = s_u + (e_u - s_u) * _ease((c + 0.05) / T)
            pos[role] = self._x(u, d)
            vel[role] = (self._x(u2, d) - pos[role]) / 0.05

        shooter = "w" if plan["pass"] else "h"
        rebounder = "dw" if self.n == 2 else "dh"
        shoot_x = pos[shooter]
        rim_cx = self._rim_center(hoop_side)
        hand_off = 5                                    # ball ahead of the body

        # ---- ball
        net_stretch, rim_shake, ball = 0.0, 0.0, None
        pass_t0, pass_t1 = 2.4, 2.75
        if plan["pass"] and pass_t0 <= c < pass_t1:
            p = (c - pass_t0) / (pass_t1 - pass_t0)
            x0, x1 = pos["h"] + d * hand_off, pos["w"] - d * 2
            ball = (x0 + (x1 - x0) * p, fy - 9 - 3 * math.sin(p * math.pi))
        elif c < (pass_t0 if plan["pass"] else 3.0):
            ph = (c * 2.0) % 1.0
            hand_y, floor_b = fy - 9, fy - 3
            by = floor_b - (floor_b - hand_y) * abs(math.cos(ph * math.pi))
            ball = (pos["h"] + d * hand_off, by)
        elif c < 3.0:
            ball = (pos["w"] + d * 2, fy - 9)           # caught, holding
        elif c < 3.3:
            ball = (shoot_x + d * 3, fy - 10)           # gather
        elif c < 3.45:
            jump = math.sin((c - 3.3) / 0.5 * math.pi) * 4
            ball = (shoot_x + d * 1, fy - len(JUMP) - jump - 3)
        elif c < 4.3:
            p = (c - 3.45) / 0.85
            jump = math.sin(0.15 / 0.5 * math.pi) * 4
            x0, y0 = shoot_x + d * 1, fy - len(JUMP) - jump - 3
            tx = rim_cx if plan["make"] else rim_cx - d * 4
            y1 = self.rim_y - 3
            arc = max(3, min(16, min(y0, y1) - 2))
            ball = (x0 + (tx - x0) * p, y0 + (y1 - y0) * p - arc * math.sin(p * math.pi))
        else:
            q = c - 4.3
            reb_x = pos[rebounder]
            if plan["make"]:
                if q < 0.3:
                    ball = (rim_cx, self.rim_y - 3 + q / 0.3 * 8)
                    net_stretch = math.sin(q / 0.3 * math.pi)
                elif q < 0.9:
                    r = (q - 0.3) / 0.6
                    bx = rim_cx + (reb_x - rim_cx) * r
                    ball = (bx, fy - 3 - 6 * abs(math.sin(r * math.pi * 1.5)) * (1 - r * 0.6))
                else:
                    ball = (reb_x - d * 2, fy - 9)
            else:
                rim_shake = -1 if q < 0.1 else 0
                if q < 0.45:
                    r = q / 0.45
                    x0 = rim_cx - d * 4
                    ball = (x0 + (reb_x - x0) * r, self.rim_y - 3 - 7 * math.sin(r * math.pi * 0.8))
                else:
                    ball = (reb_x - d * 2, fy - 9)

        # ---- draw hoops (net on the attacking side reacts)
        self._hoop(px, hoop_side, net_stretch, rim_shake)
        self._hoop(px, -hoop_side)

        # ---- players: defense first, offense on top
        order = ["dw", "dh", "w", "h"] if self.n == 2 else ["dh", "h"]
        for role in order:
            pid = roles[role]
            x = pos[role]
            off = role in ("h", "w")
            if c < 4.4:
                face = d if off else -d
            else:
                face = -d                               # everyone turns for the break
            moving = abs(vel[role]) > 3
            art = (RUN_A if int(c * 4) % 2 == 0 else RUN_B) if moving else STAND
            lift = 0
            if role == shooter and 3.0 <= c < 3.3:
                art = CROUCH
            elif role == shooter and 3.3 <= c < 3.8:
                art = JUMP
                lift = math.sin((c - 3.3) / 0.5 * math.pi) * 4
            elif role == rebounder and not plan["make"] and 4.45 <= c < 4.85:
                art = JUMP
                lift = math.sin((c - 4.45) / 0.4 * math.pi) * 3
            y = fy - len(art) - lift
            self._blit(px, art, x - SPRITE_W // 2, y, self.players[pid]["pal"], flip=face < 0)

        if ball:
            self._blit(px, BALL, ball[0] - 1.5, ball[1] - 1.5, BALL_PAL)

        # ---- scoreboard + pop
        if self.show_score:
            h, a = self._score_before(i)
            scored = plan["make"] and c >= 4.4
            if scored:
                if self.players[roles["h"]]["team"] == 0:
                    h += plan["pts"]
                else:
                    a += plan["pts"]
            hs, as_ = str(h), str(a)
            total = len(hs) * 4 + 4 + len(as_) * 4 - 1
            x = self.dw // 2 - total // 2
            x = self._text(px, hs, x, 1, _mix(self.score_cols[0], (255, 255, 255), 0.25))
            x = self._text(px, "-", x, 1, (150, 150, 150))
            self._text(px, as_, x, 1, _mix(self.score_cols[1], (255, 255, 255), 0.25))
        if plan["make"] and 4.4 <= c < 5.2:
            rise = min(3, int((c - 4.4) * 5))
            label = "+" + str(plan["pts"])
            lx = rim_cx - 14 if hoop_side > 0 else rim_cx + 7
            self._text(px, label, lx, max(1, self.rim_y - 8 - rise), (80, 255, 120))

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
