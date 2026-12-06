"""
Bridge to ChuckBuilds' scoreboard plugins.

Reads the live games their NBA / MLB / NFL plugins already keep in memory and
draws the full-screen score with their own GameRenderer and logos, so their
updates show up here automatically. Every step is optional: if their plugin
isn't installed, or an update renames something, the caller falls back to
Game Day's own scoreboard and logs one warning.
"""

import importlib.util
import inspect
import logging
import sys
from pathlib import Path

PLUGIN_IDS = {"nba": "basketball-scoreboard", "mlb": "baseball-scoreboard", "nfl": "football-scoreboard"}
LIVE_ATTRS = {"nba": "nba_live", "mlb": "mlb_live", "nfl": "nfl_live"}

log = logging.getLogger("game-day.bridge")


class ChuckBuildsBridge:

    def __init__(self, plugin_manager):
        self.pm = plugin_manager
        self._renderer_cls = {}      # league -> (source mtime, class or None)
        self._warned = set()

    def _warn_once(self, key, msg, *args):
        if key not in self._warned:
            self._warned.add(key)
            log.warning(msg, *args)

    def plugin(self, league):
        pid = PLUGIN_IDS[league]
        try:
            plugins = getattr(self.pm, "plugins", None) or {}
            inst = plugins.get(pid)
            if inst is None and hasattr(self.pm, "get_plugin"):
                inst = self.pm.get_plugin(pid)
            return inst
        except Exception:
            return None

    def live_games(self, league, favs, all_teams=False):
        """Their live games involving our teams, or every live game with
        all_teams (their dicts, plus 'league' and 'fav')."""
        inst = self.plugin(league)
        if inst is None:
            return None                      # not installed / not loaded
        try:
            mgr = getattr(inst, LIVE_ATTRS[league], None)
            games = list(getattr(mgr, "live_games", None) or [])
            out = []
            for g in games:
                if not isinstance(g, dict) or g.get("is_final"):
                    continue
                is_fav = bool({str(g.get("home_abbr", "")).upper(),
                               str(g.get("away_abbr", "")).upper()} & set(favs))
                if is_fav or all_teams:
                    g = dict(g)
                    g.setdefault("league", league)
                    g["fav"] = is_fav
                    out.append(g)
            return out
        except Exception as e:
            self._warn_once(("live", league), "Could not read %s live games (%s); using ESPN directly",
                            PLUGIN_IDS[league], e)
            return None

    def _load_renderer(self, league):
        inst = self.plugin(league)
        if inst is None:
            return None
        try:
            src = Path(inspect.getfile(type(inst))).resolve().parent / "game_renderer.py"
            mtime = src.stat().st_mtime
        except Exception:
            return None
        cached = self._renderer_cls.get(league)
        if cached and cached[0] == mtime:
            return cached[1]
        cls = None
        added = False
        try:
            d = str(src.parent)
            if d not in sys.path:                     # for their sibling imports
                sys.path.insert(0, d)
                added = True
            name = "gameday_cb_%s_renderer_%d" % (league, int(mtime))
            spec = importlib.util.spec_from_file_location(name, src)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            cls = getattr(mod, "GameRenderer", None)
        except Exception as e:
            self._warn_once(("load", league, mtime), "Could not load %s's scoreboard drawing (%s); "
                            "using Game Day's own", PLUGIN_IDS[league], e)
        finally:
            if added:
                try:
                    sys.path.remove(str(src.parent))
                except ValueError:
                    pass
        self._renderer_cls[league] = (mtime, cls)
        return cls

    def render_card(self, league, game, width, height):
        """Their full-screen live card as an RGB image, or None."""
        cls = self._load_renderer(league)
        inst = self.plugin(league)
        if cls is None or inst is None:
            return None
        try:
            r = cls(width, height, getattr(inst, "config", {}) or {})
            img = r.render_game_card(game, "live")
            if img is None:
                return None
            img = img.convert("RGB")
            if img.size != (width, height):
                img = img.resize((width, height))
            return img
        except Exception as e:
            self._warn_once(("render", league), "%s's scoreboard drawing failed (%s); using Game Day's own",
                            PLUGIN_IDS[league], e)
            return None
