"""
Surf Kid plugin for LEDMatrix.

A kid paddles into a wave, pops up and surfs it: carves, airs, gets barreled
and either rides off throwing a shaka or wipes out and paddles back. Pure
animation - no network or API keys.
"""

import time

from src.plugin_system.base_plugin import BasePlugin
from surf_scene import SurfScene


def _rgb(v, default):
    try:
        return tuple(int(c) for c in v)[:3] if v and len(v) >= 3 else default
    except (TypeError, ValueError):
        return default


class SurfKidPlugin(BasePlugin):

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
        self.opts = {
            "speed": float(config.get("speed", 1.0)),
            "sky": config.get("sky", "day"),
            "board_color": _rgb(config.get("board_color"), (255, 215, 40)),
            "stripe_color": _rgb(config.get("stripe_color"), (230, 50, 50)),
            "shirt_color": _rgb(config.get("shirt_color"), (235, 55, 60)),
            "shorts_color": _rgb(config.get("shorts_color"), (255, 150, 30)),
            "skin_color": _rgb(config.get("skin_color"), (235, 180, 130)),
            "hair_color": _rgb(config.get("hair_color"), (110, 60, 25)),
            "show_gulls": bool(config.get("show_gulls", True)),
            "wipeouts": bool(config.get("wipeouts", True)),
        }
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
            self._scene = SurfScene(size[0], size[1], **self.opts)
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
            self.logger.error("Surf Kid render failed: %s", e, exc_info=True)
