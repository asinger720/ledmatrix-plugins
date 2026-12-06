"""
Tennis Match - scene renderer.

A side-on tennis match under the stadium lights. Each point the server tosses
and serves, the players rally back and forth (the ball arcs over the net and
bounces), and the point ends with an ace, a winner past the other player, a
ball into the net or one that lands out. Who wins each point is random, and
the scoreboard keeps real tennis score: 15-30-40, deuce and advantage, games,
sets and matches (best of three).

Deterministic and time-driven: render(t) for any t gives the same frame.
Pure Pillow + numpy, no LEDMatrix imports. Drawn at a 32px-tall design scale
and doubled for 64px-tall panels.
"""

import math
import random

import numpy as np
from PIL import Image

import tennis_font as font

# Sprites face RIGHT (the left player); mirrored for the right player.
READY = [
    "...hhh....",
    "..hhhhh...",
    "..hsse....",
    "...ss.....",
    "..wwww....",
    ".swwwws...",
    ".swwww.s..",
    "..wwww..R.",
    "..pppp.RRR",
    "..pp.pp.R.",
    "..s...s...",
    "..s...s...",
    ".kk...kk..",
]
SWING = [
    "...hhh....",
    "..hhhhh...",
    "..hsse....",
    "...ss.....",
    "..wwww....",
    ".swwwwssRR",
    ".swwww..RR",
    "..wwww....",
    "..pppp....",
    "..pp.pp...",
    ".s.....s..",
    "s.......s.",
    "k.......k.",
]
SERVE = [
    "......RR..",
    "......RR..",
    "...hhhs...",
    "..hhhhs...",
    "..hsse....",
    "...ss.....",
    "..wwww....",
    "..wwww....",
    "..wwww....",
    "..pppp....",
    "..pp.pp...",
    "..s...s...",
    "..s...s...",
    ".kk...kk..",
]
RUN_A = [
    "...hhh....",
    "..hhhhh...",
    "..hsse....",
    "...ss.....",
    "..wwww....",
    ".swwwws...",
    ".swwww.s..",
    "..wwww..R.",
    "..pppp.RRR",
    "..pp.pp.R.",
    ".s.....s..",
    "s.......s.",
    "k.......k.",
]
SPRITE_W = 10

POINT_NAMES = ["0", "15", "30", "40"]
CYCLE = 7.0          # seconds per point
SHOT = 0.85          # seconds per shot in the air
FIRST_HIT = 1.0      # serve contact time


def _rnd(i, salt):
    v = (i * 2654435761 + salt * 40503 + 977) & 0xFFFFFFFF
    v ^= v >> 15
    v = (v * 2246822519) & 0xFFFFFFFF
    v ^= v >> 13
    return (v & 0xFFFF) / 65535.0


