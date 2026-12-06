"""
Santa's Sleigh plugin for LEDMatrix.

Santa and his reindeer fly over a snowy town at night, dropping presents onto
the roofs, with an optional "19 DAYS TO CHRISTMAS" countdown at the top.
Pure animation - no network or API keys.
"""

import time
from datetime import date, datetime

from src.plugin_system.base_plugin import BasePlugin
from santa_scene import SantaScene

try:
    import pytz
except ImportError:  # core ships pytz; without it the clock uses system time
    pytz = None


def countdown_lines(today, width, from_days, label_color, number_color):
    """Overlay lines for today's date, or [] to hide the countdown."""
    xmas = date(today.year, 12, 25)
    if today > xmas:
        xmas = date(today.year + 1, 12, 25)
    days = (xmas - today).days
    wide = width >= 100
    if days == 0:
        return [[("MERRY CHRISTMAS!", number_color)]] if wide else \
            [[("MERRY", number_color)], [("CHRISTMAS!", label_color)]]
    if days > from_days:
        return []
    if days == 1:
        return [[("CHRISTMAS EVE!", number_color)]] if wide else \
            [[("CHRISTMAS", number_color)], [("EVE!", label_color)]]
    n = "%d DAYS" % days
    if wide:
        return [[(n, number_color), ("TO CHRISTMAS", label_color)]]
    return [[(n, number_color)], [("TO GO!", label_color)]]


class SantaSleighPlugin(BasePlugin):

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self._scene = None
        self._scene_size = None
        self._start = time.monotonic()
        self._last_frame = 0.0
        self._cd_checked = 0.0
        self._load_config(config)

    # ------------------------------------------------------------- config
    def _load_config(self, config):
        self.display_duration = float(config.get("display_duration", 30))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        self.speed = float(config.get("speed", 1.0))
        self.snow = bool(config.get("show_snow", True))
        self.cd_enabled = bool(config.get("show_countdown", True))
        self.cd_from = int(config.get("countdown_starts_days_before", 60))
        self.cd_label_color = tuple(config.get("countdown_label_color", [255, 255, 255]))
        self.cd_number_color = tuple(config.get("countdown_number_color", [255, 215, 60]))
        self._scene = None
        self._cd_checked = 0.0

    def on_config_change(self, new_config):
        super().on_config_change(new_config)
        self._load_config(self.config)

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
            self._scene = SantaScene(size[0], size[1], speed=self.speed, snow=self.snow)
            self._scene_size = size
            self._cd_checked = 0.0
        return self._scene

    def _now(self):
        """Current time in the LEDMatrix timezone (system time as a fallback)."""
        try:
            cm = getattr(self.plugin_manager, "config_manager", None)
            tz = cm.get_timezone() if cm else None
            if tz and pytz is not None:
                return datetime.now(pytz.timezone(tz)).replace(tzinfo=None)
        except Exception:
            pass
        return datetime.now()

    # ---------------------------------------------------------- lifecycle
    def update(self):
        pass  # nothing to fetch

    def display(self, force_clear=False):
        mono = time.monotonic()
        if not force_clear and mono - self._last_frame < 1.0 / self.fps:
            return
        self._last_frame = mono
        try:
            scene = self._get_scene()
            if mono - self._cd_checked > 30 or self._cd_checked == 0.0:
                self._cd_checked = mono
                scene.overlay = countdown_lines(
                    self._now().date(), scene.dw, self.cd_from,
                    self.cd_label_color, self.cd_number_color) if self.cd_enabled else []
            self.display_manager.image = scene.render(mono - self._start)
            self.display_manager.update_display()
        except Exception as e:  # never take down the rotation
            self.logger.error("Santa's Sleigh render failed: %s", e, exc_info=True)

    def get_display_duration(self):
        return self.display_duration
