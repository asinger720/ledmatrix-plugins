import math
import random
from datetime import datetime
from PIL import Image, ImageDraw
from src.plugin_system.base_plugin import BasePlugin

class SpiderManSwingerPlugin(BasePlugin):
    """128x32 & 64x32 Spider-Man web-swinging plugin with NYC bridge, helicopter, 7 moves, and suits."""

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.enable_scrolling = True
        self.scroll_speed = float(self.config.get("scroll_speed", 0.04))
        self.show_clock = bool(self.config.get("show_clock", True))
        self.suit = str(self.config.get("suit", "classic")).lower()

        self.width = getattr(self.display_manager, "width", 128)
        self.height = getattr(self.display_manager, "height", 32)
        self.is_ultrawide = self.width >= 96

        # Night Sky & City Colors
        self.SKY_TOP = (6, 10, 26)
        self.SKY_MID = (12, 18, 42)
        self.SKY_LOW = (22, 28, 58)
        self.MOON_COLOR = (252, 248, 210)
        self.STAR_DIM = (110, 125, 165)
        self.STAR_BRIGHT = (245, 248, 255)

        self.BG_BLDG = (18, 24, 48)
        self.BG_WIN = (65, 75, 110)
        self.BRIDGE_COLOR = (26, 34, 62)
        self.BRIDGE_LIGHT = (240, 190, 90)
        self.FG_BLDG = (10, 14, 28)
        self.FG_EDGE = (32, 42, 74)
        self.WIN_LIT = (252, 212, 85)
        self.WIN_COOL = (150, 210, 252)
        self.WEB_COLOR = (235, 242, 255)
        self.WEB_SHADOW = (140, 160, 195)

        # Suit Palettes
        SUIT_PALETTES = {
            "classic": {
                "P": (225, 24, 24),   # Primary Red
                "S": (22, 68, 195),   # Secondary Blue
                "E": (255, 255, 255), # White Eyes
                "L": (15, 15, 25),    # Dark outline/trim
            },
            "miles": {
                "P": (220, 24, 34),   # Red Mask/Webbing Accent
                "S": (18, 18, 24),    # Stealth Black Suit
                "E": (255, 255, 255), # White Eyes
                "L": (140, 15, 25),   # Dark Red Trim
            },
            "symbiote": {
                "P": (20, 20, 28),    # Symbiote Black
                "S": (34, 36, 48),    # Charcoal Shading
                "E": (255, 255, 255), # Large White Eyes
                "L": (220, 225, 240), # White Chest/Hand Accent
            },
        }
        self.PALETTE = SUIT_PALETTES.get(self.suit, SUIT_PALETTES["classic"])

        # 1. Pendulum Swing Pose (7x7)
        self.SPIDEY_SWING = [
            ".....PP",
            "...PPPE",
            "..PPSSP",
            ".PSSSP.",
            "SS..SS.",
            "S....S.",
            ".......",
        ]

        # 2. Outstretched Aerial Glide Pose (8x6)
        self.SPIDEY_GLIDE = [
            "....PPPE",
            "..PPPPPP",
            "SSSSSSP.",
            "S..SS...",
            "....S...",
            "........",
        ]

        # 3. Headfirst Swan Dive Pose (6x8)
        self.SPIDEY_DIVE = [
            ".S..S.",
            ".SSSS.",
            "..SSP.",
            ".PPPP.",
            "PPPEPP",
            "P.PP.P",
            "..EE..",
            "......",
        ]

        # 4. Horizontal Web-Zip Dash Pose (8x5)
        self.SPIDEY_ZIP = [
            ".....PPE",
            "PPPPPPPP",
            "SSSSSSP.",
            "S..SS...",
            "........",
        ]

        # 5. Tuck Somersault Flip Frames (6x6)
        self.SPIDEY_FLIP_1 = [
            "..PPE.",
            ".PPPP.",
            "PSSSP.",
            ".SSSS.",
            "..SS..",
            "......",
        ]
        self.SPIDEY_FLIP_2 = [
            "..SS..",
            ".SSSS.",
            "PSSSP.",
            ".PPPP.",
            "..EPP.",
            "......",
        ]

        # 6. Rooftop Parkour Run Frames (6x7)
        self.SPIDEY_RUN_1 = [
            "..PPE.",
            ".PPPP.",
            "PSSSPP",
            ".SSSS.",
            "S..SS.",
            "....S.",
            "......",
        ]
        self.SPIDEY_RUN_2 = [
            "..PPE.",
            ".PPPP.",
            ".PSSSP",
            ".SSSS.",
            "..SS..",
            ".S..S.",
            "......",
        ]

        # 7. Crouched Spire Perch Pose (6x6)
        self.SPIDEY_PERCH = [
            "..PPE.",
            ".PPPP.",
            "PSSSPP",
            "S.SS.S",
            "SS..SS",
            "......",
        ]

        # Tiny 3x5 Pixel Font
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

        # Stars spread across full width
        star_count = 24 if self.is_ultrawide else 12
        self.stars = [
            (random.randint(2, self.width - 3), random.randint(1, 13), random.randint(0, 20))
            for _ in range(star_count)
        ]

        # Distant Suspension Bridge (visible on ultrawide or far right)
        self.bridge_x = 68 if self.is_ultrawide else 48

        # Distant Patrol Helicopter
        self.heli_x = float(self.width - 24)
        self.heli_y = 6

        # Background parallax skyline
        self.bg_buildings = []
        bx = 0
        while bx < self.width + 30:
            bw = random.randint(10, 16)
            bh = random.randint(11, 21)
            self.bg_buildings.append({"x": bx, "w": bw, "h": bh})
            bx += bw + random.randint(1, 4)

        # Foreground skyscrapers
        self.fg_buildings = []
        fx = 0
        while fx < self.width + 45:
            self.fg_buildings.append(self._make_fg_building(fx))
            fx += self.fg_buildings[-1]["w"] + random.randint(8, 15)

        # Spider-Man Traversal State Machine
        # States: "swing", "glide", "dive", "flip", "zip", "run", "perch"
        self.spidey_x = 24.0 if self.is_ultrawide else 14.0
        self.spidey_y = 14.0
        self.spidey_vy = 0.0
        self.state = "swing"
        self.state_timer = 0
        self.target_bldg = None
        self.anchor_offset_x = 4
        self.anchor_y = 4
        self.rope_len = 13.0
        self.swing_angle = -0.65
        self.swing_omega = 0.12

        self._attach_next_web(prefer_zip=False)

    def _make_fg_building(self, x):
        w = random.randint(13, 21)
        h = random.randint(11, 21)
        has_spire = random.choice([True, False, False]) and h <= 18
        windows = []
        top_y = self.height - h
        for wy in range(top_y + 2, self.height - 2, 3):
            for wx in range(2, w - 2, 3):
                if random.random() < 0.58:
                    windows.append((wx, wy, random.choice([self.WIN_LIT, self.WIN_LIT, self.WIN_COOL])))
        return {
            "x": float(x),
            "w": w,
            "h": h,
            "has_spire": has_spire,
            "windows": windows,
        }

    def update(self):
        pass

    def _find_anchor_building(self, min_dx=6, max_dx=46):
        candidates = [
            b for b in self.fg_buildings
            if min_dx <= (b["x"] + b["w"] // 2 - self.spidey_x) <= max_dx
        ]
        if candidates:
            return candidates[0]
        ahead = [b for b in self.fg_buildings if b["x"] + b["w"] > self.spidey_x + 4]
        return ahead[0] if ahead else self.fg_buildings[0]

    def _attach_next_web(self, prefer_zip=False):
        target = self._find_anchor_building()
        self.target_bldg = target
        self.anchor_offset_x = target["w"] // 2
        bldg_top = self.height - target["h"]

        if prefer_zip or (self.spidey_y > 19 and random.random() < 0.45):
            self.state = "zip"
            self.state_timer = 13
            self.anchor_y = max(4, bldg_top - (3 if target["has_spire"] else 0))
            return

        self.state = "swing"
        self.anchor_y = max(3, bldg_top - (3 if target["has_spire"] else 0))
        ax = target["x"] + self.anchor_offset_x
        dx = self.spidey_x - ax
        dy = max(6.0, self.spidey_y - self.anchor_y)
        self.rope_len = max(10.0, min(17.0, math.hypot(dx, dy)))
        self.swing_angle = max(-0.85, min(-0.30, math.atan2(dx, dy)))
        self.swing_omega = 0.115

    def _step_physics(self):
        self.frame_count += 1

        # Parallax background skyline & bridge
        if self.frame_count % 3 == 0:
            self.bridge_x -= 1
            if self.bridge_x < -46:
                self.bridge_x = self.width + 18
            for b in self.bg_buildings:
                b["x"] -= 1
            if self.bg_buildings and self.bg_buildings[0]["x"] + self.bg_buildings[0]["w"] < -2:
                self.bg_buildings.pop(0)
                last = self.bg_buildings[-1]
                self.bg_buildings.append({
                    "x": last["x"] + last["w"] + random.randint(1, 4),
                    "w": random.randint(10, 16),
                    "h": random.randint(11, 21),
                })

        # Patrol helicopter movement
        if self.frame_count % 2 == 0:
            self.heli_x -= 0.5
            if self.heli_x < -14:
                self.heli_x = float(self.width + 12)

        # Foreground city scroll speed varies slightly by move
        fg_speed = 1.65 if self.state == "zip" else (0.0 if self.state == "perch" else 1.0)
        for b in self.fg_buildings:
            b["x"] -= fg_speed

        if self.fg_buildings and self.fg_buildings[0]["x"] + self.fg_buildings[0]["w"] < -12:
            self.fg_buildings.pop(0)
            last = self.fg_buildings[-1]
            next_x = last["x"] + last["w"] + random.randint(8, 15)
            self.fg_buildings.append(self._make_fg_building(next_x))

        # --- STATE MACHINE ---
        if self.state == "swing" and self.target_bldg is not None:
            ax = self.target_bldg["x"] + self.anchor_offset_x
            gravity_torque = -0.015 * math.sin(self.swing_angle)
            self.swing_omega += gravity_torque
            self.swing_angle += self.swing_omega

            self.spidey_y = self.anchor_y + self.rope_len * math.cos(self.swing_angle)
            self.spidey_y = max(5.0, min(23.0, self.spidey_y))

            if self.swing_angle >= 0.42 or ax < self.spidey_x - 6:
                self.spidey_vy = -1.65
                roll = random.random()
                if roll < 0.22:
                    self.state = "flip"
                    self.state_timer = 14
                else:
                    self.state = "glide"
                    self.state_timer = 16

        elif self.state == "glide":
            self.spidey_y += self.spidey_vy
            self.spidey_vy += 0.13
            self.state_timer -= 1

            for b in self.fg_buildings:
                btop = self.height - b["h"]
                if (
                    b["x"] + 1 <= self.spidey_x + 3 <= b["x"] + b["w"] - 5
                    and btop - 6 <= self.spidey_y <= btop - 3
                    and self.spidey_vy > 0
                    and b["w"] >= 15
                ):
                    self.spidey_y = float(btop - 6)
                    self.spidey_vy = 0.0
                    self.target_bldg = b
                    self.state = "run"
                    return

            if self.spidey_y <= 8.0 and self.spidey_vy > 0 and random.random() < 0.35:
                self.state = "dive"
                return

            if self.state_timer <= 0 or self.spidey_y >= 19.5:
                self._attach_next_web(prefer_zip=(random.random() < 0.35))

        elif self.state == "dive":
            self.spidey_y += self.spidey_vy
            self.spidey_vy += 0.22
            if self.spidey_y >= 20.5:
                self._attach_next_web(prefer_zip=False)

        elif self.state == "flip":
            self.spidey_y += self.spidey_vy
            self.spidey_vy += 0.16
            self.state_timer -= 1
            if self.state_timer <= 0 or self.spidey_y >= 19.0:
                self._attach_next_web(prefer_zip=False)

        elif self.state == "run" and self.target_bldg is not None:
            btop = self.height - self.target_bldg["h"]
            self.spidey_y = float(btop - 6)
            if self.spidey_x >= self.target_bldg["x"] + self.target_bldg["w"] - 4:
                self.spidey_vy = -1.45
                self.state = "glide"
                self.state_timer = 15

        elif self.state == "zip" and self.target_bldg is not None:
            ax = self.target_bldg["x"] + self.anchor_offset_x
            target_y = max(4.0, float(self.anchor_y - 4))
            self.spidey_y += (target_y - self.spidey_y) * 0.24
            self.state_timer -= 1

            if ax <= self.spidey_x + 4 or self.state_timer <= 0:
                self.spidey_y = target_y
                if self.target_bldg["has_spire"] or random.random() < 0.55:
                    self.state = "perch"
                    self.state_timer = 18
                else:
                    self.state = "run"

        elif self.state == "perch":
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.spidey_vy = -1.4
                self.state = "glide"
                self.state_timer = 14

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

    def _draw_sky_and_moon(self, draw):
        draw.rectangle([0, 0, self.width - 1, 11], fill=self.SKY_TOP)
        draw.rectangle([0, 12, self.width - 1, 22], fill=self.SKY_MID)
        draw.rectangle([0, 23, self.width - 1, self.height - 1], fill=self.SKY_LOW)

        for sx, sy, phase in self.stars:
            twinkle = (self.frame_count + phase) % 24
            color = self.STAR_BRIGHT if twinkle < 16 else self.STAR_DIM
            draw.point((sx, sy), fill=color)

        # Crescent Moon anchored near top-right corner
        mx = self.width - 12
        my = 3
        draw.ellipse([mx, my, mx + 6, my + 6], fill=self.MOON_COLOR)
        draw.ellipse([mx + 2, my - 1, mx + 8, my + 5], fill=self.SKY_TOP)

    def _draw_bridge_and_heli(self, draw):
        # Distant suspension bridge silhouette
        bx = int(self.bridge_x)
        deck_y = 24
        if -45 < bx < self.width + 5:
            # Road deck
            draw.line([bx, deck_y, bx + 42, deck_y], fill=self.BRIDGE_COLOR)
            # Two towers
            for tx in (bx + 10, bx + 32):
                draw.rectangle([tx, 13, tx + 1, self.height - 1], fill=self.BRIDGE_COLOR)
            # Main suspension cables + warm bridge lights
            for dx in range(11):
                sag = int((dx - 5) ** 2 * 0.22)
                draw.point((bx + 11 + dx * 2, 15 + sag), fill=self.BRIDGE_COLOR)
                if dx % 2 == 0:
                    draw.point((bx + 11 + dx * 2, deck_y - 1), fill=self.BRIDGE_LIGHT)

        # Tiny distant patrol helicopter with blinking beacon & spinning rotor
        hx = int(self.heli_x)
        hy = int(self.heli_y)
        if 0 <= hx < self.width - 8:
            # Rotor blades
            rotor_span = 4 if (self.frame_count % 2 == 0) else 2
            draw.line([hx + 3 - rotor_span, hy, hx + 3 + rotor_span, hy], fill=(160, 175, 210))
            # Fuselage & tail boom
            draw.rectangle([hx + 1, hy + 1, hx + 4, hy + 2], fill=(45, 55, 85))
            draw.line([hx + 5, hy + 1, hx + 7, hy + 1], fill=(45, 55, 85))
            # Blinking red strobe
            if (self.frame_count // 4) % 2 == 0:
                draw.point((hx + 2, hy + 2), fill=(255, 50, 50))

    def _draw_buildings(self, draw):
        for b in self.bg_buildings:
            x, w, h = int(b["x"]), b["w"], b["h"]
            top = self.height - h
            draw.rectangle([x, top, x + w - 1, self.height - 1], fill=self.BG_BLDG)
            for wy in range(top + 3, self.height - 2, 4):
                for wx in range(x + 2, x + w - 2, 3):
                    if 0 <= wx < self.width:
                        draw.point((wx, wy), fill=self.BG_WIN)

        for b in self.fg_buildings:
            x, w, h = int(b["x"]), b["w"], b["h"]
            top = self.height - h
            draw.rectangle([x, top, x + w - 1, self.height - 1], fill=self.FG_BLDG)
            draw.line([x, top, x + w - 1, top], fill=self.FG_EDGE)
            draw.line([x, top, x, self.height - 1], fill=self.FG_EDGE)

            if b["has_spire"]:
                sx = x + w // 2
                draw.line([sx, top - 3, sx, top - 1], fill=self.FG_EDGE)
                if (self.frame_count // 6) % 2 == 0:
                    draw.point((sx, top - 4), fill=(255, 45, 45))

            for wx_off, wy, wcolor in b["windows"]:
                wx = x + wx_off
                if 0 <= wx < self.width - 1:
                    draw.rectangle([wx, wy, wx + 1, wy + 1], fill=wcolor)

    def _draw_spidey(self, draw):
        sx = int(self.spidey_x)
        sy = int(self.spidey_y)

        if self.state == "swing" and self.target_bldg is not None:
            ax = int(self.target_bldg["x"] + self.anchor_offset_x)
            ay = int(self.anchor_y)
            hand_x, hand_y = sx + 5, sy + 1
            draw.line([hand_x, hand_y + 1, ax, ay + 1], fill=self.WEB_SHADOW)
            draw.line([hand_x, hand_y, ax, ay], fill=self.WEB_COLOR)
            sprite = self.SPIDEY_SWING
        elif self.state == "zip" and self.target_bldg is not None:
            ax = int(self.target_bldg["x"] + self.anchor_offset_x)
            ay = int(self.anchor_y)
            hand_x, hand_y = sx + 6, sy + 1
            draw.line([hand_x, hand_y, ax, ay], fill=self.WEB_COLOR)
            draw.line([hand_x, hand_y + 1, ax, ay + 1], fill=self.WEB_SHADOW)
            sprite = self.SPIDEY_ZIP
        elif self.state == "dive":
            sprite = self.SPIDEY_DIVE
        elif self.state == "flip":
            sprite = self.SPIDEY_FLIP_1 if (self.frame_count // 2) % 2 == 0 else self.SPIDEY_FLIP_2
        elif self.state == "run":
            sprite = self.SPIDEY_RUN_1 if (self.frame_count // 2) % 2 == 0 else self.SPIDEY_RUN_2
        elif self.state == "perch":
            sprite = self.SPIDEY_PERCH
        else:
            sprite = self.SPIDEY_GLIDE

        for r_idx, row in enumerate(sprite):
            for c_idx, ch in enumerate(row):
                if ch in self.PALETTE:
                    px, py = sx + c_idx, sy + r_idx
                    if 0 <= px < self.width and 0 <= py < self.height:
                        draw.point((px, py), fill=self.PALETTE[ch])

    def display(self, force_clear=False):
        self._step_physics()

        img = Image.new("RGB", (self.width, self.height), self.SKY_TOP)
        draw = ImageDraw.Draw(img)

        self._draw_sky_and_moon(draw)
        self._draw_bridge_and_heli(draw)
        self._draw_buildings(draw)
        self._draw_spidey(draw)

        if self.show_clock:
            now_str = datetime.now().strftime("%I:%M").lstrip("0")
            self._draw_tiny_text(draw, now_str, 2, 2, color=(240, 245, 255))

        self.display_manager.image = img
        self.display_manager.update_display()
