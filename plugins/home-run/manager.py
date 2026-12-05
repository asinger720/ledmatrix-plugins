"""
Home Run - LEDMatrix plugin.

The pitcher deals, the batter crushes it, and the camera follows the ball
from the bat to the outfield wall, where the outfielder leaps and just
misses. Crowd, fireworks, "HOME RUN!", repeat. Pure animation, no network
access and no API keys.
"""

import time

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
        self.night = bool(config.get("night_game", True))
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
                fielding_jersey=self.fielding_jersey, night=self.night,
                show_fireworks=self.show_fireworks, show_text=self.show_text)
            self._scene_size = size
        return self.scene

    def update(self):
        pass  # nothing to fetch

    def display(self, force_clear=False):
        try:
            now = time.monotonic()
            if not force_clear and now - self._last_frame < 1.0 / self.fps:
                return
            self._last_frame = now
            self.display_manager.image = self._get_scene().render(now - self._start)
            self.display_manager.update_display()
        except Exception:
            self.logger.exception("Home Run render failed")

    def get_display_duration(self):
        return self.display_duration
