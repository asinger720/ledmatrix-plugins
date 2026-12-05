"""
Astronaut Float plugin for LEDMatrix.

A little astronaut drifts through parallax starfields while planets, a moon
and the odd shooting star pass by. Pure animation - no network or API keys.
"""

import time

from src.plugin_system.base_plugin import BasePlugin
from astronaut_scene import AstronautScene


class AstronautFloatPlugin(BasePlugin):

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self._scene = None
        self._scene_size = None
        self._start = time.monotonic()
        self._last_frame = 0.0
        self._load_config(config)

    # ------------------------------------------------------------- config
    def _load_config(self, config):
        self.display_duration = float(config.get("display_duration", 30))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        self.speed = float(config.get("speed", 1.0))
        self.accent = tuple(config.get("accent_color", [255, 140, 20]))
        self.star_density = float(config.get("star_density", 1.0))
        self.show_planets = bool(config.get("show_planets", True))
        self._scene = None  # rebuild with new settings on next frame

    def on_config_change(self, new_config):
        super().on_config_change(new_config)
        self._load_config(self.config)

    # The controller runs its fast loop only for plugins that ask for it.
    @property
    def needs_high_fps(self):
        return True

    # ------------------------------------------------------------ helpers
    def _panel_size(self):
        dm = self.display_manager
        try:
            return int(dm.width), int(dm.height)
        except Exception:
            return int(dm.matrix.width), int(dm.matrix.height)

    def _get_scene(self):
        size = self._panel_size()
        if self._scene is None or self._scene_size != size:
            self._scene = AstronautScene(
                size[0], size[1], speed=self.speed, accent=self.accent,
                star_density=self.star_density, show_planets=self.show_planets)
            self._scene_size = size
        return self._scene

    # ---------------------------------------------------------- lifecycle
    def update(self):
        pass  # nothing to fetch

    def display(self, force_clear=False):
        now = time.monotonic()
        # The high-FPS loop calls us ~125x/s; only draw at the configured rate.
        if not force_clear and now - self._last_frame < 1.0 / self.fps:
            return
        self._last_frame = now
        try:
            frame = self._get_scene().render(now - self._start)
            self.display_manager.image = frame
            self.display_manager.update_display()
        except Exception as e:  # never take down the rotation
            self.logger.error("Astronaut render failed: %s", e, exc_info=True)
