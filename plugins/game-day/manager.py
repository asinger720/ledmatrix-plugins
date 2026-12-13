"""
Game Day - LEDMatrix plugin.

For your teams' live NBA, MLB and NFL games (and, per league, optionally
every other live game, shown as a rotation of scores after yours): the score full screen (drawn by
ChuckBuilds' own scoreboard plugin when it's installed, so their logo and
layout updates carry over), then the score shrinks into a bar and the game's
stats scroll beside it, then back to the big score. A score change jumps
straight back to the big score. A second screen shows your Yahoo Fantasy
matchup (basketball by default): categories won and each category's totals,
or points and your players' points in a points league.

Data comes from ESPN's public scoreboard and box scores (no API key) and,
for fantasy, Yahoo's Fantasy Sports API after a one-time sign-in.
"""

import math
import os
import sys
import threading
import time
from pathlib import Path

from PIL import Image

from src.plugin_system.base_plugin import BasePlugin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pixfont  # noqa: E402
import stats  # noqa: E402
from bridge import ChuckBuildsBridge  # noqa: E402
from render import GameDayRenderer, ROLE_COLORS  # noqa: E402
from yahoo import YahooFantasy, auth_url  # noqa: E402

try:
    import requests
except ImportError:  # core ships requests
    requests = None

LEAGUES = ("nba", "mlb", "nfl")
T_TRANS = 0.6          # seconds for the shrink / grow animation


def _project_root():
    here = Path(__file__).resolve()
    for p in (here.parents[2], Path.cwd()):
        if (p / "config").is_dir() and (p / "src").is_dir():
            return p
    return Path.cwd()


