"""
Home Run - scene renderer.

The pitcher winds up and deals, the batter crushes it, and the camera follows
the ball from the bat all the way to the outfield wall. The outfielder races
back, leaps at the wall and just misses as it drops into the seats. The
crowd jumps, fireworks go off, "HOME RUN!" flashes, and it starts over.

Pure Pillow, no LEDMatrix imports. Laid out at a 32px-tall design scale and
multiplied up for taller panels so pixels stay crisp. render(t) is
deterministic: the same t always gives the same frame.
"""

import math

from PIL import Image, ImageDraw

# ------------------------------------------------------------------ sprites
# All sprites face RIGHT; mirrored when needed. Bottom row = feet.
# Legend: c cap  s skin  m mask  j jersey  t trim  w pants  k cleats  g glove
BATTER = [
    "...ccc...",
    "..cccccc.",
    "..ccsss..",
    "...ssss..",
    "....ss...",
    "...jjjj..",
    "..jjjjjj.",
    "..jjjjj..",
    "...jjjj..",
    "...tttt..",
    "..ww..ww.",
    "..ww...ww",
    ".ww....ww",
    ".kk....kk",
]
PITCH_SET = [
    "...ccc...",
    "..cccccc.",
    "...sss...",
    "...sss...",
    "....s....",
    "..jjjjj..",
    "..jjgjj..",
    "..jjjjj..",
    "...jjj...",
    "...ttt...",
    "...w.w...",
    "...w.w...",
    "...w.w...",
    "..kk.kk..",
]
PITCH_KICK = [
    "...ccc...",
    "..cccccc.",
    "...sss...",
    "...sss...",
    "....s....",
    "..jjjjj..",
    "..jjgjj..",
    "..jjjjj..",
    "...jjj...",
    "...ttttw.",
    "...w..ww.",
    "...w...k.",
    "...w.....",
    "..kk.....",
]
PITCH_THROW = [
    "....ccc..",
    "...cccccc",
    "....sss..",
    "....ssss.",
    ".....s.ss",
    "...jjjjs.",
    "..gjjjj..",
    "..jjjjj..",
    "...jjj...",
    "..ttttt..",
    ".ww...ww.",
    "ww.....w.",
    "w......ww",
    "k.....kk.",
]
CATCHER = [
    "..ccc....",
    ".ccmmm...",
    "..mmmm...",
    "..jjjj...",
    ".jjjjjgg.",
    ".jjjjjgg.",
    "..tttt...",
    ".ww..ww..",
    "ww....w..",
    "kk...kk..",
]
RUN_A = [
    "...ccc...",
    "...cccccc",
    "...sss...",
    "...sss...",
    "....s....",
    "..jjjjj..",
    ".sjjjjjg.",
    "..jjjjj..",
    "...jjj...",
    "...ttt...",
    "..ww.ww..",
    ".ww...ww.",
    ".w.....w.",
    "kk.....kk",
]
RUN_B = [
    "...ccc...",
    "...cccccc",
    "...sss...",
    "...sss...",
    "....s....",
    "..jjjjj..",
    "..jjjjs..",
    "..jjjjg..",
    "...jjj...",
    "...ttt...",
    "...ww....",
    "...www...",
    "...w.w...",
    "..kk.kk..",
]
STAND = [
    "...ccc...",
    "...cccccc",
    "...sss...",
    "...sss...",
    "....s....",
    "..jjjjj..",
    ".sjjjjjs.",
    ".sjjjjjg.",
    "...jjj...",
    "...ttt...",
    "...w.w...",
    "...w.w...",
    "...w.w...",
    "..kk.kk..",
]
JUMP = [
    ".....gg..",
    ".....gg..",
    "....s....",
    "...ccs...",
    "..cccccc.",
    "...sss...",
    "...sss...",
    "....s....",
    "..jjjjj..",
    ".sjjjjj..",
    "..jjjjj..",
    "...jjj...",
    "...ttt...",
    "..ww.ww..",
    "..w...w..",
    ".kk...kk.",
]

