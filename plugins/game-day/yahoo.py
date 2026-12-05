"""
Yahoo Fantasy (basketball by default, football optional) for Game Day.

Handles both head-to-head category leagues (the usual for basketball: the
screen shows categories won, and each category's totals) and points leagues
(team points, projections and each starter's points).

Sign-in is Yahoo's OAuth 2 "out of band" flow, done once:
  1. Create an app at https://developer.yahoo.com/apps/ with Fantasy Sports
     (Read) permission and redirect URI "oob"; copy its Client ID and Secret.
  2. Open the sign-in link (auth_url below, also in the README and the logs),
     approve, and copy the code Yahoo shows.
  3. Paste the code into Game Day's settings (or run yahoo_setup.py on the Pi).
Game Day swaps the code for a refresh token, stores it in LEDMatrix's config
folder (it survives plugin updates) and renews access on its own after that.

Yahoo's JSON nests lists of one-key dicts; flatten() and find() smooth it out.
"""

import base64
import json
import logging
import os
import time
from pathlib import Path

AUTH_BASE = "https://api.login.yahoo.com/oauth2/request_auth"
TOKEN_URL = "https://api.login.yahoo.com/oauth2/get_token"
API = "https://fantasysports.yahooapis.com/fantasy/v2"

log = logging.getLogger("game-day.yahoo")


def auth_url(client_id):
    return "%s?client_id=%s&redirect_uri=oob&response_type=code&language=en-us" % (AUTH_BASE, client_id)


# ------------------------------------------------------------ JSON helpers
def flatten(x):
    """Merge Yahoo's lists of one-key dicts (and nested lists) into one dict."""
    out = {}
    if isinstance(x, list):
        for part in x:
            if isinstance(part, (list, dict)):
                for k, v in flatten(part).items():
                    out.setdefault(k, v)
    elif isinstance(x, dict):
        for k, v in x.items():
            out[k] = v
    return out


def find(x, key):
    """Every value stored under `key` anywhere in x (depth-first)."""
    found = []
    if isinstance(x, dict):
        for k, v in x.items():
            if k == key:
                found.append(v)
            found.extend(find(v, key))
    elif isinstance(x, list):
        for v in x:
            found.extend(find(v, key))
    return found


def _total(v):
    if isinstance(v, dict):
        v = v.get("total", v.get("value"))
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_team(team_value):
    t = flatten(team_value)
    name = t.get("name") or ""
    return {
        "team_key": t.get("team_key", ""),
        "name": str(name),
        "points": _total(t.get("team_points")),
        "projected": _total(t.get("team_projected_points")),
        "win_probability": _total(t.get("win_probability")),
    }


def parse_matchups(scoreboard_json):
    """[(team_a, team_b), ...] for the current week."""
    matchups = []
    for m in find(scoreboard_json, "matchup"):
        teams = [parse_team(t) for t in find(m, "team") if isinstance(t, list)]
        if len(teams) >= 2:
            matchups.append((teams[0], teams[1]))
    weeks = [w for w in find(scoreboard_json, "week") if isinstance(w, (str, int))]
    week = None
    for w in weeks:
        try:
            week = int(w)
            break
        except (TypeError, ValueError):
            pass
    return matchups, week


def parse_roster(roster_json):
    """[{'name','pos','slot','points'}] for every player on a weekly roster."""
    players = []
    for p in find(roster_json, "player"):
        if not isinstance(p, list):
            continue
        d = flatten(p)
        nm = d.get("name") or {}
        if isinstance(nm, dict):
            first, last = nm.get("first", ""), nm.get("last", "") or nm.get("full", "")
            name = ("%s.%s" % (first[:1], last)).upper() if first and last else str(nm.get("full", "")).upper()
        else:
            name = str(nm).upper()
        slot = flatten(d.get("selected_position")).get("position", "")
        players.append({"name": name, "pos": str(d.get("display_position", "")),
                        "slot": str(slot), "points": _total(d.get("player_points"))})
    return players