def _mix(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


class TennisScene:

    def __init__(self, width, height, speed=1.0, player_color=(30, 110, 230),
                 opponent_color=(230, 60, 60), hair=(120, 75, 35),
                 skin=(255, 212, 178), show_score=True, court="hard", seed=4):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        while self.k > 1 and width // self.k < 64:
            self.k -= 1
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        self.show_score = show_score
        rnd = random.Random(seed)

        self.floor = self.dh - 4                   # court surface top row
        self.net_x = self.dw // 2
        self.base_l, self.base_r = 6, self.dw - 7  # baselines
        self.cols = [tuple(player_color), tuple(opponent_color)]

        def pal(shirt, h, s):
            return {"h": tuple(h), "s": tuple(s), "e": (30, 25, 25), "w": tuple(shirt),
                    "p": (240, 240, 240), "k": (235, 235, 235), "R": (215, 215, 225)}
        self.pal = [pal(player_color, hair, skin), pal(opponent_color, (40, 30, 25), (241, 194, 160))]

        # --- background: crowd, wall, court, net
        bg = np.zeros((self.dh, self.dw, 3))
        wall_top = self.floor - 9
        for y in range(self.dh):
            if y < wall_top:
                bg[y, :] = (14, 16, 34)
            elif y < self.floor:
                bg[y, :] = (20, 70, 45) if court != "clay" else (25, 60, 40)
            else:
                surf = {"hard": (40, 90, 170), "clay": (190, 90, 50), "grass": (60, 150, 60)}.get(court, (40, 90, 170))
                bg[y, :] = np.array(surf) * (1 - 0.06 * (y - self.floor))
        # ad boards stripe
        for x in range(0, self.dw, 2):
            bg[wall_top + 1, x] = (40, 110, 70)
        # crowd: rows of colored heads
        self.crowd = []
        for y in range(9 if show_score else 2, wall_top - 1, 2):
            for x in range((y // 2) % 2, self.dw, 2):
                c = rnd.choice([(200, 60, 60), (60, 90, 200), (220, 200, 80), (230, 230, 230),
                                (90, 180, 90), (200, 120, 200), (230, 150, 90)])
                c = tuple(int(v * 0.55) for v in c)
                bg[y, x] = c
                if rnd.random() < 0.15:
                    self.crowd.append((x, y, c, rnd.uniform(0, 6.28)))
        # court lines: top edge, baselines and service lines
        line = (235, 235, 235)
        for x in range(self.base_l, self.base_r + 1):
            bg[self.floor, x] = line
        for bx in (self.base_l, self.base_r):
            for y in range(self.floor, self.dh):
                bg[y, bx] = line
        for sx in (self.net_x - self.dw // 5, self.net_x + self.dw // 5):
            bg[self.floor + 1, sx] = line
        self.bg = bg
        self.net_h = 5

        # incremental match simulation cache: state at the start of point i
        self._sim_i = 0
        self._sim_state = self._fresh()
        self._sim_hist = {0: dict(self._sim_state)}

    # ------------------------------------------------------------ scoring
    @staticmethod
    def _fresh():
        return {"p": [0, 0], "g": [0, 0], "s": [0, 0], "games_played": 0, "event": ""}

    def _server(self, st):
        return st["games_played"] % 2

    def _point(self, i, st):
        """Plan of point i given the state at its start."""
        server = self._server(st)
        winner = server if _rnd(i, 1) < 0.62 else 1 - server
        n = 1 + int(_rnd(i, 2) * 5.999)          # shots including the serve
        last_hitter = server if (n - 1) % 2 == 0 else 1 - server
        if last_hitter == winner:
            ending = "ace" if n == 1 else "winner"
        else:
            ending = "net" if _rnd(i, 3) < 0.5 else "out"
        return {"server": server, "winner": winner, "n": n, "ending": ending}

    def _apply(self, st, w):
        st = {"p": list(st["p"]), "g": list(st["g"]), "s": list(st["s"]),
              "games_played": st["games_played"], "event": ""}
        l = 1 - w
        st["p"][w] += 1
        if st["p"][w] >= 4 and st["p"][w] - st["p"][l] >= 2:
            st["p"] = [0, 0]
            st["g"][w] += 1
            st["games_played"] += 1
            st["event"] = "GAME"
            gw, gl = st["g"][w], st["g"][l]
            if (gw >= 6 and gw - gl >= 2) or gw == 7:
                st["g"] = [0, 0]
                st["s"][w] += 1
                st["event"] = "SET"
                if st["s"][w] == 2:
                    st["s"] = [0, 0]
                    st["games_played"] = 0
                    st["event"] = "MATCH"
        return st

    def _state_at(self, i):
        if i < self._sim_i:                       # rewound (rare): restart
            near = max(k for k in self._sim_hist if k <= i)
            self._sim_i, self._sim_state = near, self._sim_hist[near]
        while self._sim_i < i:
            plan = self._point(self._sim_i, self._sim_state)
            self._sim_state = self._apply(self._sim_state, plan["winner"])
            self._sim_i += 1
            if self._sim_i % 500 == 0:
                self._sim_hist[self._sim_i] = self._sim_state
        return self._sim_state

    def _score_text(self, st):
        a, b = st["p"]
        if a >= 3 and b >= 3:
            if a == b:
                return "DEUCE"
            return "AD-40" if a > b else "40-AD"
        return POINT_NAMES[min(a, 3)] + "-" + POINT_NAMES[min(b, 3)]

    # ------------------------------------------------------------ geometry
    def _zone(self, side):
        """Sprite-center x range a player covers (side 0 left, 1 right)."""
        if side == 0:
            return self.base_l + 3, self.net_x - 12
        return self.net_x + 12, self.base_r - 3

    def _contacts(self, i, plan):
        """List of (time, x, y, hitter) for every shot of the point."""
        srv = plan["server"]
        out = []
        for k in range(plan["n"]):
            hitter = srv if k % 2 == 0 else 1 - srv
            lo, hi = self._zone(hitter)
            if k == 0:
                x = lo - 1 if hitter == 0 else hi + 1
                y = self.floor - 16
            else:
                x = lo + (hi - lo) * (0.15 + 0.7 * _rnd(i, 10 + k))
                y = self.floor - 7
            out.append((FIRST_HIT + k * SHOT, x, y, hitter))
        return out

    def _arc(self, p0, p1, bounce_x, f, apex):
        """Ball position along a shot: arc to the bounce, then a lower arc up."""
        (x0, y0), (x1, y1) = p0, p1
        fy = self.floor - 1
        fb = 0.62
        if f < fb:
            u = f / fb
            x = x0 + (bounce_x - x0) * u
            y = y0 + (fy - y0) * u - apex * math.sin(u * math.pi) * (1 - u * 0.3)
        else:
            u = (f - fb) / (1 - fb)
            x = bounce_x + (x1 - bounce_x) * u
            y = fy + (y1 - fy) * u - 3.5 * math.sin(u * math.pi)
        return x, y

    # ------------------------------------------------------------ drawing
    def _blit(self, px, art, x0, y0, pal, flip=False):
        x0, y0 = int(round(x0)), int(round(y0))
        for yy, row in enumerate(art):
            if flip:
                row = row[::-1]
            Y = y0 + yy
            if not 0 <= Y < self.dh:
                continue
            for xx, ch in enumerate(row):
                if ch != ".":
                    X = x0 + xx
                    if 0 <= X < self.dw:
                        px[X, Y] = pal[ch]

    def _draw_net(self, px):
        x = self.net_x
        for y in range(self.floor - self.net_h, self.floor + 1):
            px[x, y] = (200, 200, 200) if y == self.floor - self.net_h else (
                (140, 140, 150) if (y % 2) else (90, 90, 100))
        for y in range(self.floor - self.net_h - 1, self.floor + 1):
            if x - 1 >= 0:
                px[x - 1, y] = (60, 60, 70) if y > self.floor - self.net_h - 1 else (230, 230, 230)

    # ------------------------------------------------------------- render
    def render(self, t):
        t *= self.speed
        i = int(t // CYCLE)
        c = t % CYCLE
        st = self._state_at(i)
        plan = self._point(i, st)
        shots = self._contacts(i, plan)
        n = plan["n"]
        t_last = shots[-1][0]
        t_end = t_last + SHOT + 0.1
        after = self._apply(st, plan["winner"])

        img = Image.fromarray(np.clip(self.bg, 0, 255).astype(np.uint8), "RGB")
        px = img.load()
        for (x, y, col, ph) in self.crowd:          # crowd bobs and cheers
            excite = 1.0 if c > t_end else 0.4
            if math.sin(t * 5 * excite + ph) > 0.6:
                px[x, y] = tuple(min(255, int(v * 1.8)) for v in col)

        # ---- where the ball is and where it lands for the final shot
        ball = None
        srv = plan["server"]
        s_lo, s_hi = self._zone(srv)
        srv_x = shots[0][1]
        if c < 0.4:
            ball = (srv_x + (2 if srv == 0 else -2), self.floor - 7)
        elif c < FIRST_HIT:
            u = (c - 0.4) / (FIRST_HIT - 0.4)
            top = self.floor - 21
            ball = (srv_x + (2 if srv == 0 else -2) * (1 - u),
                    self.floor - 7 + (top - (self.floor - 7)) * math.sin(u * math.pi * 0.75) / math.sin(math.pi * 0.75)
                    if u < 0.75 else top + (self.floor - 16 - top) * (u - 0.75) / 0.25)
        else:
            k = min(n - 1, int((c - FIRST_HIT) // SHOT))
            f = (c - shots[k][0]) / SHOT
            x0, y0, hitter = shots[k][1], shots[k][2], shots[k][3]
            d = 1 if hitter == 0 else -1
            if k < n - 1:
                x1, y1 = shots[k + 1][1], shots[k + 1][2]
                bx = x1 - d * abs(x1 - self.net_x) * 0.35
                ball = self._arc((x0, y0), (x1, y1), bx, f, 6 if k else 4)
            else:
                end = plan["ending"]
                f = min(f, 1.0) if c < t_end + 1.5 else 1.0
                if end in ("ace", "winner"):
                    x1 = self.dw + 6 if d > 0 else -6
                    bx = self.net_x + d * (self.dw * 0.32)
                    ball = self._arc((x0, y0), (x1, self.floor - 6), bx, f, 6 if k else 4)
                elif end == "net":
                    u = min(1.0, f / 0.7)
                    nx = self.net_x - d * 1
                    x = x0 + (nx - x0) * u
                    y = y0 + (self.floor - 3 - y0) * u - 4 * math.sin(u * math.pi)
                    if f > 0.7:
                        y = min(self.floor - 1, self.floor - 3 + (f - 0.7) * 20)
                    ball = (x, y)
                else:                                # long: lands past the baseline
                    x1 = (self.base_r + 3) if d > 0 else (self.base_l - 3)
                    u = min(1.0, f / 0.75)
                    x = x0 + (x1 - x0) * u
                    y = y0 + (self.floor - 1 - y0) * u - 7 * math.sin(u * math.pi)
                    if f > 0.75:
                        x = x1 + d * (f - 0.75) * 12
                        y = self.floor - 1 - 2 * math.sin((f - 0.75) / 0.25 * math.pi)
                    ball = (x, y)
                if c > t_end + 0.6:
                    ball = None

        # ---- players: each moves to their next contact point
        for side in (0, 1):
            lo, hi = self._zone(side)
            home = lo + 4 if side == 0 else hi - 4
            mine = [(tt, x) for (tt, x, y, h) in shots if h == side]
            # the final winner: the other player lunges at it, a step too late
            if plan["ending"] in ("ace", "winner") and shots[-1][3] != side:
                lunge = hi - 2 if side == 0 else lo + 2
                if plan["ending"] == "winner":
                    lunge = lo + 3 if side == 0 else hi - 3
                mine = mine + [(t_last + SHOT * 0.8, lunge)]
            keys = [(0.0, srv_x if side == srv else home)] + mine + [(CYCLE, home)]
            x = keys[0][1]
            for (ta, xa), (tb, xb) in zip(keys, keys[1:]):
                if ta <= c <= tb:
                    lead = 0.15                      # arrive a moment before the ball
                    x = xa + (xb - xa) * _ease((c - ta) / max(0.05, (tb - ta) - lead))
                    break
                if c > tb:
                    x = xb
            moving = any(ta < c < tb and abs(xb - xa) > 2 for (ta, xa), (tb, xb) in zip(keys, keys[1:]))
            art = (RUN_A if int(c * 6) % 2 else READY) if moving else READY
            if side == srv and 0.4 <= c < FIRST_HIT + 0.15:
                art = SERVE
            for (tt, xx) in mine:
                if abs(c - tt) < 0.18 and tt > FIRST_HIT - 0.01 and not (side == srv and tt == FIRST_HIT):
                    art = SWING
            # celebrate the point: a little hop for the winner
            lift = 0
            if c > t_end and side == plan["winner"]:
                lift = int(abs(math.sin((c - t_end) * 6)) * 2)
            face_right = side == 0
            sx = x - (SPRITE_W // 2) + (1 if face_right else -1) * -2
            self._blit(px, art, sx, self.floor - len(art) + 1 - lift, self.pal[side],
                       flip=not face_right)

        self._draw_net(px)

        if ball:
            bx, by = int(round(ball[0])), int(round(ball[1]))
            for dx in (0, 1):
                for dy in (0, 1):
                    X, Y = bx + dx, by + dy - 1
                    if 0 <= X < self.dw and 0 <= Y < self.dh:
                        px[X, Y] = (230, 255, 60) if (dx + dy) % 2 == 0 else (190, 220, 40)
            # shadow on the court
            if 0 <= bx < self.dw:
                q = px[bx, self.floor + 1]
                px[bx, self.floor + 1] = tuple(int(v * 0.6) for v in q)

        # ---- scoreboard
        if self.show_score:
            shown = after if c >= t_end else st
            text = self._score_text(shown)
            col = (255, 255, 255)
            if c >= t_end and after["event"]:
                text = {"GAME": "GAME", "SET": "SET!", "MATCH": "MATCH!"}[after["event"]]
                col = self.cols[plan["winner"]]
            elif c >= t_end and plan["ending"] == "out" and c < t_end + 0.8:
                text, col = "OUT", (255, 200, 60)
            elif c >= t_end and plan["ending"] == "ace" and c < t_end + 1.2:
                text, col = "ACE!", (255, 200, 60)
            tw = font.text_width(text)
            font.draw_text(img, text, (self.dw - tw) // 2, 1, col)
            g = shown["g"] if not (c >= t_end and after["event"] in ("SET", "MATCH")) else st["g"]
            if c >= t_end and after["event"] in ("SET", "MATCH"):
                g = list(st["g"])
                g[plan["winner"]] += 1
            font.draw_text(img, str(g[0]), 2, 1, _mix(self.cols[0], (255, 255, 255), 0.3))
            gs = str(g[1])
            font.draw_text(img, gs, self.dw - 2 - font.text_width(gs), 1, _mix(self.cols[1], (255, 255, 255), 0.3))
            # sets won: gold pips under each player's games
            sets = shown["s"] if after["event"] != "MATCH" or c < t_end else [0, 0]
            for j in range(sets[0]):
                px[2 + j * 2, 7] = (255, 210, 60)
            for j in range(sets[1]):
                px[self.dw - 3 - j * 2, 7] = (255, 210, 60)
            # serving dot next to the server's games
            sx = 2 + font.text_width(str(g[0])) + 2 if srv == 0 else self.dw - 4 - font.text_width(gs) - 1
            if c < t_end:
                px[sx, 3] = (220, 255, 60)

        if self.k > 1:
            img = img.resize((self.dw * self.k, self.dh * self.k), Image.NEAREST)
        return img.crop((0, 0, self.w, self.h)) if img.size != (self.w, self.h) else img
