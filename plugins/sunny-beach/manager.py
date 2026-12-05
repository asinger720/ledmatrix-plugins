"""
Sunny Beach - LEDMatrix plugin.

An animated beach on a sunny day: waves roll in and wash up the sand,
clouds drift, gulls fly by, the sun glints on the water. Pure animation,
no network access and no API keys.
"""

import os
import sys
import time
from datetime import datetime

from src.plugin_system.base_plugin import BasePlugin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beach_scene import BeachScene  # noqa: E402
import countdown  # noqa: E402

try:
    import pytz
except ImportError:  # core ships pytz; without it the clock uses system time
    pytz = None


class SunnyBeachPlugin(BasePlugin):
    # Animated: ask the core for its fast (8 ms) display loop.
    needs_high_fps = True

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.scene = None
        self._scene_size = None
        self._start = time.monotonic()
        self._last_frame = 0.0
        self._load_config(config)
        self.logger.info("Sunny Beach plugin initialized")

    # ---------------------------------------------------------- config
    def _load_config(self, config):
        """Read every setting. Called from __init__ and on_config_change."""
        self.display_duration = float(config.get("display_duration", 30))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        self.speed = float(config.get("speed", 1.0))
        self.cloud_count = int(config.get("cloud_count", 3))
        self.bird_count = int(config.get("bird_count", 3))
        self.show_palm = bool(config.get("show_palm", True))
        self.show_umbrella = bool(config.get("show_umbrella", True))
        self.show_boat = bool(config.get("show_boat", True))
        self.umbrella_color = tuple(config.get("umbrella_color", [230, 50, 60]))
        # countdown overlay
        self.cd_enabled = bool(config.get("countdown_enabled", False))
        self.cd_target = countdown.parse_target(config.get("countdown_date", ""),
                                                config.get("countdown_time", "00:00"))
        self.cd_label = str(config.get("countdown_label", "VACATION IN"))
        self.cd_arrival = str(config.get("arrival_message", "VACATION TIME!"))
        self.cd_show_hours = bool(config.get("show_hours_last_day", True))
        self.cd_label_color = tuple(config.get("countdown_label_color", [255, 255, 255]))
        self.cd_count_color = tuple(config.get("countdown_number_color", [255, 220, 60]))
        if self.cd_enabled and self.cd_target is None:
            self.logger.warning("Sunny Beach countdown is on but countdown_date is not "
                                "a YYYY-MM-DD date; showing the beach without it")
        self._cd_checked = 0.0
        self.scene = None  # rebuild with the new settings on the next frame

    def on_config_change(self, new_config):
        super().on_config_change(new_config)
        self._load_config(self.config)

    def _ensure_scene(self):
        size = (self.display_manager.width, self.display_manager.height)
        if self.scene is None or self._scene_size != size:
            self.scene = BeachScene(
                size[0], size[1], speed=self.speed,
                cloud_count=self.cloud_count, bird_count=self.bird_count,
                show_palm=self.show_palm, show_umbrella=self.show_umbrella,
                show_boat=self.show_boat, umbrella_color=self.umbrella_color)
            self._scene_size = size
            self._cd_checked = 0.0

    # ---------------------------------------------------------- countdown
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

    def _refresh_countdown(self):
        if not (self.cd_enabled and self.cd_target):
            self.scene.overlay = []
            return
        parts = countdown.countdown_text(self._now(), self.cd_target, self.cd_label,
                                         self.cd_arrival, self.cd_show_hours)
        if parts is None:
            self.scene.overlay = []
            return
        label, count = parts
        lines = countdown.layout(label, count, self.scene.dw)
        if not count:                      # departure day message
            self.scene.overlay = [[(l, self.cd_count_color)] for l in lines]
        elif len(lines) == 1:              # "VACATION IN 23 DAYS" on one line
            self.scene.overlay = [[(label.upper().strip(), self.cd_label_color),
                                   (count, self.cd_count_color)]]
        else:                              # label on top, count underneath
            self.scene.overlay = [[(lines[0], self.cd_label_color)],
                                  [(lines[1], self.cd_count_color)]]

    # ---------------------------------------------------------- lifecycle
    def update(self):
        pass  # nothing to fetch

    def display(self, force_clear=False):
        try:
            now = time.monotonic()
            if not force_clear and now - self._last_frame < 1.0 / self.fps:
                return
            self._last_frame = now
            self._ensure_scene()
            if now - self._cd_checked > 5:
                self._cd_checked = now
                self._refresh_countdown()
            self.display_manager.image = self.scene.render(now - self._start)
            self.display_manager.update_display()
        except Exception:
            self.logger.exception("Sunny Beach render failed")

    def get_display_duration(self):
        return self.display_duration
