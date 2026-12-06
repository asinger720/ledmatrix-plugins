import math
import random
from datetime import datetime
from PIL import Image, ImageDraw
from src.plugin_system.base_plugin import BasePlugin


class SpidermanSwingerPlugin(BasePlugin):
    """Pure pendulum web-swinging Spider-Man plugin for 128x32 (and 64x32) LED matrices."""

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.enable_scrolling = True
        self.scroll_speed = float(self.config.get("scroll_speed", 0.04))
        self.show_clock = bool(self.config.get("show_clock", True))
        self.suit_name = str(self.config.get("suit", "classic")).lower()

        self.width = getattr(self.display_manager, "width", 128)
        self.height = getattr(self.display_manager, "height", 32)

        # Night sky & skyline colors
        self.SKY_TOP = (4, 6, 20)
        self.SKY_MID = (10, 16, 42)
        self.SKY_LOW = (18, 28, 66)
        self.MOON_COLOR = (252, 244, 196)
        self.WEB_WHITE = (235, 242, 255)
        self.WEB_SHADE = (165, 185, 215)

        self.BG_BLDG = (14, 20, 44)
        self.BG_WINDOW = (75, 70, 45)
        self.FG_BLDG = (22, 28, 54)
        self.FG_EDGE = (36, 46, 82)
        self.WINDOW_ON = (252, 214, 88)
        self.WINDOW_DIM = (110, 95, 45)
        self.BRIDGE_CABLE = (38, 48, 84)
        self.BRIDGE_LIGHT = (255, 190, 90)

        # Suit palettes
        self.SUITS = {
            "classic": {
                "P": (228, 16, 24),    # Primary red
                "S": (14, 72, 218),    # Secondary blue
                "E": (255, 255, 255),  # Eye lens
                "O": (130, 8, 14),     # Shading
            },
            "miles": {
                "P": (24, 24, 30),     # Primary black
                "S": (225, 18, 28),    # Secondary red trim
                "E": (255, 255, 255),  # Eye lens
                "O": (140, 12, 18),    # Shading
            },
            "symbiote": {
                "P": (18, 18, 24),     # Symbiote black
                "S": (240, 244, 255),  # White spider accents
                "E": (255, 255, 255),  # Eye lens
                "O": (55, 60, 78),     # Highlight shading
            },
        }
        self.palette = self.SUITS.get(self.suit_name, self.SUITS["classic"])

        # Web-swinging sprites (7x8)
        # 1. Forward swing / reaching up to web line
        self.SPIDEY_SWING_FWD = [
            "....PP.",
            "...PPEE",
            "..PPPP.",
            ".SSPP..",
            "SS.PP..",
            "...SS..",
            "..SS...",
            ".PP....",
        ]
        # 2. Mid-arc tucked swing
        self.SPIDEY_SWING_MID = [
            "...PP..",
            "..PPEE.",
            ".PPPP..",
            ".SSPP..",
            "..SSPP.",
            "..SS.PP",
            ".PP....",
            ".......",
        ]
        # 3. Airborne web-release transition between swings
        self.SPIDEY_RELEASE = [
            "...PP..",
            "..PPEE.",
            ".PPPPPP",
            "SS.PP.S",
            "...SS..",
            "..SS.SS",
            ".PP...P",
            ".......",
        ]

        # Crisp 3x5 pixel font for clock
        self.DIGITS = {
            "0": ["111", "101", "101", "101", "111"],
            "1": ["010", "110", "010", "010", "111"],
            "2": ["111", "001", "111", "100", "111"],
            "3": ["111", "001", "111", "001", "111"],
            "4": ["101", "101", "111", "001", "001"],
            "5": ["111", "100", "111", "001", "111"],
            "6": ["111", "100", "111", "101", "111"],
            "7": ["111", "001", "001", "001", "001"],
            "8": ["111", "101", "111", "101", "111"],
            "9": ["111", "101", "111", "001", "111"],
            ":": ["0", "1", "0", "1", "0"],
        }

        self.frame_count = 0
        self.scroll_speed_px = 1.4

        # Stars across the full width
        star_count = max(14, self.width // 6)
        self.stars = [
            (random.randint(2, self.width - 4), random.randint(1, 12), random.randint(0, 20))
            for _ in range(star_count)
        ]

        # Distant helicopter
        self.heli_x = self.width - 28
        self.heli_y = 6

        # Build initial background and foreground skylines across full canvas
        self.bg_buildings = []
        bx = 0
        while bx < self.width + 40:
            bw = random.randint(12, 20)
            bh = random.randint(12, 23)
            self.bg_buildings.append({"x": float(bx), "w": bw, "h": bh})
            bx += bw + random.randint(2, 6)

        self.fg_buildings = []
        fx = 0
        while fx < self.width + 60:
            b = self._make_fg_building(fx)
            self.fg_buildings.append(b)
            fx += b["w"] + random.randint(6, 13)

        # Pure web-swinging state ("swing" or brief "airborne" between anchor points)
        self.base_x = 24.0 if self.width >= 96 else 16.0
        self.spidey_x = self.base_x
        self.spidey_y = 16.0
        self.vy = 0.0
        self.state = "swing"

        self.anchor_x = self.base_x + 14.0
        self.anchor_y = 5.0
        self.rope_len = 14.0
        self.swing_angle = -0.58  # Radians behind anchor
        self.swing_omega = 0.095  # Angular velocity

        # Snap initial anchor onto the nearest upper building edge
        self._acquire_next_anchor(initial=True)

    def _make_fg_building(self, x):
        w = random.randint(14, 24)
        # Keep tops high (y = 3..12 -> h = 20..29) so web anchors sit near the upper skyline
        h = random.randint(20, 28)
        spire = random.choice([True, False, False])
        windows = []
        top_y = self.height - h
        for wy in range(top_y + 3, self.height - 2, 3):
            for wx in range(2, w - 3, 3):
                if random.random() < 0.58:
                    windows.append((wx, wy - top_y, random.random() < 0.78))
        return {
            "x": float(x),
            "w": w,
            "h": h,
            "spire": spire,
            "windows": windows,
        }

    def _acquire_next_anchor(self, initial=False):
        """Find a high building edge ahead of Spider-Man to shoot a web onto."""
        min_x = self.spidey_x + (8 if initial else 14)
        max_x = self.spidey_x + (34 if initial else 46)

        candidates = []
        for b in self.fg_buildings:
            b_top = self.height - b["h"]
            # Anchor near upper corner/facade of tall buildings
            ax = b["x"] + min(4, b["w"] // 3)
            ay = max(3, min(11, b_top + 2))
            if min_x <= ax <= max_x:
                candidates.append((ax, ay))

        if candidates:
            # Prefer a building close to ideal swing distance
            ideal_x = self.spidey_x + 24
            ax, ay = min(candidates, key=lambda c: abs(c[0] - ideal_x))
        else:
            # Fallback high anchor point in the skyline if over a wide gap
            ax = self.spidey_x + 24.0
            ay = float(random.randint(4, 8))

        self.anchor_x = float(ax)
        self.anchor_y = float(ay)

        dx = self.spidey_x - self.anchor_x
        dy = self.spidey_y - self.anchor_y
        dist = math.hypot(dx, dy)
        self.rope_len = max(11.0, min(19.0, dist))
        self.swing_angle = math.atan2(dx, dy)
        # Ensure strong forward swing momentum
        self.swing_omega = max(0.085, min(0.115, 1.55 / self.rope_len))
        self.state = "swing"

    def update(self):
        pass

    def _step_physics(self):
        self.frame_count += 1
        scroll = self.scroll_speed_px

        # Scroll background layer slowly
        for b in self.bg_buildings:
            b["x"] -= scroll * 0.45
        if self.bg_buildings and self.bg_buildings[0]["x"] + self.bg_buildings[0]["w"] < -5:
            self.bg_buildings.pop(0)
            last = self.bg_buildings[-1]
            self.bg_buildings.append({
                "x": last["x"] + last["w"] + random.randint(2, 6),
                "w": random.randint(12, 20),
                "h": random.randint(12, 23),
            })

        # Scroll foreground skyline
        for b in self.fg_buildings:
            b["x"] -= scroll
        if self.fg_buildings and self.fg_buildings[0]["x"] + self.fg_buildings[0]["w"] < -10:
            self.fg_buildings.pop(0)
            last = self.fg_buildings[-1]
            self.fg_buildings.append(
                self._make_fg_building(last["x"] + last["w"] + random.randint(6, 13))
            )

        # Slowly drift distant helicopter
        if self.frame_count % 3 == 0:
            self.heli_x -= 0.5
            if self.heli_x < -10:
                self.heli_x = self.width + 12

        # Pure web-swinging state machine ("swing" <-> brief "airborne" release)
        if self.state == "swing":
            # Anchor moves left with the scrolling city
            self.anchor_x -= scroll

            # Pendulum angular acceleration
            gravity_accel = -0.011 * math.sin(self.swing_angle)
            self.swing_omega += gravity_accel
            self.swing_omega = max(0.075, min(0.13, self.swing_omega))
            self.swing_angle += self.swing_omega

            # Compute Spider-Man's position on the pendulum arc
            raw_x = self.anchor_x + self.rope_len * math.sin(self.swing_angle)
            raw_y = self.anchor_y + self.rope_len * math.cos(self.swing_angle)

            # Keep Spider-Man framed cleanly in the left-center sweet spot
            self.spidey_x += (raw_x - self.spidey_x) * 0.65
            self.spidey_x += (self.base_x - self.spidey_x) * 0.08
            self.spidey_y = max(6.0, min(23.0, raw_y))

            # Release web at the upward front of the arc (angle >= ~0.58 rad / ~33 deg)
            if self.swing_angle >= 0.58 or self.anchor_x < self.spidey_x - 12:
                self.state = "airborne"
                self.vy = -1.25  # Upward launch boost from the swing release

        elif self.state == "airborne":
            # Brief graceful airborne arc before shooting the next web line
            self.spidey_y += self.vy
            self.vy += 0.16  # Light gravity during release
            self.spidey_x += (self.base_x - self.spidey_x) * 0.1

            # Shoot next web once he crests and begins descending (or if getting too low)
            if (self.vy >= 0.35 and self.spidey_y >= 11.0) or self.spidey_y >= 19.0:
                self._acquire_next_anchor(initial=False)

    def _draw_sky_gradient(self, draw):
        for y in range(self.height):
            if y < 11:
                color = self.SKY_TOP
            elif y < 22:
                color = self.SKY_MID
            else:
                color = self.SKY_LOW
            draw.line([0, y, self.width - 1, y], fill=color)

    def _draw_bridge(self, draw):
        """Subtle distant suspension bridge silhouette across the mid-skyline."""
        if self.width < 96:
            return
        deck_y = 26
        t1_x = int(self.width * 0.48)
        t2_x = int(self.width * 0.82)
        draw.line([t1_x, 15, t1_x, deck_y], fill=self.BRIDGE_CABLE)
        draw.line([t2_x, 15, t2_x, deck_y], fill=self.BRIDGE_CABLE)
        draw.line([t1_x - 14, deck_y, t2_x + 14, deck_y], fill=self.BRIDGE_CABLE)
        # Catenary suspension cable
        span = t2_x - t1_x
        for dx in range(span + 1):
            norm = (dx / span) * 2.0 - 1.0
            cy = int(23 - (1.0 - norm * norm) * -7)
            draw.point((t1_x + dx, cy), fill=self.BRIDGE_CABLE)
        # Warm bridge deck lights
        for lx in range(t1_x - 10, t2_x + 11, 5):
            draw.point((lx, deck_y - 1), fill=self.BRIDGE_LIGHT)

    def _draw_helicopter(self, draw):
        hx = int(self.heli_x)
        hy = int(self.heli_y)
        if not (-8 <= hx <= self.width + 4):
            return
        draw.rectangle([hx, hy + 1, hx + 4, hy + 2], fill=(45, 55, 90))
        draw.line([hx + 5, hy + 1, hx + 7, hy + 1], fill=(45, 55, 90))
        # Spinning rotor
        if self.frame_count % 2 == 0:
            draw.line([hx - 1, hy, hx + 5, hy], fill=(95, 110, 145))
        else:
            draw.line([hx + 1, hy, hx + 3, hy], fill=(95, 110, 145))
        # Blinking red strobe
        if (self.frame_count // 6) % 2 == 0:
            draw.point((hx + 2, hy + 3), fill=(255, 45, 45))

    def _draw_sprite(self, draw, sprite, x, y):
        for r_idx, row in enumerate(sprite):
            for c_idx, ch in enumerate(row):
                if ch in self.palette:
                    px = int(x + c_idx)
                    py = int(y + r_idx)
                    if 0 <= px < self.width and 0 <= py < self.height:
                        draw.point((px, py), fill=self.palette[ch])

    def _draw_tiny_text(self, draw, text, x, y, color=(255, 255, 255)):
        cx = x
        for ch in text:
            glyph = self.DIGITS.get(ch)
            if glyph:
                for r_idx, row in enumerate(glyph):
                    for c_idx, bit in enumerate(row):
                        if bit == "1":
                            draw.point((cx + c_idx, y + r_idx), fill=color)
                cx += len(glyph[0]) + 1
            else:
                cx += 2

    def display(self, force_clear=False):
        self._step_physics()

        img = Image.new("RGB", (self.width, self.height), self.SKY_TOP)
        draw = ImageDraw.Draw(img)

        # 1. Sky gradient & twinkling stars
        self._draw_sky_gradient(draw)
        for sx, sy, phase in self.stars:
            twinkle = (self.frame_count + phase) % 24
            if twinkle < 18:
                brightness = 215 if twinkle < 12 else 135
                draw.point((sx, sy), fill=(brightness, brightness, brightness + 20))

        # 2. Crescent moon in top-right sky
        mx = self.width - 10
        my = 3
        draw.ellipse([mx, my, mx + 5, my + 5], fill=self.MOON_COLOR)
        draw.ellipse([mx + 2, my - 1, mx + 6, my + 4], fill=self.SKY_TOP)

        # 3. Distant bridge, helicopter & background skyline
        self._draw_bridge(draw)
        self._draw_helicopter(draw)
        for b in self.bg_buildings:
            bx = int(b["x"])
            by = self.height - b["h"]
            draw.rectangle([bx, by, bx + b["w"], self.height - 1], fill=self.BG_BLDG)
            for wy in range(by + 3, self.height - 2, 4):
                for wx in range(bx + 2, bx + b["w"] - 2, 4):
                    if 0 <= wx < self.width:
                        draw.point((wx, wy), fill=self.BG_WINDOW)

        # 4. Foreground skyscrapers
        for b in self.fg_buildings:
            bx = int(b["x"])
            by = self.height - b["h"]
            bw = b["w"]
            draw.rectangle([bx, by, bx + bw, self.height - 1], fill=self.FG_BLDG, outline=self.FG_EDGE)
            if b["spire"]:
                sx = bx + bw // 2
                draw.line([sx, max(1, by - 3), sx, by], fill=self.FG_EDGE)
                if (self.frame_count // 8) % 2 == 0:
                    draw.point((sx, max(1, by - 3)), fill=(255, 50, 50))
            for wx, wy, is_bright in b["windows"]:
                px = bx + wx
                py = by + wy
                if 0 <= px < self.width and 0 <= py < self.height:
                    draw.point((px, py), fill=self.WINDOW_ON if is_bright else self.WINDOW_DIM)

        # 5. Web line & Spider-Man
        sx = int(round(self.spidey_x))
        sy = int(round(self.spidey_y))

        if self.state == "swing":
            hand_x = sx + 5
            hand_y = sy + 1
            ax = int(round(self.anchor_x))
            ay = int(round(self.anchor_y))
            draw.line([hand_x, hand_y, ax, ay], fill=self.WEB_WHITE, width=1)
            # Small web anchor dot on the building
            if 0 <= ax < self.width and 0 <= ay < self.height:
                draw.point((ax, ay), fill=self.WEB_SHADE)

            sprite = self.SPIDEY_SWING_FWD if self.swing_angle < 0.1 else self.SPIDEY_SWING_MID
        else:
            sprite = self.SPIDEY_RELEASE

        self._draw_sprite(draw, sprite, sx, sy)

        # 6. Optional live digital clock in top-left sky
        if self.show_clock:
            now_str = datetime.now().strftime("%I:%M").lstrip("0")
            self._draw_tiny_text(draw, now_str, 2, 2, color=(245, 248, 255))

        self.display_manager.image = img
        self.display_manager.update_display()