# ------------------------------------------------------------ client
class YahooFantasy:

    def __init__(self, client_id, client_secret, token_path, league_id="", game_code="nba"):
        self.client_id = (client_id or "").strip()
        self.client_secret = (client_secret or "").strip()
        self.token_path = Path(token_path)
        self.league_id = str(league_id or "").strip()
        self.tok = self._load()
        self.game_code = (game_code or "nba").strip().lower()
        self.team_key = None
        self.settings = None
        self.last_error = None

    # --- token storage
    def _load(self):
        try:
            return json.loads(self.token_path.read_text())
        except Exception:
            return {}

    def _save(self):
        try:
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.token_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.tok))
            os.chmod(tmp, 0o600)
            tmp.replace(self.token_path)
        except Exception as e:
            log.error("Could not save the Yahoo token to %s: %s", self.token_path, e)

    @property
    def configured(self):
        return bool(self.client_id and self.client_secret)

    @property
    def signed_in(self):
        return bool(self.tok.get("refresh_token"))

    def _basic(self):
        raw = ("%s:%s" % (self.client_id, self.client_secret)).encode()
        return "Basic " + base64.b64encode(raw).decode()

    def _token_request(self, requests, data):
        r = requests.post(TOKEN_URL, data=data, timeout=15,
                          headers={"Authorization": self._basic(),
                                   "Content-Type": "application/x-www-form-urlencoded"})
        if r.status_code != 200:
            raise RuntimeError("Yahoo sign-in failed (%s): %s" % (r.status_code, r.text[:200]))
        j = r.json()
        self.tok["access_token"] = j["access_token"]
        self.tok["expires_at"] = time.time() + float(j.get("expires_in", 3600)) - 120
        if j.get("refresh_token"):
            self.tok["refresh_token"] = j["refresh_token"]
        self._save()

    def exchange_code(self, requests, code):
        """Swap the one-time code from the sign-in page for tokens."""
        code = (code or "").strip()
        if not code or code == self.tok.get("used_code"):
            return False
        self._token_request(requests, {"grant_type": "authorization_code", "code": code,
                                       "redirect_uri": "oob"})
        self.tok["used_code"] = code
        self._save()
        return True

    def _access(self, requests):
        if not self.signed_in:
            raise RuntimeError("Yahoo isn't signed in yet")
        if not self.tok.get("access_token") or time.time() >= self.tok.get("expires_at", 0):
            self._token_request(requests, {"grant_type": "refresh_token", "redirect_uri": "oob",
                                           "refresh_token": self.tok["refresh_token"]})
        return self.tok["access_token"]

    def get(self, requests, path):
        url = "%s/%s%sformat=json" % (API, path, "&" if "?" in path else "?")
        for attempt in (0, 1):
            r = requests.get(url, timeout=15, headers={"Authorization": "Bearer " + self._access(requests)})
            if r.status_code == 401 and attempt == 0:
                self.tok["expires_at"] = 0               # token expired early: renew and retry
                continue
            if r.status_code != 200:
                raise RuntimeError("Yahoo API %s for %s" % (r.status_code, path))
            return r.json()

    # --- the data Game Day shows
    def _my_team_key(self, requests):
        if self.team_key:
            return self.team_key
        j = self.get(requests, "users;use_login=1/games;game_keys=%s/teams" % self.game_code)
        keys = [k for k in find(j, "team_key") if isinstance(k, str)]
        if self.league_id:
            keys = [k for k in keys if (".l.%s.t." % self.league_id) in k] or keys
        if not keys:
            raise RuntimeError("No Yahoo %s fantasy team found for this account" % self.game_code.upper())
        self.team_key = keys[-1]          # newest season is listed last
        return self.team_key

    def _league_settings(self, requests, league_key):
        """Scoring type and the stat categories, fetched once."""
        if self.settings and self.settings.get("league_key") == league_key:
            return self.settings
        j = self.get(requests, "league/%s/settings" % league_key)
        scoring = next((v for v in find(j, "scoring_type") if isinstance(v, str)), "head")
        cats = []
        for st in find(j, "stat"):
            if isinstance(st, dict) and st.get("display_name") and str(st.get("stat_id", "")):
                if str(st.get("is_only_display_stat", "0")) == "1":
                    continue
                if any(c["id"] == str(st["stat_id"]) for c in cats):
                    continue
                cats.append({"id": str(st["stat_id"]), "name": str(st["display_name"]).upper(),
                             "low_wins": str(st.get("sort_order", "1")) == "0"})
        self.settings = {"league_key": league_key, "scoring": scoring, "cats": cats}
        return self.settings

    def matchup(self, requests):
        """Your current matchup.

        Always: 'me', 'opp' (team dicts), 'week', 'mode' ('categories' or 'points').
        Categories: 'record' (wins, losses, ties) and 'cats' [(name, mine, theirs, 'W'/'L'/'T')].
        Points: 'my_players' and 'opp_players' with each starter's points.
        """
        tk = self._my_team_key(requests)
        league_key = tk.rsplit(".t.", 1)[0]
        settings = self._league_settings(requests, league_key)
        sb = self.get(requests, "league/%s/scoreboard" % league_key)
        matchups, week = parse_matchups(sb)
        mine = None
        for m in find(sb, "matchup"):
            teams = [parse_team(t) for t in find(m, "team") if isinstance(t, list)]
            raw = [flatten(t) for t in find(m, "team") if isinstance(t, list)]
            if len(teams) >= 2 and tk in (teams[0]["team_key"], teams[1]["team_key"]):
                i = 0 if teams[0]["team_key"] == tk else 1
                mine = (teams[i], teams[1 - i], raw[i], raw[1 - i], m)
                break
        if mine is None:
            raise RuntimeError("Couldn't find your matchup this week")
        me, opp, me_raw, opp_raw, m = mine
        out = {"me": me, "opp": opp, "week": week,
               "mode": "points" if "point" in settings["scoring"] else "categories"}
        if out["mode"] == "categories":
            def vals(raw):
                d = {}
                for st in find(raw.get("team_stats"), "stat"):
                    if isinstance(st, dict) and "stat_id" in st:
                        d[str(st["stat_id"])] = str(st.get("value", ""))
                return d
            mv, ov = vals(me_raw), vals(opp_raw)
            winners = {}
            for w in find(m, "stat_winner"):
                if isinstance(w, dict):
                    winners[str(w.get("stat_id"))] = "T" if str(w.get("is_tied", "0")) == "1" \
                        else ("W" if w.get("winner_team_key") == tk else "L")
            cats, rec = [], [0, 0, 0]
            for c in settings["cats"]:
                if c["id"] not in mv and c["id"] not in ov:
                    continue
                res = winners.get(c["id"])
                if res is None:                         # work it out if Yahoo didn't say
                    a, b = _total(mv.get(c["id"])), _total(ov.get(c["id"]))
                    if a is None or b is None or a == b:
                        res = "T"
                    else:
                        res = "W" if (a < b if c["low_wins"] else a > b) else "L"
                rec["WLT".index(res)] += 1
                cats.append((c["name"], mv.get(c["id"], "-"), ov.get(c["id"], "-"), res))
            out["cats"], out["record"] = cats, tuple(rec)
            return out
        wk = ";week=%d" % week if week else ""
        out["my_players"], out["opp_players"] = [], []
        for who, team in (("my_players", me), ("opp_players", opp)):
            try:
                ro = self.get(requests, "team/%s/roster%s/players/stats;type=week%s" % (team["team_key"], wk, wk))
                out[who] = [p for p in parse_roster(ro) if p["slot"] not in ("BN", "IL", "IL+", "IR", "IR+")]
            except Exception as e:
                log.debug("Yahoo roster for %s failed: %s", team["team_key"], e)
        return out
