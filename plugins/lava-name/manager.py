"""
Lava Name plugin for LEDMatrix.

Any name in big rounded letters, with lava lamp wax rising and sinking
inside them. No network access or API keys.
"""

import random
import time

from src.plugin_system.base_plugin import BasePlugin
from lava_scene import THEMES, LavaNameScene


def _rgb(value, default):
    try:
        r, g, b = (max(0, min(255, int(v))) for v in value)
        return r, g, b
    except (TypeError, ValueError):
        return default


class LavaNamePlugin(BasePlugin):

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        # start somewhere different after each restart
        self._start = time.monotonic() - random.uniform(0, 600)
        self._last_frame = 0.0
        self._load_config(config)

    def _load_config(self, config):
        self.display_duration = float(config.get("display_duration", 20))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        name = str(config.get("name") or "").strip() or "LAVA"
        if config.get("all_caps", True):
            name = name.upper()
        self.name = name[:24]
        self.style = config.get("style", "inside")
        self.theme = config.get("theme", "classic")
        self.speed = float(config.get("speed", 1.0))
        self.amount = float(config.get("lava_amount", 1.0))
        self.text_color = _rgb(config.get("text_color"), (255, 255, 255))
        edge = _rgb(config.get("custom_lava_color"), (255, 60, 0))
        liquid = _rgb(config.get("custom_liquid_color"), (40, 0, 90))
        core = tuple(int(c + (255 - c) * .45) for c in edge)
        self.custom = (liquid, edge, core)
        self._scene = None

    def on_config_change(self, new_config):
        super().on_config_change(new_config)
        self._load_config(self.config)

    @property
    def needs_high_fps(self):
        return True

    def get_display_duration(self):
        return self.display_duration

    def update(self):
        pass  # nothing to fetch

    def _get_scene(self):
        dm = self.display_manager
        try:
            size = int(dm.width), int(dm.height)
        except Exception:
            size = int(dm.matrix.width), int(dm.matrix.height)
        if self._scene is None or (self._scene.w, self._scene.h) != size:
            self._scene = LavaNameScene(
                size[0], size[1], name=self.name, style=self.style, theme=self.theme,
                speed=self.speed, amount=self.amount, custom=self.custom, text_color=self.text_color)
        return self._scene

    def display(self, force_clear=False):
        mono = time.monotonic()
        if not force_clear and mono - self._last_frame < 1.0 / self.fps:
            return
        away = mono - self._last_frame > 3
        self._last_frame = mono
        try:
            scene = self._get_scene()
            if self.theme == "surprise" and (away or scene.theme == "surprise"):
                # new colors each time it comes around
                scene.theme = random.choice([c for c in THEMES if c != scene.theme])
            self.display_manager.image = scene.render(mono - self._start)
            self.display_manager.update_display()
        except Exception as e:  # never take down the rotation
            self.logger.error("Lava Name render failed: %s", e, exc_info=True)
