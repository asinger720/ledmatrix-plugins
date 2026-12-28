"""
Sports Hour: sports plugins only during games and for a few minutes each hour.

LEDMatrix's per-plugin schedules allow one time window a day. This plugin
draws nothing; every ~20 seconds it works out what should be on the panel and,
when that changes, rewrites the schedules of the plugins it manages:

* While Game Day has a live game, the sports plugins stay hidden: Game Day
  (live priority) has the panel.
* While a sports plugin itself has a live game and Game Day does not (or is
  not installed), that plugin is let through so the game can show.
* With no game live, between day_start and day_end, the sports plugins show
  for the first update_minutes of every hour. With sports_only_during_update
  on, every other scheduled plugin is hidden for those minutes, as long as
  there is a sports plugin running to show instead.
* The rest of the time the sports plugins are hidden and everything else is
  on its own schedule.

Hiding is LEDMatrix's own plugin schedule (a start == end window), never the
plugin's enabled flag, so hidden plugins stay loaded and keep their data fresh
(Game Day keeps drawing with the scoreboards' code). A hidden plugin's own
schedule is kept inside its entry (SAVED) and put back untouched afterwards,
also when Sports Hour is turned off or removed. The plugin schedules itself
permanently off so it never takes a turn on the panel.
"""

from datetime import datetime, time as dtime
from typing import Any, Dict, FrozenSet, Optional, Set

from src.plugin_system.base_plugin import BasePlugin

try:
    import pytz
except ImportError:  # pragma: no cover - LEDMatrix ships pytz
    pytz = None

CLOSED = "00:00"  # start == end: an empty window, never inside
GAME_DAY = "game-day"
NEVER_MANAGED = {GAME_DAY, "clock-simple"}
SAVED = "sports_hour_saved"  # a hidden entry's own schedule; None = it had none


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

    def _running(self) -> Dict[str, Any]:
        plugins = getattr(self.plugin_manager, "plugins", {}) or {}
        return {pid: p for pid, p in list(plugins.items())
                if pid != self.plugin_id and getattr(p, "enabled", True)}

    def _live_plugins(self) -> Set[str]:
        """Which of Game Day and the sports plugins have a live game.

        Only these count: a weather alert is live content too, but it is no
        reason to drop the hourly scores.
        """
        live = set()
        for pid, plugin in self._running().items():
            if pid != GAME_DAY and pid not in self.sports:
                continue
            try:
                if hasattr(plugin, "has_live_content") and plugin.has_live_content():
                    live.add(pid)
            except Exception as e:  # pylint: disable=broad-except
                self.logger.debug("has_live_content failed for %s: %s", pid, e)
        return live

    def _in_day(self, now: datetime) -> bool:
        t = now.time()
        if self.day_start <= self.day_end:
            return self.day_start <= t < self.day_end
        return t >= self.day_start or t < self.day_end

    def desired_state(self, now: datetime, live: Set[str]) -> tuple:
        """(sports plugins to let through, others_open) for this moment."""
        if GAME_DAY in live:
            return (frozenset(), True)  # Game Day has the panel
        # Without Game Day a live game may run past day_end; with it, Game Day
        # decides what plays at night.
        if live and (self._in_day(now) or GAME_DAY not in self._running()):
            return (frozenset(live), True)
        if not self._in_day(now) or now.minute >= self.minutes:
            return (frozenset(), True)
        running = frozenset(self._running()).intersection(self.sports)
        # Nothing to show instead: leave the other plugins alone.
        return (running, not (running and self.sports_only))

    # --------------------------------------------------------------- write
    def _own_schedule(self, pid: str, entry: Any) -> Any:
        """The plugin's own schedule behind ``entry``; None when it has none."""
        if not isinstance(entry, dict):
            return entry
        if SAVED in entry:
            return entry[SAVED]
        if (pid not in NEVER_MANAGED and entry.get("mode") == "global"
                and entry.get("start_time") == CLOSED and entry.get("end_time") == CLOSED):
            # Hidden by 1.0.0, which did not keep the original window.
            return {**entry, "start_time": self.day_start_str, "end_time": self.day_end_str}
        return entry

    @staticmethod
    def _hidden(own: Any) -> Dict[str, Any]:
        return {
            "enabled": True,
            "mode": "global",
            "start_time": CLOSED,
            "end_time": CLOSED,
            "hide_when_live": bool(isinstance(own, dict) and own.get("hide_when_live")),
            SAVED: own,
        }

    def _apply(self, sports_open: FrozenSet[str], others_open: bool, release: bool = False) -> bool:
        """Write the schedules; ``release`` puts back every plugin's own."""
        cm = self._config_manager()
        if cm is None:
            self.logger.warning("No config manager; cannot change plugin schedules")
            return False
        cfg = cm.load_config()
        schedules = cfg.get("plugin_schedules")
        schedules = dict(schedules) if isinstance(schedules, dict) else {}

        # Start from everyone's own schedule, then hide what should be hidden.
        own = {pid: self._own_schedule(pid, entry) for pid, entry in schedules.items()
               if pid != self.plugin_id}
        new = {pid: entry for pid, entry in own.items() if entry is not None}
        if not release:
            new[self.plugin_id] = {"enabled": True, "mode": "global", "start_time": CLOSED,
                                   "end_time": CLOSED, "hide_when_live": False}
            hide = {pid for pid in self.sports
                    if pid in self._running() and pid not in sports_open}
            if not others_open:
                hide.update(pid for pid, entry in own.items()
                            if pid not in self.sports and pid not in NEVER_MANAGED
                            and isinstance(entry, dict) and entry.get("enabled", True))
            for pid in hide - {self.plugin_id}:
                new[pid] = self._hidden(own.get(pid))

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
                         "showing: " + ", ".join(sorted(sports_open)) if sports_open else "hidden",
                         "on its own schedule" if others_open else "hidden")
        return True

    # ---------------------------------------------------------- plugin API
    def update(self) -> None:
        cm = self._config_manager()
        if cm is None:
            return
        now = self._now(cm.load_config())
        state = self.desired_state(now, self._live_plugins())
        if state != self._last_state and self._apply(*state):
            self._last_state = state

    def display(self, force_clear: bool = False) -> None:
        # Scheduled permanently off; draw nothing if ever asked.
        if force_clear:
            self.display_manager.clear()
            self.display_manager.update_display()

    def on_disable(self) -> None:
        """Put every plugin back on its own schedule."""
        try:
            self._apply(frozenset(), True, release=True)
        finally:
            self._last_state = None
        super().on_disable()
