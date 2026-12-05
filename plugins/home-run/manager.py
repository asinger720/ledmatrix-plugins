"""
Home Run - LEDMatrix plugin.

The pitcher deals, the batter crushes it, and the camera follows the ball
from the bat to the outfield wall, where the outfielder leaps and just
misses. Crowd, fireworks, "HOME RUN!", repeat. Pure animation, no network
access and no API keys.
"""

import time
from datetime import datetime

try:
    import pytz
except ImportError:  # core ships pytz; without it the clock uses system time
    pytz = None

from src.plugin_system.base_plugin import BasePlugin
from homerun_scene import HomeRunScene


class HomeRunPlugin(BasePlugin):
    # Animated: ask the core for its fast (8 ms) display loop.
    needs_high_fps = True

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.scene = None
        self._scene_size = None
        self._start = time.monotonic()
        self._last_frame = 0.0
        self._load_config(config)

    def _load_config(self, config):
        """Read every setting. Called from __init__ and on_config_change."""
        self.display_duration = float(config.get("display_duration", 33))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        self.speed = float(config.get("speed", 1.0))
        self.batter_color = tuple(config.get("batter_color", [20, 40, 100]))
        self.batter_pants = tuple(config.get("batter_pants_color", [235, 235, 240]))
        self.batter_skin = tuple(config.get("batter_skin_color", [255, 212, 178]))
        self.fielding_color = tuple(config.get("fielding_color", [200, 40, 40]))
        self.fielding_jersey = tuple(config.get("fielding_jersey_color", [175, 178, 190]))
        mode = config.get("sky_mode")
        if mode not in ("alternate", "clock", "day", "night"):
            # default: follow the real time of day
            mode = "clock"
        self.sky_mode = mode
        self.day_start = int(config.get("day_start_hour", 7)) % 24
        self.night_start = int(config.get("night_start_hour", 18)) % 24
        self._clock_checked = 0.0
        self.show_fireworks = bool(config.get("show_fireworks", True))
        self.show_text = bool(config.get("show_text", True))
        self.scene = None  # rebuild with the new settings on the next frame

    def on_config_change(self, new_config):
        super().on_config_change(new_config)
        self._load_config(self.config)

    def _get_scene(self):
        size = (self.display_manager.width, self.display_manager.height)
        if self.scene is None or self._scene_size != size:
            self.scene = HomeRunScene(
                size[0], size[1], speed=self.speed,
                batter_color=self.batter_color, batter_pants=self.batter_pants,
                batter_skin=self.batter_skin, fielding_color=self.fielding_color,
                fielding_jersey=self.fielding_jersey,
                sky_mode="day" if self.sky_mode == "clock" else self.sky_mode,
                show_fireworks=self.show_fireworks, show_text=self.show_text)
            self._clock_checked = 0.0
            self._scene_size = size
        return self.scene

    def _now(self):
        """Current time in the LEDMatrix timezone (system time as a fallback)."""
        try:
            cm = getattr(self.plugin_manager, "config_manager", None)
            tz = cm.get_timezone() if cm else None
            if tz and pytz is not None:
                return datetime.now(pytz.timezone(tz))
        except Exception:
            pass
        return datetime.now()

    def _is_daytime(self, hour):
        if self.day_start <= self.night_start:
            return self.day_start <= hour < self.night_start
        return hour >= self.day_start or hour < self.night_start

    def update(self):
        pass  # nothing to fetch

    def display(self, force_clear=False):
        try:
            now = time.monotonic()
            if not force_clear and now - self._last_frame < 1.0 / self.fps:
                return
            self._last_frame = now
            scene = self._get_scene()
            if self.sky_mode == "clock" and now - self._clock_checked > 30:
                self._clock_checked = now
                scene.sky_mode = "day" if self._is_daytime(self._now().hour) else "night"
            self.display_manager.image = scene.render(now - self._start)
            self.display_manager.update_display()
        except Exception:
            self.logger.exception("Home Run render failed")

    def get_display_duration(self):
        return self.display_duration