class GameDayPlugin(BasePlugin):
    needs_high_fps = True

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.root = _project_root()
        self.bridge = ChuckBuildsBridge(plugin_manager)
        self._lock = threading.Lock()
        self.games = []                 # live (and just-finished) games, ChuckBuilds-style dicts
        self.items = {}                 # game id -> ticker items
        self._stats_at = {}             # game id -> last box-score fetch
        self._finals = {}               # game id -> (game dict, time it went final)
        self._scores = {}               # game id -> last seen score, to spot scoring
        self._clocks = {}               # game id -> clock seen at the last polls, for ticking
        self._cards = {}                # game id -> (key, image)
        self._poll_at = 0.0
        self._renderer = None
        self._rsize = None
        self._focus = 0
        self._cycle_t0 = None
        self._last_frame = 0.0
        self._fantasy = None
        self._fantasy_at = 0.0
        self._fantasy_t0 = None
        self._tick_off = {}             # game id -> where its ticker left off (px)
        self._load_config(config)

    # ------------------------------------------------------------ config
    def _load_config(self, config):
        self.display_duration = float(config.get("display_duration", 60))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        self.teams = {
            "nba": [t.upper() for t in config.get("nba_teams", ["NY"]) if t],
            "mlb": [t.upper() for t in config.get("mlb_teams", ["NYY"]) if t],
            "nfl": [t.upper() for t in config.get("nfl_teams", ["NYJ", "NYG"]) if t],
        }
        # leagues where every game is shown, not just your teams'
        self.all_games = {lg: bool(config.get("%s_all_games" % lg, False)) for lg in LEAGUES}
        self.other_seconds = max(2.0, float(config.get("other_games_seconds", 6)))
        self.other_stats = bool(config.get("other_games_stats", False))
        self.others_with_favs = bool(config.get("other_games_during_favorites", False))
        self.others_take_over = bool(config.get("other_games_take_over", False))
        self.score_seconds = float(config.get("score_seconds", 8))
        self.stats_max_seconds = float(config.get("stats_max_seconds", 30))
        self.scroll_speed = float(config.get("scroll_speed", 36))
        self.stats_refresh = max(15.0, float(config.get("stats_refresh_seconds", 30)))
        self.final_minutes = float(config.get("show_final_minutes", 10))
        self.live_poll = max(3.0, float(config.get("live_poll_seconds", 5)))
        self.tick_clock = bool(config.get("tick_clock", True))
        self.use_cb = bool(config.get("use_chuckbuilds_scoreboard", True))
        self.fantasy_enabled = bool(config.get("fantasy_enabled", False))
        self.fantasy_refresh = max(60.0, float(config.get("fantasy_refresh_seconds", 120)))
        token_path = self.root / "config" / "game-day-yahoo-token.json"
        sport = str(config.get("fantasy_sport", "nba")).lower()
        self.fantasy_sport = sport if sport in ("nba", "nfl") else "nba"
        self.yahoo = YahooFantasy(config.get("yahoo_client_id", ""), config.get("yahoo_client_secret", ""),
                                  token_path, config.get("yahoo_league_id", ""), self.fantasy_sport)
        self._yahoo_code = str(config.get("yahoo_auth_code", "") or "").strip()
        if self.fantasy_enabled and self.yahoo.configured and not self.yahoo.signed_in and not self._yahoo_code:
            self.logger.warning("Game Day: sign in to Yahoo by opening %s and pasting the code into "
                                "Game Day's yahoo_auth_code setting", auth_url(self.yahoo.client_id))
        self._fantasy_at = 0.0
        self._poll_at = 0.0

    def on_config_change(self, new_config):
        super().on_config_change(new_config)
        self._load_config(self.config)

    def get_display_duration(self):
        return self.display_duration

    def get_update_interval(self):
        return 1.0

    # ------------------------------------------------------------ data
    def _fetch_json(self, url):
        r = requests.get(url, timeout=12, headers={"User-Agent": "LEDMatrix-GameDay"})
        r.raise_for_status()
        return r.json()

    def _poll_games(self, now):
        found = []
        for lg in LEAGUES:
            favs = self.teams[lg]
            every = self.all_games[lg]
            if not favs and not every:
                continue
            cb = self.bridge.live_games(lg, favs, all_teams=every) if self.use_cb else None
            try:
                espn = stats.games_from_scoreboard(self._fetch_json(stats.scoreboard_url(lg)), lg, favs,
                                                   include_final=True, all_teams=every)
            except Exception as e:
                self.logger.debug("ESPN %s scoreboard failed: %s", lg, e)
                espn = []
            by_id = {g["id"]: g for g in espn}
            for g in cb or []:
                gid = str(g.get("id", ""))
                merged = dict(by_id.get(gid, {}))
                merged.update({k: v for k, v in g.items() if v not in (None, "")})
                merged["id"], merged["league"], merged["is_live"] = gid, lg, True
                merged["fav"] = bool({str(merged.get("home_abbr", "")).upper(),
                                      str(merged.get("away_abbr", "")).upper()} & set(favs))
                by_id[gid] = merged
            for gid, g in by_id.items():
                if g.get("is_final"):
                    if gid in self._finals or any(x.get("id") == gid for x in self.games):
                        self._finals.setdefault(gid, (g, now))
                        self._finals[gid] = (g, self._finals[gid][1])
                    continue
                found.append(g)
        for gid, (g, t_end) in list(self._finals.items()):
            if now - t_end > self.final_minutes * 60:
                del self._finals[gid]
            elif not any(x.get("id") == gid for x in found):
                g = dict(g)
                g["status_text"] = "FINAL"
                found.append(g)
        # your teams first, then everyone else in league order (ESPN lists by start time)
        found.sort(key=lambda g: (0 if g.get("fav") else 1, LEAGUES.index(g.get("league", "nba"))))
        keep = {g.get("id") for g in found} | set(self._finals)
        for cache in (self._cards, self._scores, self._tick_off, self._stats_at, self.items):
            for gid in [k for k in cache if k not in keep]:
                cache.pop(gid, None)
        for g in found:
            self._track_clock(g, now)
        for gid in [k for k in self._clocks if k not in keep]:
            self._clocks.pop(gid, None)
        with self._lock:
            self.games = found

    # ------------------------------------------------------ live clock
    @staticmethod
    def _clock_secs(text):
        """'4:12' -> 252.0, '45.3' -> 45.3, anything else -> None."""
        t = str(text or "").strip()
        try:
            if ":" in t:
                m, sec = t.split(":", 1)
                return int(m) * 60 + float(sec)
            return float(t) if t else None
        except ValueError:
            return None

    def _track_clock(self, g, now):
        """Remember the clock ESPN reported; it's running if it moved since the last poll."""
        gid = g.get("id")
        secs = self._clock_secs(g.get("clock"))
        if not gid or secs is None or g.get("league") == "mlb":
            self._clocks.pop(gid, None)
            return
        prev = self._clocks.get(gid)
        status = str(g.get("status_text") or "").lower()
        paused = any(w in status for w in ("half", "end of", "end ", "delay", "final"))
        same_period = prev is not None and prev["period"] == g.get("period")
        running = (same_period and secs < prev["raw"] - 0.05 and secs > 0 and not paused
                   and g.get("is_live"))
        shown, at = secs, now
        if same_period and prev["raw"] == secs:
            shown, at = prev["secs"], prev["at"]     # unchanged: keep the time it was first seen
        elif running and prev["running"]:
            # ESPN trails what we've been ticking: carry on from the shown clock
            # rather than jumping it back up by a second or two
            cur = prev["secs"] - (now - prev["at"])
            if 0 < secs - cur < 2.5:
                shown = cur
        self._clocks[gid] = {"secs": shown, "raw": secs, "at": at, "running": running,
                             "period": g.get("period"), "text": g.get("clock")}

    def _ticked(self, g):
        """The game with its clock counted down from the last poll, while it's running."""
        c = self._clocks.get(g.get("id")) if self.tick_clock else None
        if not c or not c["running"]:
            return g
        el = time.time() - c["at"]
        if el <= 0 or el > self.live_poll * 3 + 5:      # stale data: don't run away
            return g
        left = max(0.0, c["secs"] - el)
        if g.get("league") == "nba" and left < 60:
            txt = "%.1f" % (int(left * 10) / 10.0)
        else:
            up = int(math.ceil(left - 1e-6))
            txt = "%d:%02d" % (up // 60, up % 60)
        if txt == c["text"]:
            return g
        g = dict(g)
        old = str(c["text"] or "")
        g["clock"] = txt
        if old and old in str(g.get("status_text") or ""):
            g["status_text"] = str(g["status_text"]).replace(old, txt, 1)
        return g

    def _poll_stats(self, now):
        for g in list(self.games):
            gid = g.get("id")
            if not gid or now - self._stats_at.get(gid, 0) < self.stats_refresh:
                continue
            if not g.get("fav") and not self.other_stats:
                continue                     # other teams' games show the score only
            self._stats_at[gid] = now
            try:
                summary = self._fetch_json(stats.summary_url(g["league"], gid))
                items = stats.ITEM_BUILDERS[g["league"]](summary, self.teams[g["league"]])
                with self._lock:
                    self.items[gid] = items
            except Exception as e:
                self.logger.debug("ESPN box score for %s failed: %s", gid, e)

    def _poll_fantasy(self, now):
        if not (self.fantasy_enabled and self.yahoo.configured):
            return
        if self._yahoo_code and not self.yahoo.signed_in or \
                self._yahoo_code and self._yahoo_code != self.yahoo.tok.get("used_code"):
            try:
                if self.yahoo.exchange_code(requests, self._yahoo_code):
                    self.logger.info("Game Day: signed in to Yahoo Fantasy")
                    self._fantasy_at = 0.0
            except Exception as e:
                self.yahoo.last_error = "SIGN-IN CODE DIDN'T WORK"
                self.logger.error("Game Day: Yahoo sign-in failed: %s (codes expire after a few "
                                  "minutes; get a fresh one from %s)", e, auth_url(self.yahoo.client_id))
                self._yahoo_code = ""
        if not self.yahoo.signed_in:
            return
        live = any(g.get("league") == self.fantasy_sport and g.get("fav") for g in self.games)
        every = 60.0 if live else self.fantasy_refresh
        if now - self._fantasy_at < every:
            return
        self._fantasy_at = now
        try:
            data = self.yahoo.matchup(requests)
            with self._lock:
                self._fantasy = data
            self.yahoo.last_error = None
        except Exception as e:
            self.yahoo.last_error = str(e)[:60].upper()
            self.logger.warning("Game Day: Yahoo fantasy update failed: %s", e)

    def update(self):
        """Kick off the ESPN/Yahoo checks in the background so a slow request
        never freezes the live clock on the panel."""
        if requests is None:
            return
        w = getattr(self, "_worker", None)
        if w is not None and w.is_alive():
            return
        self._worker = threading.Thread(target=self._update_work, name="game-day-fetch", daemon=True)
        self._worker.start()

    def _update_work(self):
        now = time.time()
        try:
            fav_live = any(g.get("fav") and g.get("is_live") for g in self.games)
            interval = self.live_poll if fav_live else (20.0 if self.games else 90.0)
            if now - self._poll_at >= interval:
                self._poll_at = now
                self._poll_games(now)
            self._poll_stats(now)
            self._poll_fantasy(now)
        except Exception:
            self.logger.exception("Game Day update failed")

    # ------------------------------------------------------- live hooks
    def has_live_content(self):
        """Take over the display for your teams' live games (and, if allowed,
        for any live game in a league set to show every game)."""
        return any(g.get("is_live") and not g.get("is_final") and (g.get("fav") or self.others_take_over)
                   for g in self.games)

    def get_live_modes(self):
        return ["game-day"]

    # ------------------------------------------------------------ drawing
    def _r(self):
        size = (self.display_manager.width, self.display_manager.height)
        if self._renderer is None or self._rsize != size:
            self._renderer = GameDayRenderer(size[0], size[1], self.root)
            self._rsize = size
            self._cards.clear()
        return self._renderer

    def _card(self, game):
        """Full-screen score image, cached until the score/clock changes."""
        r = self._r()
        key = (game.get("home_score"), game.get("away_score"), game.get("status_text"),
               game.get("clock"), game.get("down_distance_text"), game.get("outs"))
        cached = self._cards.get(game.get("id"))
        if cached and cached[0] == key:
            return cached[1]
        img = None
        if self.use_cb and game.get("status_text") != "FINAL":
            img = self.bridge.render_card(game["league"], game, r.w, r.h)
        if img is None:
            img = r.fallback_card(game)
        self._cards[game.get("id")] = (key, img)
        return img

    def _show(self, img):
        self.display_manager.image = img
        self.display_manager.update_display()

    def display(self, display_mode=None, force_clear=False):
        if display_mode == "game-day-fantasy":
            return self._display_fantasy(force_clear)
        with self._lock:
            games = [self._ticked(g) for g in self.games]
        if not self.others_with_favs and any(g.get("fav") and not g.get("is_final")
                                             and g.get("status_text") != "FINAL" for g in games):
            games = [g for g in games if g.get("fav")]      # your teams have the floor while live
        if not games:
            return False
        now = time.monotonic()
        if not force_clear and now - self._last_frame < 1.0 / self.fps:
            return True
        self._last_frame = now
        try:
            # someone scored? jump to that game's big score
            any_fav = any(g.get("fav") for g in games)
            for i, g in enumerate(games):
                sc = (g.get("home_score"), g.get("away_score"))
                if g.get("id") in self._scores and self._scores[g["id"]] != sc:
                    # only your teams' scoring interrupts (or anyone's, when none of yours play)
                    if g.get("fav") or not any_fav:
                        self._focus, self._cycle_t0 = i, now
                self._scores[g.get("id")] = sc
            if self._cycle_t0 is None or force_clear:
                self._cycle_t0 = now
            self._focus %= len(games)
            game = games[self._focus]
            if not game.get("fav") and not self.other_stats:
                # other teams' games: the big score for a few seconds, then the next game
                if now - self._cycle_t0 >= self.other_seconds:
                    self._focus = (self._focus + 1) % len(games)
                    self._cycle_t0 = now
                    game = games[self._focus]
                self._show(self._card(game))
                return True
            items = self.items.get(game.get("id"), [])
            t = now - self._cycle_t0
            r = self._r()
            full = self._card(game)
            favs = self.teams[game["league"]]
            stats_t = max(0.0, t - self.score_seconds - T_TRANS)
            base = self._tick_off.get(game.get("id"), 0.0)
            stats_img, period = r.stats_frame(game, items, favs, base + stats_t * self.scroll_speed)
            stats_len = min(self.stats_max_seconds, period / max(1.0, self.scroll_speed))
            if t < self.score_seconds:
                img = full
            elif t < self.score_seconds + T_TRANS:
                img = r.transition(full, stats_img, (t - self.score_seconds) / T_TRANS)
            elif t < self.score_seconds + T_TRANS + stats_len:
                img = stats_img
            elif t < self.score_seconds + 2 * T_TRANS + stats_len:
                q = 1 - (t - self.score_seconds - T_TRANS - stats_len) / T_TRANS
                img = r.transition(full, stats_img, q)
            else:
                # carry on from here next time, so long stat lists all get shown
                self._tick_off[game.get("id")] = (base + stats_len * self.scroll_speed) % max(1, period)
                self._focus = (self._focus + 1) % len(games)      # next game, if several
                self._cycle_t0 = now
                img = self._card(games[self._focus])
            self._show(img)
        except Exception:
            self.logger.exception("Game Day render failed")
        return True

    # ------------------------------------------------------------ fantasy
    def _fantasy_items(self, data):
        if data.get("mode") == "categories":
            role = {"W": "win", "L": "loss", "T": "tie"}
            return [[(name, "name"), (str(mine), role[res]), ("-", "lbl"), (str(theirs), "opp")]
                    for name, mine, theirs, res in data.get("cats") or []]
        items = []
        mine = sorted(data.get("my_players") or [], key=lambda p: -(p["points"] or 0))
        for p in mine:
            items.append([(p["name"], "name"), (p["pos"], "lbl"), ("%.1f" % (p["points"] or 0), "num")])
        opp = sorted(data.get("opp_players") or [], key=lambda p: -(p["points"] or 0))[:3]
        for p in opp:
            items.append([("OPP", "opp"), (p["name"], "name"), (p["pos"], "lbl"),
                          ("%.1f" % (p["points"] or 0), "num")])
        return items

    def _fantasy_full(self, data):
        r = self._r()
        img = Image.new("RGB", (r.dw, r.dh))
        me, opp = data["me"], data["opp"]
        cats = data.get("mode") == "categories"
        if cats:
            w, l, t = data.get("record") or (0, 0, 0)
            mp, op = float(w), float(l)
        else:
            mp, op = me.get("points") or 0.0, opp.get("points") or 0.0
        lead = (80, 230, 110) if mp >= op else (255, 90, 80)
        half = r.dw // 2
        for i, (team, pts, col) in enumerate(((me, mp, lead), (opp, op, (200, 200, 210)))):
            x0 = 0 if i == 0 else half
            name = "".join(ch for ch in team["name"].upper() if ch in pixfont.FONT)[:max(4, half // 4 - 1)]
            pixfont.draw(img, name, x0 + (half - pixfont.width(name)) // 2, 1,
                         ROLE_COLORS["fav"] if i == 0 else ROLE_COLORS["opp"])
            s = "%d" % pts if cats else "%.1f" % pts
            sc = 2 if pixfont.width(s, 2) <= half - 2 else 1
            pixfont.draw(img, s, x0 + (half - pixfont.width(s, sc)) // 2, 9, col, sc)
            proj = None if cats else team.get("projected")
            if cats and i == 0 and t:
                tt = "%d TIED" % t
                pixfont.draw(img, tt, (r.dw - pixfont.width(tt)) // 2, 21, (150, 150, 160))
            if proj is not None:
                p = "PROJ %.0f" % proj
                pixfont.draw(img, p, x0 + (half - pixfont.width(p)) // 2, 21, (130, 130, 145))
        wp = me.get("win_probability")
        if wp is not None:
            filled = int(round((r.dw - 2) * max(0.0, min(1.0, wp))))
            for x in range(1, r.dw - 1):
                img.putpixel((x, r.dh - 2), (60, 200, 90) if x - 1 < filled else (110, 40, 40))
        if data.get("week") and r.dw >= 100 and not cats:
            wk = "WK %d" % data["week"]
            pixfont.draw(img, wk, (r.dw - pixfont.width(wk)) // 2, 9 if r.dw < 100 else 13, (90, 90, 105))
        return r._up(img)

    def _fantasy_bar_game(self, data):
        """Dress the matchup up as a 'game' so the shared bar/ticker code draws it."""
        me, opp = data["me"], data["opp"]
        if data.get("mode") == "categories":
            w, l, t = data.get("record") or (0, 0, 0)
            a, b = w, l
        else:
            a, b = me.get("points") or 0, opp.get("points") or 0
        return {"league": "fantasy", "home_abbr": "", "away_abbr": "",
                "away_score": "%.0f" % a, "home_score": "%.0f" % b,
                "status_text": "WK %s" % (data.get("week") or "")}

    def _display_fantasy(self, force_clear):
        if not (self.fantasy_enabled and self.yahoo.configured):
            return False
        now = time.monotonic()
        if not force_clear and now - self._last_frame < 1.0 / self.fps:
            return True
        self._last_frame = now
        r = self._r()
        with self._lock:
            data = self._fantasy
        try:
            if not self.yahoo.signed_in or data is None:
                msg = self.yahoo.last_error or ("YAHOO SIGN-IN NEEDED - SEE GAME DAY SETTINGS"
                                                if not self.yahoo.signed_in else "LOADING FANTASY")
                if self._fantasy_t0 is None or force_clear:
                    self._fantasy_t0 = now
                img = Image.new("RGB", (r.dw, r.dh))
                pixfont.draw(img, "FANTASY", (r.dw - pixfont.width("FANTASY")) // 2, 2, ROLE_COLORS["fav"])
                sc = 2 if r.dh >= 24 else 1
                mw = pixfont.width(msg, sc)
                off = int((now - self._fantasy_t0) * self.scroll_speed) % (mw + r.dw)
                pixfont.draw(img, msg, r.dw - off, r.dh - 5 * sc - 4, (245, 245, 245), sc)
                self._show(r._up(img))
                return True
            if self._fantasy_t0 is None or force_clear:
                self._fantasy_t0 = now
            t = now - self._fantasy_t0
            full = self._fantasy_full(data)
            items = self._fantasy_items(data)
            game = self._fantasy_bar_game(data)
            stats_img, period = self._fantasy_stats_frame(r, game, items, max(0.0, t - self.score_seconds - T_TRANS) * self.scroll_speed)
            stats_len = min(self.stats_max_seconds, period / max(1.0, self.scroll_speed))
            if t < self.score_seconds:
                img = full
            elif t < self.score_seconds + T_TRANS:
                img = r.transition(full, stats_img, (t - self.score_seconds) / T_TRANS)
            elif t < self.score_seconds + T_TRANS + stats_len:
                img = stats_img
            elif t < self.score_seconds + 2 * T_TRANS + stats_len:
                img = r.transition(full, stats_img, 1 - (t - self.score_seconds - T_TRANS - stats_len) / T_TRANS)
            else:
                self._fantasy_t0 = now
                img = full
            self._show(img)
        except Exception:
            self.logger.exception("Game Day fantasy render failed")
        return True

    def _fantasy_stats_frame(self, r, game, items, offset):
        """Bar with ME / OPP scores instead of logos, plus the player ticker."""
        img = Image.new("RGB", (r.dw, r.dh))
        bar = Image.new("RGB", (r.bar_w, r.bar_h))
        me, opp = int(float(game["away_score"])), int(float(game["home_score"]))
        lead = (80, 230, 110) if me >= opp else (255, 90, 80)
        if r.side_bar:
            pixfont.draw(bar, "ME", 1, 4, ROLE_COLORS["fav"])
            pixfont.draw(bar, str(me), 12, 1, lead, 2)
            pixfont.draw(bar, "OP", 1, 17, ROLE_COLORS["opp"])
            pixfont.draw(bar, str(opp), 12, 14, (220, 220, 230), 2)
            st = game["status_text"]
            pixfont.draw(bar, st, (r.bar_w - pixfont.width(st)) // 2, 27, (255, 220, 60))
        else:
            txt = "ME %d  OPP %d" % (me, opp)
            pixfont.draw(bar, txt, 1, 3, lead)
        img.paste(bar, (0, 0))
        x0, y0, _, _ = r.ticker_rect()
        tick, period = r.ticker(items, offset)
        img.paste(tick, (x0, y0))
        return r._up(img), period
