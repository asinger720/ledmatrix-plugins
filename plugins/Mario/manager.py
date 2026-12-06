import random
from datetime import datetime
from PIL import Image, ImageDraw
from src.plugin_system.base_plugin import BasePlugin

class MarioRunnerPlugin(BasePlugin):
    """128x32 & 64x32 Side-scrolling Mario animation plugin with Goombas, bricks, hills, and clock."""

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.enable_scrolling = True
        self.scroll_speed = float(self.config.get("scroll_speed", 0.04))
        self.show_clock = bool(self.config.get("show_clock", True))

        self.width = getattr(self.display_manager, "width", 128)
        self.height = getattr(self.display_manager, "height", 32)
        self.is_ultrawide = self.width >= 96

        # Colors
        self.SKY = (92, 148, 252)
        self.GROUND_TOP = (0, 168, 0)
        self.GROUND_DIRT = (200, 76, 12)
        self.GROUND_DARK = (128, 32, 0)
        self.PIPE_GREEN = (0, 168, 0)
        self.PIPE_LIGHT = (128, 208, 16)
        self.PIPE_DARK = (0, 104, 0)
        self.Q_GOLD = (252, 152, 56)
        self.Q_LIGHT = (252, 216, 168)
        self.Q_DARK = (172, 80, 0)
        self.BRICK_RED = (200, 76, 12)
        self.BRICK_LIGHT = (252, 188, 176)
        self.BRICK_DARK = (0, 0, 0)
        self.USED_BLOCK = (136, 112, 80)
        self.CLOUD_WHITE = (252, 252, 252)
        self.HILL_GREEN = (0, 148, 0)
        self.HILL_SPOT = (0, 104, 0)
        self.BUSH_GREEN = (128, 208, 16)

        # Sprite Palettes
        self.PALETTE = {
            "R": (228, 0, 0),      # Red hat/shirt
            "S": (252, 188, 176),  # Skin
            "H": (104, 68, 0),     # Hair/shoes
            "B": (0, 88, 248),     # Blue overalls
            "Y": (252, 216, 0),    # Coin gold
            "G": (172, 80, 0),     # Goomba brown
            "W": (252, 252, 252),  # Goomba eyes
            "K": (0, 0, 0),        # Black pupil/feet
        }

        # 8x10 Mario Sprites
        self.MARIO_RUN_1 = [
            "..RRRR..",
            ".RRRRRR.",
            ".HHSSHS.",
            ".HSSSSS.",
            "..HHHH..",
            ".RRBRR..",
            "RRRBBBRR",
            "SSBBBBSS",
            "..BB.BB.",
            ".HH...HH",
        ]

        self.MARIO_RUN_2 = [
            "..RRRR..",
            ".RRRRRR.",
            ".HHSSHS.",
            ".HSSSSS.",
            "..HHHH..",
            "..RRBR..",
            ".RRBBBR.",
            ".SSBBBS.",
            "...BBB..",
            "..HH.HH.",
        ]

        self.MARIO_JUMP = [
            "..RRRR.S",
            ".RRRRRRS",
            ".HHSSHSS",
            ".HSSSSS.",
            "..HHHH..",
            "RRRBBBR.",
            "SSBBBBBR",
            "..BBBBHH",
            ".HH..BB.",
            "......HH",
        ]

        # 8x7 Goomba Sprites
        self.GOOMBA_1 = [
            "..GGGG..",
            ".GGGGGG.",
            "GWWGGWWG",
            "GKWGGKWG",
            "GGGGGGGG",
            "..SSSS..",
            ".KK..KK.",
        ]

        self.GOOMBA_2 = [
            "..GGGG..",
            ".GGGGGG.",
            "GWWGGWWG",
            "GKWGGKWG",
            "GGGGGGGG",
            "..SSSS..",
            "..KK.KK.",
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

        # World state
        self.ground_y = 27
        self.mario_x = 18 if self.is_ultrawide else 10
        self.mario_y = self.ground_y - 10
        self.mario_vy = 0.0
        self.is_jumping = False

        self.scroll_x = 0
        self.frame_count = 0
        self.score_coins = 0

        # Background parallax elements (hills, bushes, clouds)
        self.hills = [
            {"x": 8, "h": 9},
            {"x": 64, "h": 7},
            {"x": 118, "h": 10},
        ]
        self.bushes = [
            {"x": 36, "w": 14},
            {"x": 92, "w": 18},
        ]
        self.clouds = [(24, 3), (58, 5), (94, 2), (126, 4)]

        # Initial level layout populated across full width
        self.entities = [
            {"type": "brick", "x": 42, "y": 12, "bump_offset": 0},
            {"type": "qblock", "x": 49, "y": 12, "hit": False, "bump_offset": 0, "coin_y": None, "coin_timer": 0},
            {"type": "brick", "x": 56, "y": 12, "bump_offset": 0},
            {"type": "goomba", "x": 78, "y": self.ground_y - 7, "squished": False, "squish_timer": 0},
            {"type": "pipe", "x": 104, "y": 20, "h": 7},
            {"type": "qblock", "x": 128, "y": 12, "hit": False, "bump_offset": 0, "coin_y": None, "coin_timer": 0},
            {"type": "qblock", "x": 136, "y": 12, "hit": False, "bump_offset": 0, "coin_y": None, "coin_timer": 0},
        ]

    def update(self):
        pass

    def _spawn_next_chunk(self):
        furthest_x = max(e["x"] for e in self.entities) if self.entities else self.width
        start_x = furthest_x + random.randint(24, 34)
        pattern = random.choice(["block_trio", "goomba", "pipe", "double_q", "goomba_duo"])

        if pattern == "block_trio":
            self.entities.append({"type": "brick", "x": start_x, "y": 12, "bump_offset": 0})
            self.entities.append({"type": "qblock", "x": start_x + 7, "y": 12, "hit": False, "bump_offset": 0, "coin_y": None, "coin_timer": 0})
            self.entities.append({"type": "brick", "x": start_x + 14, "y": 12, "bump_offset": 0})
        elif pattern == "double_q":
            self.entities.append({"type": "qblock", "x": start_x, "y": 12, "hit": False, "bump_offset": 0, "coin_y": None, "coin_timer": 0})
            self.entities.append({"type": "qblock", "x": start_x + 8, "y": 12, "hit": False, "bump_offset": 0, "coin_y": None, "coin_timer": 0})
        elif pattern == "goomba":
            self.entities.append({"type": "goomba", "x": start_x, "y": self.ground_y - 7, "squished": False, "squish_timer": 0})
        elif pattern == "goomba_duo":
            self.entities.append({"type": "goomba", "x": start_x, "y": self.ground_y - 7, "squished": False, "squish_timer": 0})
            self.entities.append({"type": "goomba", "x": start_x + 12, "y": self.ground_y - 7, "squished": False, "squish_timer": 0})
        elif pattern == "pipe":
            pipe_h = random.choice([6, 8])
            self.entities.append({"type": "pipe", "x": start_x, "y": self.ground_y - pipe_h, "h": pipe_h})

    def _step_physics(self):
        self.frame_count += 1
        speed = 1

        # Parallax clouds (1/3 speed)
        if self.frame_count % 3 == 0:
            self.clouds = [((cx - 1) if cx > -12 else self.width + 6, cy) for cx, cy in self.clouds]

        # Parallax background hills & bushes (1/2 speed)
        if self.frame_count % 2 == 0:
            for h in self.hills:
                h["x"] -= 1
                if h["x"] < -24:
                    h["x"] = self.width + random.randint(10, 30)
            for b in self.bushes:
                b["x"] -= 1
                if b["x"] < -20:
                    b["x"] = self.width + random.randint(12, 36)

        # Scroll ground & entities
        self.scroll_x = (self.scroll_x + speed) % 8
        for ent in self.entities:
            if ent["type"] == "goomba" and not ent["squished"]:
                ent["x"] -= (speed + (1 if self.frame_count % 2 == 0 else 0))
            else:
                ent["x"] -= speed

            if ent["type"] in ("qblock", "brick") and ent["bump_offset"] < 0:
                ent["bump_offset"] += 1

            if ent["type"] == "qblock" and ent["coin_timer"] > 0:
                ent["coin_y"] -= 1.5
                ent["coin_timer"] -= 1
                if ent["coin_timer"] == 0:
                    ent["coin_y"] = None

            if ent["type"] == "goomba" and ent["squished"]:
                ent["squish_timer"] -= 1

        # Remove off-screen or finished squished entities
        self.entities = [
            e for e in self.entities
            if e["x"] > -16 and not (e["type"] == "goomba" and e["squished"] and e["squish_timer"] <= 0)
        ]

        # Keep world populated ahead of right edge
        if not self.entities or max(e["x"] for e in self.entities) < self.width + 18:
            self._spawn_next_chunk()

        # AI Jump Triggers (Pipes, Goombas, or unhit ? blocks)
        if not self.is_jumping:
            for ent in self.entities:
                dist = ent["x"] - self.mario_x
                if ent["type"] == "pipe" and 6 <= dist <= 11:
                    self.mario_vy = -3.4
                    self.is_jumping = True
                    break
                elif ent["type"] == "goomba" and not ent["squished"] and 7 <= dist <= 13:
                    self.mario_vy = -3.0
                    self.is_jumping = True
                    break
                elif ent["type"] == "qblock" and not ent["hit"] and 2 <= dist <= 5:
                    self.mario_vy = -3.1
                    self.is_jumping = True
                    break

        # Apply Mario Vertical Physics & Collisions
        if self.is_jumping:
            self.mario_y += self.mario_vy
            self.mario_vy += 0.38  # Gravity

            mario_top = self.mario_y
            mario_bottom = self.mario_y + 10
            mario_center_x = self.mario_x + 4

            for ent in self.entities:
                # Head-bonk on ? blocks or bricks
                if ent["type"] in ("qblock", "brick"):
                    block_bottom = ent["y"] + 7
                    if (
                        ent["x"] - 1 <= mario_center_x <= ent["x"] + 7
                        and mario_top <= block_bottom
                        and self.mario_vy < 0
                    ):
                        self.mario_y = block_bottom
                        self.mario_vy = 0.8
                        ent["bump_offset"] = -3
                        if ent["type"] == "qblock" and not ent["hit"]:
                            ent["hit"] = True
                            ent["coin_y"] = ent["y"] - 5
                            ent["coin_timer"] = 8
                            self.score_coins += 1

                # Stomp on Goomba while falling
                elif ent["type"] == "goomba" and not ent["squished"]:
                    if (
                        ent["x"] - 2 <= mario_center_x <= ent["x"] + 9
                        and ent["y"] - 2 <= mario_bottom <= ent["y"] + 5
                        and self.mario_vy > 0
                    ):
                        ent["squished"] = True
                        ent["squish_timer"] = 8
                        self.mario_vy = -2.3
                        self.score_coins += 1

            # Land on ground
            floor_y = self.ground_y - 10
            if self.mario_y >= floor_y:
                self.mario_y = floor_y
                self.mario_vy = 0.0
                self.is_jumping = False

    def _draw_sprite(self, draw, sprite, x, y):
        for row_idx, row in enumerate(sprite):
            for col_idx, ch in enumerate(row):
                if ch in self.PALETTE:
                    px = int(x + col_idx)
                    py = int(y + row_idx)
                    if 0 <= px < self.width and 0 <= py < self.height:
                        draw.point((px, py), fill=self.PALETTE[ch])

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

    def _draw_cloud(self, draw, x, y):
        draw.rectangle([x + 2, y, x + 7, y + 3], fill=self.CLOUD_WHITE)
        draw.rectangle([x, y + 1, x + 9, y + 3], fill=self.CLOUD_WHITE)

    def _draw_hill(self, draw, x, h):
        base_y = self.ground_y - 1
        for dy in range(h):
            span = h - dy
            draw.line([x + dy, base_y - dy, x + h * 2 - dy, base_y - dy], fill=self.HILL_GREEN)
        if h >= 7:
            draw.point((x + h, base_y - h + 3), fill=self.HILL_SPOT)
            draw.point((x + h - 2, base_y - h + 5), fill=self.HILL_SPOT)

    def _draw_bush(self, draw, x, w):
        base_y = self.ground_y - 1
        draw.rectangle([x, base_y - 2, x + w, base_y], fill=self.BUSH_GREEN)
        draw.rectangle([x + 2, base_y - 4, x + w - 2, base_y - 2], fill=self.BUSH_GREEN)

    def _draw_brick(self, draw, ent):
        x = int(ent["x"])
        y = int(ent["y"] + ent["bump_offset"])
        draw.rectangle([x, y, x + 6, y + 6], fill=self.BRICK_RED, outline=self.BRICK_DARK)
        draw.line([x + 1, y + 1, x + 5, y + 1], fill=self.BRICK_LIGHT)
        draw.line([x + 1, y + 3, x + 5, y + 3], fill=self.BRICK_DARK)
        draw.point((x + 3, y + 2), fill=self.BRICK_DARK)
        draw.point((x + 2, y + 4), fill=self.BRICK_DARK)
        draw.point((x + 4, y + 5), fill=self.BRICK_DARK)

    def _draw_qblock(self, draw, ent):
        x = int(ent["x"])
        y = int(ent["y"] + ent["bump_offset"])

        if ent["coin_y"] is not None:
            cy = int(ent["coin_y"])
            coin_w = 2 if (self.frame_count % 4 < 2) else 1
            cx = x + 3 if coin_w == 1 else x + 2
            draw.rectangle([cx, cy, cx + coin_w, cy + 3], fill=(252, 216, 0))

        if ent["hit"]:
            draw.rectangle([x, y, x + 6, y + 6], fill=self.USED_BLOCK, outline=(60, 40, 20))
            for rx, ry in [(1, 1), (5, 1), (1, 5), (5, 5)]:
                draw.point((x + rx, y + ry), fill=(40, 30, 20))
        else:
            draw.rectangle([x, y, x + 6, y + 6], fill=self.Q_GOLD, outline=self.Q_DARK)
            for qx, qy in [(3, 1), (4, 1), (2, 2), (4, 2), (3, 3), (3, 5)]:
                draw.point((x + qx, y + qy), fill=self.Q_LIGHT)

    def _draw_pipe(self, draw, ent):
        x = int(ent["x"])
        y = int(ent["y"])
        bottom = self.ground_y - 1
        draw.rectangle([x, y, x + 7, y + 2], fill=self.PIPE_GREEN, outline=self.PIPE_DARK)
        draw.line([x + 1, y + 1, x + 2, y + 1], fill=self.PIPE_LIGHT)
        if bottom >= y + 3:
            draw.rectangle([x + 1, y + 3, x + 6, bottom], fill=self.PIPE_GREEN, outline=self.PIPE_DARK)
            draw.line([x + 2, y + 3, x + 2, bottom - 1], fill=self.PIPE_LIGHT)

    def _draw_goomba(self, draw, ent):
        x = int(ent["x"])
        y = int(ent["y"])
        if ent["squished"]:
            draw.rectangle([x + 1, self.ground_y - 3, x + 6, self.ground_y - 2], fill=(172, 80, 0))
            draw.rectangle([x, self.ground_y - 1, x + 7, self.ground_y - 1], fill=(0, 0, 0))
        else:
            sprite = self.GOOMBA_1 if (self.frame_count // 3) % 2 == 0 else self.GOOMBA_2
            self._draw_sprite(draw, sprite, x, y)

    def _draw_hud(self, draw):
        # Top-left live digital clock
        if self.show_clock:
            now_str = datetime.now().strftime("%I:%M").lstrip("0")
            self._draw_tiny_text(draw, now_str, 2, 2, color=(255, 255, 255))

        # Top-right coin icon + 2-digit counter anchored to right edge (works for 64px & 128px)
        coin_x = self.width - 14
        text_x = self.width - 9
        draw.rectangle([coin_x, 2, coin_x + 2, 5], fill=(252, 216, 0))
        draw.point((coin_x + 1, 3), fill=(252, 252, 200))
        count_str = f"{self.score_coins % 100:02d}"
        self._draw_tiny_text(draw, count_str, text_x, 2, color=(255, 255, 255))

    def display(self, force_clear=False):
        self._step_physics()

        img = Image.new("RGB", (self.width, self.height), self.SKY)
        draw = ImageDraw.Draw(img)

        # Parallax background hills, bushes, and clouds
        for h in self.hills:
            self._draw_hill(draw, h["x"], h["h"])
        for b in self.bushes:
            self._draw_bush(draw, b["x"], b["w"])
        for cx, cy in self.clouds:
            self._draw_cloud(draw, cx, cy)

        # Scrolling ground
        draw.rectangle([0, self.ground_y, self.width - 1, self.height - 1], fill=self.GROUND_DIRT)
        draw.line([0, self.ground_y, self.width - 1, self.ground_y], fill=self.GROUND_TOP)
        for gx in range(-self.scroll_x, self.width, 8):
            draw.line([gx, self.ground_y + 2, gx + 5, self.ground_y + 2], fill=self.GROUND_DARK)
            draw.line([gx + 3, self.ground_y + 2, gx + 3, self.height - 1], fill=self.GROUND_DARK)

        # Entities
        for ent in self.entities:
            if ent["type"] == "brick":
                self._draw_brick(draw, ent)
            elif ent["type"] == "qblock":
                self._draw_qblock(draw, ent)
            elif ent["type"] == "pipe":
                self._draw_pipe(draw, ent)
            elif ent["type"] == "goomba":
                self._draw_goomba(draw, ent)

        # Mario
        if self.is_jumping:
            sprite = self.MARIO_JUMP
        else:
            sprite = self.MARIO_RUN_1 if (self.frame_count // 3) % 2 == 0 else self.MARIO_RUN_2
        self._draw_sprite(draw, sprite, self.mario_x, self.mario_y)

        # HUD
        self._draw_hud(draw)

        self.display_manager.image = img
        self.display_manager.update_display()
