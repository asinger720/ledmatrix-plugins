import math
import random
from datetime import datetime
from PIL import Image, ImageDraw
from src.plugin_system.base_plugin import BasePlugin


class SpidermanSwingerPlugin(BasePlugin):
    """64x32 Spider-Man web-swinging, web-zipping, and spire-perching plugin for LEDMatrix."""

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.enable_scrolling = True
        self.scroll_speed = float(self.config.get("scroll_speed", 0.04))
        self.show_clock = bool(self.config.get("show_clock", True))
        self.suit = str(self.config.get("suit", "classic")).lower()

        self.width = getattr(self.display_manager, "width", 64)
        self.height = getattr(self.display_manager, "height", 32)

        # Night sky & city colors
        self.SKY_TOP = (6, 10, 28)
        self.SKY_BOTTOM = (18, 24, 58)
        self.MOON_COLOR = (252, 244, 196)
        self.STAR_DIM = (110, 125, 175)
        self.STAR_BRIGHT = (235, 240, 255)

        self.BG_BLDG = (16, 22, 46)
        self.BG_WIN = (65, 75, 115)

        self.FG_BLDG = (24, 30, 56)
        self.FG_EDGE = (42, 52, 88)
        self.FG_SPIRE = (70, 82, 125)
        self.WIN_LIT = (252, 212, 72)
        self.WIN_OFF = (14, 18, 36)

        self.WEB_COLOR = (235, 242, 255)
        self.ZIP_LINE_COLOR = (195, 225, 255)

        # Suit palettes
        self.SUIT_PALETTES = {
            "classic": {
                "P": (228, 16, 24),    # Primary red
                "S": (16, 68, 216),    # Secondary blue
                "E": (255, 255, 255),  # Eyes white
                "O": (12, 12, 20),     # Outline/webbing
            },
            "miles": {
                "P": (18, 18, 24),     # Primary black
                "S": (224, 16, 28),    # Secondary red trim/webbing
                "E": (255, 255, 255),  # Eyes white
                "O": (224, 16, 28),    # Red accents
            },
            "symbiote": {
                "P": (14, 14, 20),     # Primary jet black
                "S": (245, 245, 255),  # White chest/back emblem
                "E": (255, 255, 255),  # Large white eyes
                "O": (40, 44, 62),     # Subtle dark sheen
            },
        }
        self.palette = self.SUIT_PALETTES.get(self.suit, self.SUIT_PALETTES["classic"])

        # 7x8 Spider-Man Sprites
        self.SPIDEY_SWING = [
            ".....PP",
            "...PPPE",
            "..PPSSP",
            ".PPSSPP",
            "PP.SS..",
            "S..SS..",
            "..S..S.",
            ".P....P",
        ]

        self.SPIDEY_FLIP_1 = [
            "..PPP..",
            ".PPPE..",
            ".PPSSP.",
            "PPSSSPP",
            ".SSSSS.",
            "..S.S..",
            ".P...P.",
            ".......",
        ]

        self.SPIDEY_FLIP_2 = [
            ".......",
            ".P...P.",
            "..S.S..",
            ".SSSSS.",
            "PPSSSPP",
            ".PPSSP.",
            "..EPPP.",
            "..PPP..",
        ]

        self.SPIDEY_ZIP = [
            "....PPP",
            "...PPPE",
            "..PPSSP",
            "PPSSSSP",
            ".PPSS..",
            "..S..S.",
            ".P....P",
            ".......",
        ]

        self.SPIDEY_PERCH = [
            "..PPP..",
            ".PPPE..",
            ".PPSSP.",
            "PPSSSPP",
            "P.SSS.P",
            ".S...S.",
            "P.....P",
            ".......",
        ]

        # 3x5 Pixel Font for digital clock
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
        self.stars = [
            (6, 4, 0), (19, 2, 1), (31, 6, 0), (44, 3, 1),
            (51, 8, 0), (14, 9, 1), (37, 2, 0), (26, 8, 1),
        ]

        # Background parallax skyscrapers
        self.bg_buildings = [
            {"x": 0, "w": 11, "h": 15},
            {"x": 13, "w": 14, "h": 19},
            {"x": 30, "w": 10, "h": 13},
            {"x": 42, "w": 15, "h": 18},
            {"x": 59, "w": 12, "h": 14},
        ]

        # Foreground skyscrapers (some with spires for perching)
        self.fg_buildings = []
        self._init_fg_buildings()

        # Spider-Man state machine: "swing", "air", "zip", "perch"
        self.state = "swing"
        self.spidey_x = 18.0
        self.spidey_y = 16.0
        self.vx = 1.6
        self.vy = 0.0

        self.anchor_x = 34.0
        self.anchor_y = 5.0
        self.rope_len = 15.0
        self.swing_angle = -0.65
        self.swing_omega = 0.13

        self.target_bldg = None
        self.perch_timer = 0
        self.zip_target_x = 0.0
        self.zip_target_y = 0.0

    def _make_building(self, x, force_spire=None):
        w = random.randint(10, 14)
        has_spire = random.choice([True, False, False]) if force_spire is None else force_spire
        h = random.randint(12, 18) if has_spire else random.randint(10, 21)
        spire_h = random.randint(3, 5) if has_spire else 0
        windows = []
        top_y = self.height - h
        for wy in range(top_y + 2, self.height - 2, 3):
            for wx in range(x + 2, x + w - 2, 3):
                windows.append((wx - x, wy - top_y, random.random() < 0.55))
        return {
            "x": float(x),
            "w": w,
            "h": h,
            "spire_h": spire_h,
            "windows": windows,
        }

    def _init_fg_buildings(self):
        cursor = -4
        idx = 0
        while cursor < self.width + 32:
            b = self._make_building(cursor, force_spire=(idx % 3 == 1))
            self.fg_buildings.append(b)
            cursor += b["w"] + random.randint(6, 11)
            idx += 1

    def update(self):
        pass

    def _find_next_anchor_building(self, min_x=24):
        candidates = [b for b in self.fg_buildings if (b["x"] + b["w"] // 2) >= min_x]
        if candidates:
            return min(candidates, key=lambda b: b["x"])
        return None

    def _step_simulation(self):
        self.frame_count += 1
        scroll_dx = 1.1 if self.state != "perch" else 0.0

        # Scroll background layer slowly
        if self.frame_count % 2 == 0 and scroll_dx > 0:
            for b in self.bg_buildings:
                b["x"] -= 1
            if self.bg_buildings and self.bg_buildings[0]["x"] + self.bg_buildings[0]["w"] < 0:
                self.bg_buildings.pop(0)
                last_x = max(b["x"] + b["w"] for b in self.bg_buildings)
                self.bg_buildings.append({
                    "x": last_x + random.randint(2, 5),
                    "w": random.randint(10, 15),
                    "h": random.randint(12, 19),
                })

        # Scroll foreground buildings & anchor
        for b in self.fg_buildings:
            b["x"] -= scroll_dx
        self.anchor_x -= scroll_dx
        self.zip_target_x -= scroll_dx

        if self.fg_buildings and self.fg_buildings[0]["x"] + self.fg_buildings[0]["w"] < -8:
            self.fg_buildings.pop(0)
            last_end = max(b["x"] + b["w"] for b in self.fg_buildings)
            self.fg_buildings.append(self._make_building(last_end + random.randint(6, 11)))

        # State transitions & physics
        if self.state == "swing":
            # Pendulum motion
            gravity_term = -0.016 * math.sin(self.swing_angle)
            self.swing_omega += gravity_term
            self.swing_angle += self.swing_omega

            self.spidey_x = self.anchor_x + self.rope_len * math.sin(self.swing_angle) - 3
            self.spidey_y = self.anchor_y + self.rope_len * math.cos(self.swing_angle) - 4

            # Release web at upswing apex
            if self.swing_angle >= 0.62 or self.spidey_x >= 34:
                self.vx = 1.4
                self.vy = -1.7
                next_b = self._find_next_anchor_building(min_x=30)
                if next_b and next_b["spire_h"] > 0 and random.random() < 0.45:
                    # Perch on upcoming spire
                    self.target_bldg = next_b
                    self.state = "air"
                elif next_b and random.random() < 0.40:
                    # Web-zip horizontally toward tall facade
                    self.target_bldg = next_b
                    self.zip_target_x = next_b["x"] + 2
                    self.zip_target_y = max(7.0, float(self.height - next_b["h"] + 2))
                    self.state = "zip"
                else:
                    self.target_bldg = next_b
                    self.state = "air"

        elif self.state == "air":
            # Mid-air somersault arc
            self.spidey_x += (self.vx - scroll_dx * 0.65)
            self.spidey_y += self.vy
            self.vy += 0.16

            # Check if landing on a spire perch
            if self.target_bldg and self.target_bldg["spire_h"] > 0:
                spire_x = self.target_bldg["x"] + self.target_bldg["w"] // 2
                spire_top_y = self.height - self.target_bldg["h"] - self.target_bldg["spire_h"]
                if abs((self.spidey_x + 3) - spire_x) <= 4 and self.vy > 0 and self.spidey_y + 6 >= spire_top_y:
                    self.spidey_x = spire_x - 3
                    self.spidey_y = spire_top_y - 6
                    self.state = "perch"
                    self.perch_timer = 18
                    return

            # Attach new web line when descending
            if self.vy > 0.35 or self.spidey_y > 18:
                b = self._find_next_anchor_building(min_x=28)
                if b:
                    self.anchor_x = b["x"] + b["w"] // 2
                    self.anchor_y = max(3.0, float(self.height - b["h"] - b["spire_h"]))
                else:
                    self.anchor_x = 46.0
                    self.anchor_y = 4.0

                dx = (self.spidey_x + 3) - self.anchor_x
                dy = (self.spidey_y + 2) - self.anchor_y
                self.rope_len = max(11.0, min(18.0, math.hypot(dx, dy)))
                self.swing_angle = max(-0.85, min(-0.35, math.atan2(dx, max(4.0, dy))))
                self.swing_omega = 0.12
                self.state = "swing"

        elif self.state == "zip":
            # High-speed straight-line web-zip toward anchor point
            dx = self.zip_target_x - (self.spidey_x + 5)
            dy = self.zip_target_y - (self.spidey_y + 2)
            dist = math.hypot(dx, dy)
            if dist <= 5.0 or self.spidey_x >= 38:
                # Transition straight into a fresh swing off the zipped building
                b = self._find_next_anchor_building(min_x=32)
                if b:
                    self.anchor_x = b["x"] + b["w"] // 2
                    self.anchor_y = max(3.0, float(self.height - b["h"] - b["spire_h"]))
                else:
                    self.anchor_x = 48.0
                    self.anchor_y = 4.0
                self.rope_len = 14.0
                self.swing_angle = -0.60
                self.swing_omega = 0.13
                self.state = "swing"
            else:
                step = 2.6
                self.spidey_x += (dx / dist) * step - scroll_dx * 0.4
                self.spidey_y += (dy / dist) * step

        elif self.state == "perch":
            # Crouched on spire tip surveying city
            if self.target_bldg:
                spire_x = self.target_bldg["x"] + self.target_bldg["w"] // 2
                spire_top_y = self.height - self.target_bldg["h"] - self.target_bldg["spire_h"]
                self.spidey_x = spire_x - 3
                self.spidey_y = spire_top_y - 6

            self.perch_timer -= 1
            if self.perch_timer <= 0:
                # Leap off spire into a web-zip or swing
                b = self._find_next_anchor_building(min_x=int(self.spidey_x + 14))
                if b:
                    self.zip_target_x = b["x"] + 2
                    self.zip_target_y = max(7.0, float(self.height - b["h"] + 2))
                    self.state = "zip"
                else:
                    self.vx = 1.5
                    self.vy = -1.6
                    self.state = "air"

        # Keep Spider-Man framed cleanly in viewport
        self.spidey_x = max(6.0, min(38.0, self.spidey_x))
        self.spidey_y = max(4.0, min(22.0, self.spidey_y))

    def _draw_tiny_text(self, draw, text, x, y, color=(255, 255, 255)):
        cursor_x = x
        for ch in text:
            glyph = self.DIGITS.get(ch)
            if glyph:
                for r_idx, row in enumerate(glyph):
                    for c_idx, bit in enumerate(row):
                        if bit == "1":
                            draw.point((cursor_x + c_idx, y + r_idx), fill=color)
                cursor_x += len(glyph[0]) + 1
            else:
                cursor_x += 2

    def _draw_sprite(self, draw, sprite, x, y):
        for r_idx, row in enumerate(sprite):
            for c_idx, ch in enumerate(row):
                if ch in self.palette:
                    px = int(x + c_idx)
                    py = int(y + r_idx)
                    if 0 <= px < self.width and 0 <= py < self.height:
                        draw.point((px, py), fill=self.palette[ch])

    def display(self, force_clear=False):
        self._step_simulation()

        img = Image.new("RGB", (self.width, self.height), self.SKY_TOP)
        draw = ImageDraw.Draw(img)

        # Subtle night sky horizon gradient
        for y in range(self.height):
            t = y / float(self.height)
            r = int(self.SKY_TOP[0] + (self.SKY_BOTTOM[0] - self.SKY_TOP[0]) * t)
            g = int(self.SKY_TOP[1] + (self.SKY_BOTTOM[1] - self.SKY_TOP[1]) * t)
            b = int(self.SKY_TOP[2] + (self.SKY_BOTTOM[2] - self.SKY_TOP[2]) * t)
            draw.line([0, y, self.width - 1, y], fill=(r, g, b))

        # Twinkling stars
        for sx, sy, phase in self.stars:
            twinkle = ((self.frame_count // 6) + phase) % 2 == 0
            draw.point((sx, sy), fill=self.STAR_BRIGHT if twinkle else self.STAR_DIM)

        # Crescent moon in top-right sky
        mx, my = 56, 4
        draw.ellipse([mx, my, mx + 5, my + 5], fill=self.MOON_COLOR)
        draw.ellipse([mx + 2, my - 1, mx + 6, my + 4], fill=self.SKY_TOP)

        # Background skyline
        for b in self.bg_buildings:
            bx = int(b["x"])
            by = self.height - b["h"]
            draw.rectangle([bx, by, bx + b["w"] - 1, self.height - 1], fill=self.BG_BLDG)
            for wy in range(by + 2, self.height - 2, 4):
                for wx in range(bx + 2, bx + b["w"] - 2, 4):
                    if 0 <= wx < self.width:
                        draw.point((wx, wy), fill=self.BG_WIN)

        # Foreground skyscrapers & spires
        for b in self.fg_buildings:
            bx = int(b["x"])
            by = self.height - b["h"]
            bw = b["w"]
            draw.rectangle([bx, by, bx + bw - 1, self.height - 1], fill=self.FG_BLDG, outline=self.FG_EDGE)

            # Rooftop spire
            if b["spire_h"] > 0:
                sx = bx + bw // 2
                draw.line([sx, by - b["spire_h"], sx, by - 1], fill=self.FG_SPIRE)
                # Blinking red aviation beacon on spire tip
                if (self.frame_count // 5) % 2 == 0:
                    draw.point((sx, by - b["spire_h"]), fill=(255, 45, 45))

            # Building windows
            for wx_off, wy_off, lit in b["windows"]:
                wx = bx + wx_off
                wy = by + wy_off
                if 0 <= wx < self.width and 0 <= wy < self.height:
                    draw.point((wx, wy), fill=self.WIN_LIT if lit else self.WIN_OFF)

        # Web lines
        hand_x = int(self.spidey_x + 6)
        hand_y = int(self.spidey_y + 1)
        if self.state == "swing":
            draw.line([hand_x, hand_y, int(self.anchor_x), int(self.anchor_y)], fill=self.WEB_COLOR)
        elif self.state == "zip":
            draw.line([hand_x, hand_y, int(self.zip_target_x), int(self.zip_target_y)], fill=self.ZIP_LINE_COLOR)
            # Speed streak behind Spider-Man during web-zip
            draw.line([int(self.spidey_x - 3), int(self.spidey_y + 4), int(self.spidey_x - 1), int(self.spidey_y + 4)], fill=(140, 180, 240))

        # Select Spider-Man sprite
        if self.state == "swing":
            sprite = self.SPIDEY_SWING
        elif self.state == "zip":
            sprite = self.SPIDEY_ZIP
        elif self.state == "perch":
            sprite = self.SPIDEY_PERCH
        else:
            sprite = self.SPIDEY_FLIP_1 if (self.frame_count // 3) % 2 == 0 else self.SPIDEY_FLIP_2

        self._draw_sprite(draw, sprite, self.spidey_x, self.spidey_y)

        # Live digital clock in top-left sky
        if self.show_clock:
            now_str = datetime.now().strftime("%I:%M").lstrip("0")
            self._draw_tiny_text(draw, now_str, 2, 2, color=(255, 255, 255))

        self.display_manager.image = img
        self.display_manager.update_display()
