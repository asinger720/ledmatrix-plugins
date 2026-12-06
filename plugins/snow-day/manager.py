"""
Snow Day plugin for LEDMatrix.

A snowy hillside village: falling snow, a kid sledding, a snowman, smoking
chimneys and glowing windows. Day or night follows the real clock, and the
holiday lights and the sleigh in the night sky come out for the holidays.
Pure animation - no network or API keys.
"""

import datetime
import time

from src.plugin_system.base_plugin import BasePlugin
from snow_scene import SnowScene


def _in_holidays(today):
    """Nov 25 through Jan 6."""
    return (today.month == 11 and today.day >= 25) or today.month == 12 or \
        (today.month == 1 and today.day <= 6)


class SnowDayPlugin(BasePlugin):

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
        self.snow_amount = float(config.get("snow_amount", 1.0))
        self.time_of_day = config.get("time_of_day", "auto")
        self.night_start = int(config.get("night_starts_hour", 17))
        self.night_end = int(config.get("night_ends_hour", 7))
        self.lights_mode = config.get("holiday_lights", "holidays")
        self.sleigh_mode = config.get("sleigh", "december")
        self._scene = None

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
            self._scene = SnowScene(size[0], size[1], speed=self.speed,
                                    snow_amount=self.snow_amount)
            self._scene_size = size
        return self._scene

    def _is_night(self, now):
        if self.time_of_day == "day":
            return False
        if self.time_of_day == "night":
            return True
        h = now.hour
        if self.night_start > self.night_end:
            return h >= self.night_start or h < self.night_end
        return self.night_start <= h < self.night_end

    def _mode_on(self, mode, now):
        if mode == "always":
            return True
        if mode == "never":
            return False
        if mode == "december":
            return now.month == 12
        return _in_holidays(now)

    # ---------------------------------------------------------- lifecycle
    def update(self):
        pass  # nothing to fetch

    def display(self, force_clear=False):
        mono = time.monotonic()
        if not force_clear and mono - self._last_frame < 1.0 / self.fps:
            return
        self._last_frame = mono
        try:
            now = datetime.datetime.now()
            frame = self._get_scene().render(
                mono - self._start, night=self._is_night(now),
                lights=self._mode_on(self.lights_mode, now),
                sleigh=self._mode_on(self.sleigh_mode, now))
            self.display_manager.image = frame
            self.display_manager.update_display()
        except Exception as e:  # never take down the rotation
            self.logger.error("Snow Day render failed: %s", e, exc_info=True)
