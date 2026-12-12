"""
Sports Hour: sports plugins only during games and for a few minutes each hour.

LEDMatrix's per-plugin schedules allow one time window a day. This plugin
draws nothing; every ~20 seconds it works out what should be on the panel and,
when that changes, rewrites the schedules of the plugins it manages:

* While any plugin reports a live game, the sports plugins stay hidden too.
  Game Day (live priority) has the panel, and every plugin set to "hide while
  a game is live" stays off.
* With no game live, between day_start and day_end, the sports plugins show
  for the first update_minutes of every hour. With sports_only_during_update
  on, every other scheduled plugin is hidden for those minutes, so the update
  is sports only.
* The rest of the time the sports plugins are hidden and everything else is
  back on its day window.

Hiding is LEDMatrix's own plugin schedule (a start == end window), never the
plugin's enabled flag, so hidden plugins stay loaded and keep their data fresh
(Game Day keeps drawing with the scoreboards' code). The plugin also schedules
itself permanently off so it never takes a turn on the panel. Turning it off
puts every managed plugin back on its day window.
"""

from datetime import datetime, time as dtime
from typing import Any, Dict, Optional

from src.plugin_system.base_plugin import BasePlugin

try:
    import pytz
except ImportError:  # pragma: no cover - LEDMatrix ships pytz
    pytz = None

CLOSED = "00:00"  # start == end: an empty window, never inside
NEVER_MANAGED = {"game-day", "clock-simple"}


def _parse(hhmm: str, fallback: str) -> dtime:
    try:
        h, m = str(hhmm).split(":")
        return dtime(int(h), int(m))
    except (TypeError, ValueError):
        h, m = fallback.split(":")
        return dtime(int(h), int(m))


class SportsHourPlugin(BasePlugin):
    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self._load_settings(config)
        self._last_state: Optional[tuple] = None

    # ------------------------------------------------------------ settings
    def _load_settings(self, config: Dict[str, Any]) -> None:
        self.sports = [p for p in (config.get("sports_plugins") or []) if isinstance(p, str)]
        self.minutes = max(1, min(59, int(config.get("update_minutes", 5) or 5)))
        self.day_start_str = str(config.get("day_start", "07:00"))
        self.day_end_str = str(config.get("day_end", "21:00"))
        self.day_start = _parse(self.day_start_str, "07:00")
        self.day_end = _parse(self.day_end_str, "21:00")
        self.sports_only = bool(config.get("sports_only_during_update", True))

    def on_config_change(self, new_config: Dict[str, Any]) -> None:
        super().on_config_change(new_config)
        self.config = new_config
        self._load_settings(new_config)
        self._last_state = None  # re-apply with the new settings

    def get_update_interval(self):
        return 20.0

    # --------------------------------------------------------------- state
    def _config_manager(self):
        return getattr(self.plugin_manager, "config_manager", None)

    def _now(self, cfg: Dict[str, Any]) -> datetime:
        tz_name = cfg.get("timezone")
        if pytz and tz_name:
            try:
                return datetime.now(pytz.timezone(tz_name))
            except Exception:  # pylint: disable=broad-except
                pass
        return datetime.now()

    def _game_live(self) -> bool:
        """The same question LEDMatrix asks for "hide while a game is live"."""
        plugins = getattr(self.plugin_manager, "plugins", {}) or {}
        for pid, plugin in list(plugins.items()):
            if pid == self.plugin_id or not getattr(plugin, "enabled", True):
                continue
            try:
                if hasattr(plugin, "has_live_content") and plugin.has_live_content():
                    return True
            except Exception as e:  # pylint: disable=broad-except
                self.logger.debug("has_live_content failed for %s: %s", pid, e)
        return False

    def _in_day(self, now: datetime) -> bool:
        t = now.time()
        if self.day_start <= self.day_end:
            return self.day_start <= t < self.day_end
        return t >= self.day_start or t < self.day_end

    def desired_state(self, now: datetime, live: bool) -> tuple:
        """(sports_open, others_open) for this moment."""
        if not self._in_day(now):
            return (False, True)  # their own day windows keep them off at night
        if live:
            return (False, True)  # hide_when_live already clears the others
        update = now.minute < self.minutes
        return (update, not (update and self.sports_only))

    # --------------------------------------------------------------- write
    def _window(self, old: Optional[Dict[str, Any]], open_: bool) -> Dict[str, Any]:
        entry = dict(old or {})
        entry.update({
            "enabled": True,
            "mode": "global",
            "start_time": self.day_start_str if open_ else CLOSED,
            "end_time": self.day_end_str if open_ else CLOSED,
        })
        entry.setdefault("hide_when_live", False)
        entry.pop("days", None)
        return entry

    def _apply(self, sports_open: bool, others_open: bool) -> bool:
        cm = self._config_manager()
        if cm is None:
            self.logger.warning("No config manager; cannot change plugin schedules")
            return False
        cfg = cm.load_config()
        schedules = dict(cfg.get("plugin_schedules") or {})
        installed = set((getattr(self.plugin_manager, "plugins", {}) or {}).keys())
        new = dict(schedules)

        # Never take a turn on the panel ourselves.
        new[self.plugin_id] = self._window(schedules.get(self.plugin_id), False)

        for pid in self.sports:
            if pid in installed or pid in schedules:
                new[pid] = self._window(schedules.get(pid), sports_open)

        # Every other plugin with a day window (not the clock, not Game Day).
        for pid, entry in schedules.items():
            if pid in self.sports or pid == self.plugin_id or pid in NEVER_MANAGED:
                continue
            if not isinstance(entry, dict) or not entry.get("enabled", True):
                continue
            new[pid] = self._window(entry, others_open)

        if new == schedules:
            return True
        cfg["plugin_schedules"] = new
        try:
            if hasattr(cm, "save_config_atomic"):
                result = cm.save_config_atomic(cfg, create_backup=False)
                status = getattr(getattr(result, "status", None), "value", "success")
                if status != "success":
                    self.logger.warning("Saving schedules failed: %s", getattr(result, "message", status))
                    return False
            else:
                cm.save_config(cfg)
        except Exception:  # pylint: disable=broad-except
            self.logger.exception("Saving schedules failed")
            return False
        self.logger.info("Sports %s, everything else %s",
                         "showing" if sports_open else "hidden",
                         "on its day window" if others_open else "hidden")
        return True

    # ---------------------------------------------------------- plugin API
    def update(self) -> None:
        cm = self._config_manager()
        if cm is None:
            return
        now = self._now(cm.load_config())
        state = self.desired_state(now, self._game_live())
        if state != self._last_state and self._apply(*state):
            self._last_state = state

    def display(self, force_clear: bool = False) -> None:
        # Scheduled permanently off; draw nothing if ever asked.
        if force_clear:
            self.display_manager.clear()
            self.display_manager.update_display()

    def on_disable(self) -> None:
        """Put everything back on its day window."""
        try:
            self._apply(True, True)
        finally:
            self._last_state = None
        super().on_disable()
