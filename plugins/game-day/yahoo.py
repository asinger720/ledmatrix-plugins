"""
Yahoo Fantasy Football for Game Day.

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

    def __init__(self, client_id, client_secret, token_path, league_id=""):
        self.client_id = (client_id or "").strip()
        self.client_secret = (client_secret or "").strip()
        self.token_path = Path(token_path)
        self.league_id = str(league_id or "").strip()
        self.tok = self._load()
        self.team_key = None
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
        j = self.get(requests, "users;use_login=1/games;game_keys=nfl/teams")
        keys = [k for k in find(j, "team_key") if isinstance(k, str)]
        if self.league_id:
            keys = [k for k in keys if (".l.%s.t." % self.league_id) in k] or keys
        if not keys:
            raise RuntimeError("No Yahoo NFL fantasy team found for this account")
        self.team_key = keys[-1]          # newest season is listed last
        return self.team_key

    def matchup(self, requests):
        """{'me','opp' (team dicts),'week','my_players','opp_players'}."""
        tk = self._my_team_key(requests)
        league_key = tk.rsplit(".t.", 1)[0]
        sb = self.get(requests, "league/%s/scoreboard" % league_key)
        matchups, week = parse_matchups(sb)
        mine = None
        for a, b in matchups:
            if a["team_key"] == tk:
                mine = (a, b)
            elif b["team_key"] == tk:
                mine = (b, a)
        if mine is None:
            raise RuntimeError("Couldn't find your matchup this week (bye week?)")
        me, opp = mine
        wk = ";week=%d" % week if week else ""
        out = {"me": me, "opp": opp, "week": week, "my_players": [], "opp_players": []}
        for who, team in (("my_players", me), ("opp_players", opp)):
            try:
                ro = self.get(requests, "team/%s/roster%s/players/stats;type=week%s" % (team["team_key"], wk, wk))
                out[who] = [p for p in parse_roster(ro) if p["slot"] not in ("BN", "IR", "IR+")]
            except Exception as e:
                log.debug("Yahoo roster for %s failed: %s", team["team_key"], e)
        return out
