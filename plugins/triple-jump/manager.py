"""
Triple Jump plugin for LEDMatrix.

Pure animation - no network or API keys. The drawing is in jump_scene.py.
"""

import datetime
import time

from src.plugin_system.base_plugin import BasePlugin
from jump_scene import JumpScene


class TripleJumpPlugin(BasePlugin):

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self._scene = None
        self._scene_size = None
        self._t = 0.0             # scene time, advanced only while on screen
        self._last_frame = 0.0
        self._load_config(config)

    # ------------------------------------------------------------- config
    def _load_config(self, config):
        self.display_duration = float(config.get("display_duration", 32))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        self.speed = float(config.get("speed", 1.0))
        self.show_hud = bool(config.get("show_hud", True))
        self.jersey = config.get("jersey_color", "blue")
        self.units = config.get("units", "feet")
        self.time_of_day = config.get("time_of_day", "auto")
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

    def _is_night(self):
        if self.time_of_day in ("day", "night"):
            return self.time_of_day == "night"
        return not 7 <= datetime.datetime.now().hour < 17

    def _get_scene(self):
        size = self._panel_size()
        if self._scene is None or self._scene_size != size:
            self._scene = JumpScene(size[0], size[1], speed=self.speed, show_hud=self.show_hud,
                                    kind="triple", jersey=self.jersey, units=self.units)
            self._scene_size = size
            self._t = 0.0
        return self._scene

    # ---------------------------------------------------------- lifecycle
    def update(self):
        pass  # nothing to fetch

    def display(self, force_clear=False):
        now = time.monotonic()
        # The high-FPS loop calls us ~125x/s; only draw at the configured rate.
        if not force_clear and now - self._last_frame < 1.0 / self.fps:
            return
        dt = now - self._last_frame
        self._last_frame = now
        # pick up where it left off after time off-screen
        self._t += dt if dt < 0.5 else 1.0 / self.fps
        try:
            frame = self._get_scene().render(self._t, night=self._is_night())
            self.display_manager.image = frame
            self.display_manager.update_display()
        except Exception as e:  # never take down the rotation
            self.logger.error("Triple Jump render failed: %s", e, exc_info=True)

    def get_display_duration(self):
        return self.display_duration