FONT = {
    "H": ["1001", "1001", "1111", "1001", "1001"],
    "O": ["0110", "1001", "1001", "1001", "0110"],
    "M": ["10001", "11011", "10101", "10001", "10001"],
    "E": ["1111", "1000", "1110", "1000", "1111"],
    "R": ["1110", "1001", "1110", "1010", "1001"],
    "U": ["1001", "1001", "1001", "1001", "0110"],
    "N": ["1001", "1101", "1011", "1001", "1001"],
    "!": ["1", "1", "1", "0", "1"],
    " ": ["00", "00", "00", "00", "00"],
}

CYCLE = 11.0          # seconds per at-bat at speed 1.0
T_RELEASE = 1.4       # pitcher lets go
T_CONTACT = 1.85      # bat meets ball
EXTRA_SKINS = [(241, 194, 160), (150, 100, 70), (205, 150, 110), (255, 220, 190)]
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


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


class HomeRunScene:

    def __init__(self, width, height, speed=1.0,
                 batter_color=(20, 40, 100), batter_pants=(235, 235, 240),
                 batter_skin=(255, 212, 178),
                 fielding_color=(200, 40, 40), fielding_jersey=(175, 178, 190),
                 night=True, show_fireworks=True, show_text=True, sky_mode=None):
        self.w, self.h = width, height
        self.k = max(1, height // 32)
        self.dw = math.ceil(width / self.k)
        self.dh = math.ceil(height / self.k)
        self.speed = max(0.1, float(speed))
        # sky_mode: "alternate" (day, then night, each at-bat), "day", "night".
        # The plugin can also flip self.sky_mode between "day"/"night" itself
        # (its "clock" setting follows the real time of day).
        self.sky_mode = sky_mode or ("night" if night else "day")
        self.night = self.sky_mode == "night"
        self.show_fireworks = show_fireworks
        self.show_text = show_text

        dw, dh = self.dw, self.dh
        self.ground = dh - 5
        self.home_x = 18 if dw < 100 else 30
        self.mound_x = self.home_x + min(48, dw - self.home_x - 10)
        self.wall_x = 330
        self.wall_top = self.ground - 11
        self.cam_max = self.wall_x + 50 - dw

        bc, fc = tuple(batter_color), tuple(fielding_color)
        self.pal_bat = {"c": bc, "s": tuple(batter_skin), "j": tuple(batter_pants),
                        "t": bc, "w": tuple(batter_pants), "k": (20, 20, 25),
                        "g": (140, 80, 30), "m": (40, 40, 40)}
        # batter's jersey: white with team-colour trim reads best on LEDs
        self.pal_bat["j"] = _mix(tuple(batter_pants), bc, 0.08)

        def field_pal(skin):
            return {"c": fc, "s": skin, "j": tuple(fielding_jersey), "t": fc,
                    "w": _mix(tuple(fielding_jersey), (255, 255, 255), 0.3),
                    "k": (20, 20, 25), "g": (150, 85, 30), "m": (35, 35, 40)}
        self.pal_pitch = field_pal(EXTRA_SKINS[0])
        self.pal_catch = field_pal(EXTRA_SKINS[2])
        self.pal_of = field_pal(EXTRA_SKINS[1])

        # ball path: quadratic in world x, peaking high, skimming just over the
        # outfielder's glove at the wall, then dropping into the seats.
        self.x0 = self.home_x + 3
        self.y0 = self.ground - 7
        self.of_x = self.wall_x - 11                  # outfielder's spot at the wall
        self.glove_x = self.of_x + 5
        glove_top = self.ground - len(JUMP) - 3
        y_peak, y_glove = 2.0, glove_top - 1.5
        r = math.sqrt((self.y0 - y_peak) / max(0.5, (y_glove - y_peak)))
        self.xp = (self.x0 + r * self.glove_x) / (1 + r)
        self.a = (y_glove - y_peak) / (self.glove_x - self.xp) ** 2
        self.yp = y_peak
        self.t_glove = 5.0
        self.vx = (self.glove_x - self.x0) / (self.t_glove - T_CONTACT)
        # where it lands in the stands
        x = self.wall_x + 4
        while x < self.wall_x + 70 and self._ball_y(x) < self._stand_top(x) - 1:
            x += 0.5
        self.land_x = x
        self.land_y = self._stand_top(x) - 1
        self.t_land = T_CONTACT + (self.land_x - self.x0) / self.vx

        # crowd: one fan per 2 px on every tier
        self.fans = []
        for i, fx in enumerate(range(self.wall_x + 5, self.wall_x + 44, 2)):
            self.fans.append({"x": fx, "shirt": CROWD_SHIRTS[int(_rnd(i, 3) * 7) % 7],
                              "skin": EXTRA_SKINS[int(_rnd(i, 4) * 4) % 4] if _rnd(i, 6) < 0.7
                              else (255, 212, 178),
                              "ph": _rnd(i, 5) * 6.28})

        self.stars = [(int(_rnd(i, 7) * (dw + 40)), int(_rnd(i, 8) * (self.wall_top - 2)))
                      for i in range(max(8, dw // 6))]

    # ------------------------------------------------------------ geometry
    def _ball_y(self, x):
        return self.a * (x - self.xp) ** 2 + self.yp

    def _stand_top(self, x):
        """Top of the seating at world x (stepped tiers rising away from the wall)."""
        k = int((x - (self.wall_x + 4)) // 6)
        k = max(0, min(5, k))
        return self.wall_top - 2 - 2 * k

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

    def _put(self, px, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < self.dw and 0 <= y < self.dh:
            px[x, y] = c

    def _line(self, px, x0, y0, x1, y1, c):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            f = i / max(1, n)
            self._put(px, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, c)

    def _text(self, px, s, y, color):
        width = sum(len(FONT[ch][0]) + 1 for ch in s) - 1
        x = (self.dw - width) // 2
        for ch in s:
            g = FONT[ch]
            for gy, row in enumerate(g):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        self._put(px, x + gx + 1, y + gy + 1, (0, 0, 0))
            for gy, row in enumerate(g):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        self._put(px, x + gx, y + gy, color)
            x += len(g[0]) + 1

    def _background(self, img, px, cam):
        dw, dh, g = self.dw, self.dh, self.ground
        draw = ImageDraw.Draw(img)
        if self.night:
            top, low = (3, 5, 22), (22, 30, 70)
        else:
            top, low = (60, 130, 230), (165, 210, 250)
        for y in range(g):
            draw.line((0, y, dw - 1, y), fill=_mix(top, low, y / max(1, g - 1)))
        if self.night:
            for sx, sy in self.stars:
                x = int((sx - cam * 0.08) % (dw + 40)) - 20
                self._put(px, x, sy, (150, 150, 180))
        # grass with mowing stripes (moves with the camera so you feel the pan)
        for vx in range(dw):
            wx = vx + cam
            stripe = (int(wx) // 10) % 2
            grass = (34, 140, 52) if stripe else (28, 118, 44)
            col_top = grass
            if self.home_x - 16 <= wx <= self.home_x + 12 or \
                    self.mound_x - 8 <= wx <= self.mound_x + 8:
                col_top = (175, 125, 75)
            elif self.wall_x - 14 <= wx < self.wall_x:
                col_top = (150, 100, 60)                        # warning track
            if wx < self.wall_x:
                draw.line((vx, g, vx, dh - 1), fill=col_top)
                draw.point((vx, dh - 1), fill=_dim(col_top, 0.8))
        # mound bump and home plate
        for wx in range(self.mound_x - 5, self.mound_x + 6):
            self._put(px, wx - cam, g - 1, (175, 125, 75))
        for wx in range(self.home_x - 1, self.home_x + 2):
            self._put(px, wx - cam, g, (245, 245, 245))
        # stands behind the wall
        sx0 = self.wall_x + 4
        for wx in range(self.wall_x, self.wall_x + 90):
            vx = wx - cam
            if not 0 <= vx < dw:
                continue
            top = self._stand_top(wx) if wx >= sx0 else self.wall_top
            for y in range(top, dh):
                shade = (38, 38, 52) if (y - top) % 2 == 0 else (30, 30, 42)
                px[vx, y] = shade
        # outfield wall: padded, yellow line on top
        for wx in range(self.wall_x - 1, self.wall_x + 3):
            vx = wx - cam
            if 0 <= vx < dw:
                for y in range(self.wall_top, dh):
                    px[vx, y] = (20, 80, 45) if wx < self.wall_x + 2 else (14, 60, 34)
                px[vx, self.wall_top] = (245, 205, 40)
        # light tower
        lx = self.wall_x + 46 - cam
        if -6 <= lx < dw + 6:
            for y in range(2, self._stand_top(self.wall_x + 46)):
                self._put(px, lx, y, (110, 110, 120))
            for dx in range(-3, 4):
                for dy in (0, 1):
                    self._put(px, lx + dx, dy, (255, 250, 220) if self.night else (220, 220, 210))

    # ------------------------------------------------------------- render
    def render(self, t):
        t = t * self.speed
        if self.sky_mode == "alternate":
            self.night = int(t // CYCLE) % 2 == 1
        else:
            self.night = self.sky_mode == "night"
        t = t % CYCLE
        g = self.ground

        # ---- ball position (world)
        ball, flight = None, False
        if T_RELEASE <= t < T_CONTACT:
            p = (t - T_RELEASE) / (T_CONTACT - T_RELEASE)
            hx, hy = self.mound_x - 8, g - 10
            ball = (hx + (self.x0 - hx) * p, hy + (self.y0 - hy) * p)
        elif T_CONTACT <= t < self.t_land:
            bx = self.x0 + self.vx * (t - T_CONTACT)
            ball = (bx, self._ball_y(bx))
            flight = True

        # ---- camera follows the ball, holds at the wall afterwards
        if t < T_CONTACT:
            cam = 0.0
        elif t < self.t_land:
            cam = ball[0] - self.dw * 0.45
        else:
            cam = self.cam_max
        cam = int(max(0, min(self.cam_max, cam)))

        img = Image.new("RGB", (self.dw, self.dh))
        px = img.load()
        self._background(img, px, cam)

        # ---- crowd (jumps when the ball lands)
        cheer = t >= self.t_land
        for i, f in enumerate(self.fans):
            vx = f["x"] - cam
            if not -1 <= vx < self.dw:
                continue
            top = self._stand_top(f["x"])
            hop = 0
            if cheer:
                hop = 1 if math.sin((t - self.t_land) * 14 + f["ph"]) > 0 else 0
            elif math.sin(t * 1.3 + f["ph"] * 3) > 0.97:
                hop = 1
            y = top - 2 - hop
            self._put(px, vx, y, f["skin"])
            self._put(px, vx, y + 1, f["shirt"])
            if cheer and hop:
                self._put(px, vx - 1 if i % 2 else vx + 1, y - 1, f["skin"])

        # ---- catcher, batter, pitcher (home-plate area)
        self._blit(px, CATCHER, self.home_x - 19 - cam, g - len(CATCHER), self.pal_catch)

        bx, by = self.home_x - 10 - cam, g - len(BATTER)
        self._blit(px, BATTER, bx, by, self.pal_bat)
        self._draw_bat(px, t, bx, by)

        if t < 0.8:
            art = PITCH_SET
        elif t < T_RELEASE - 0.15:
            art = PITCH_KICK
        elif t < T_RELEASE + 0.6:
            art = PITCH_THROW
        else:
            art = PITCH_SET
        self._blit(px, art, self.mound_x - 4 - cam, g - 1 - len(art), self.pal_pitch, flip=True)

        # ---- outfielder: races back, leaps at the wall, misses
        self._draw_outfielder(px, t, cam)

        # ---- ball (with a short trail in flight) + contact flash
        if ball:
            vx, vy = ball[0] - cam, ball[1]
            if flight:
                for i in range(1, 5):
                    tb = t - i * 0.025
                    txw = self.x0 + self.vx * (tb - T_CONTACT)
                    if tb > T_CONTACT:
                        self._put(px, txw - cam, self._ball_y(txw),
                                  _dim((255, 255, 255), 0.55 - i * 0.12))
            for dx in (0, 1):
                for dy in (0, 1):
                    self._put(px, vx + dx, vy + dy, (255, 255, 255) if dx + dy < 2
                              else (190, 190, 190))
                    # shadow on the grass
            if flight:
                self._put(px, vx, g + 2, (18, 80, 30))
        if T_CONTACT <= t < T_CONTACT + 0.12:
            cx, cy = self.x0 - cam, self.y0
            for dx, dy in ((0, -2), (0, 2), (-2, 0), (2, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                self._put(px, cx + dx, cy + dy, (255, 240, 150))

        # ---- celebration
        if t >= self.t_land:
            if self.show_fireworks:
                self._fireworks(px, t - self.t_land)
            if self.show_text and t - self.t_land > 0.15:
                cols = [(255, 220, 60), (255, 255, 255), (255, 90, 60)]
                c = cols[int((t - self.t_land) * 5) % 3]
                self._text(px, "HOME RUN!", 3, c)

        # ---- fade between at-bats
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

    def _draw_bat(self, px, t, bx, by):
        """Arms + bat drawn as lines so the swing is smooth."""
        sh = (bx + 5, by + 6)                                  # back shoulder
        stance_h, contact_h = (bx + 3, by + 5), (bx + 7, by + 7)
        L = 7
        bat_c, knob = (215, 170, 100), (120, 80, 40)
        s0, s1 = T_CONTACT - 0.22, T_CONTACT
        if t < s0 - 0.12:                                       # waggle in the stance
            h = stance_h
            ang = math.radians(-115 + 6 * math.sin(t * 5))
            tip = (h[0] + L * math.cos(ang), h[1] + L * math.sin(ang))
        elif t < s0:                                            # load: bat drops level behind
            q = (t - (s0 - 0.12)) / 0.12
            h = stance_h
            ang = math.radians(-115 - 60 * q)
            tip = (h[0] + L * math.cos(ang), h[1] + L * math.sin(ang))
        elif t < s1:                                            # level swing, seen from the side
            q = _ease((t - s0) / (s1 - s0))
            h = (stance_h[0] + (contact_h[0] - stance_h[0]) * q,
                 stance_h[1] + (contact_h[1] - stance_h[1]) * q)
            phi = math.pi * (1 - q)
            tip = (h[0] + L * math.cos(phi), h[1] - 1)
        elif t < s1 + 0.25:                                     # follow-through over the shoulder
            q = (t - s1) / 0.25
            h = contact_h
            ang = math.radians(-150 * q)
            tip = (h[0] + L * math.cos(ang), h[1] + L * math.sin(ang))
        else:
            h = (bx + 6, by + 5)
            ang = math.radians(-160)
            tip = (h[0] + L * math.cos(ang), h[1] + L * math.sin(ang))
        self._line(px, sh[0], sh[1], h[0], h[1], self.pal_bat["j"])
        self._put(px, h[0], h[1], self.pal_bat["s"])
        self._line(px, h[0], h[1], tip[0], tip[1], bat_c)
        self._put(px, h[0], h[1], knob)

    def _draw_outfielder(self, px, t, cam):
        g = self.ground
        start_x = self.wall_x - 62
        t_run0, t_jump0 = T_CONTACT + 0.15, self.t_glove - 0.3
        flip = False
        lift = 0.0
        if t < t_run0:
            x, art = start_x, STAND
        elif t < t_jump0:
            q = (t - t_run0) / (t_jump0 - t_run0)
            x = start_x + (self.of_x - start_x) * (q * 0.85 + 0.15 * _ease(q))
            art = RUN_A if int(t * 8) % 2 == 0 else RUN_B
        elif t < t_jump0 + 0.55:
            x, art = self.of_x, JUMP
            lift = math.sin((t - t_jump0) / 0.55 * math.pi) * 3
        elif t < self.t_land + 1.2:
            x, art = self.of_x, STAND                           # stares at the seats
        else:
            x, art, flip = self.of_x - 1, STAND, True           # turns away, dejected
        self._blit(px, art, x - cam, g - len(art) - lift, self.pal_of, flip=flip)

    def _fireworks(self, px, dt):
        horizon = self.wall_top
        for b in range(8):
            t0 = 0.25 + b * 0.55
            age = dt - t0
            if not 0 <= age < 1.1:
                continue
            cx = 8 + _rnd(b, 11) * (self.dw - 16)
            cy = 4 + _rnd(b, 12) * max(2, horizon - 9)
            col = FIREWORK_COLORS[int(_rnd(b, 13) * len(FIREWORK_COLORS)) % len(FIREWORK_COLORS)]
            if age < 0.25:                                      # rocket trail going up
                ry = horizon + (cy - horizon) * (age / 0.25)
                self._put(px, cx, ry, (255, 230, 180))
                continue
            r = (age - 0.25) / 0.85
            rad = 1 + r * 6
            fadef = max(0.0, 1 - r * r)
            for k in range(12):
                a = k * math.pi / 6 + b
                self._put(px, cx + math.cos(a) * rad, cy + math.sin(a) * rad * 0.8 + r * 2,
                          _dim(col, fadef))
            if r < 0.3:
                self._put(px, cx, cy, (255, 255, 255))
