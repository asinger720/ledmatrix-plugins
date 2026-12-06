"""
Live game data for Game Day: ESPN box scores turned into ticker lines, plus a
fallback scoreboard reader for when ChuckBuilds' plugins aren't available.

Plain Python, no LEDMatrix imports, so it can be tested on recorded JSON.
A ticker item is a list of (text, role) pieces; the renderer colours roles:
  'fav' / 'opp'  team abbreviations     'name'  player names
  'num'          numbers                'lbl'   stat labels
"""

import re

ESPN = "https://site.api.espn.com/apis/site/v2/sports"
LEAGUE_PATH = {"nba": "basketball/nba", "mlb": "baseball/mlb", "nfl": "football/nfl"}
SUFFIXES = {"JR", "JR.", "SR", "SR.", "II", "III", "IV", "V"}


def last_name(athlete):
    """'Karl-Anthony Towns' -> 'TOWNS', 'Michael Pittman Jr.' -> 'PITTMAN'."""
    a = athlete or {}
    name = a.get("displayName") or a.get("fullName") or a.get("shortName") or ""
    parts = [p for p in re.split(r"\s+", name.strip()) if p]
    while len(parts) > 1 and parts[-1].upper() in SUFFIXES:
        parts.pop()
    return (parts[-1] if parts else "?").upper()


def _num(v, default=0.0):
    try:
        return float(str(v).replace("+", "").split("-")[0].split("/")[0])
    except (TypeError, ValueError):
        return default


def _team_abbr(entry):
    return ((entry or {}).get("team") or {}).get("abbreviation", "").upper()


def _order_teams(entries, favs):
    """Favourite team first."""
    return sorted(entries, key=lambda e: 0 if _team_abbr(e) in favs else 1)


def _groups(player_entry):
    """{'passing': (keys, athletes), ...} for one team's boxscore.players entry."""
    out = {}
    for i, g in enumerate(player_entry.get("statistics") or []):
        name = (g.get("name") or g.get("type") or str(i)).lower()
        keys = g.get("keys") or g.get("names") or g.get("labels") or []
        out[name] = (keys, g.get("athletes") or [])
    return out


def _stat(keys, stats, *wanted):
    for w in wanted:
        if w in keys:
            i = keys.index(w)
            if i < len(stats):
                return stats[i]
    return None


def _team_stats(summary):
    """{abbr: {stat name: displayValue}} from boxscore.teams (flattened groups)."""
    out = {}
    for t in (summary.get("boxscore") or {}).get("teams") or []:
        d = {}
        for s in t.get("statistics") or []:
            if "stats" in s:            # baseball groups: batting/pitching/fielding
                for x in s.get("stats") or []:
                    d.setdefault(x.get("name"), x.get("displayValue"))
            else:
                d[s.get("name")] = s.get("displayValue")
        out[_team_abbr(t)] = d
    return out


def _role(abbr, favs):
    return "fav" if abbr in favs else "opp"


# ------------------------------------------------------------------ NBA
def nba_items(summary, favs):
    items = []
    tstats = _team_stats(summary)
    for entry in _order_teams((summary.get("boxscore") or {}).get("players") or [], favs):
        abbr = _team_abbr(entry)
        role = _role(abbr, favs)
        keys, athletes = next(iter(_groups(entry).values()), ([], []))
        rows = []
        for a in athletes:
            st = a.get("stats") or []
            if not st or a.get("didNotPlay"):
                continue
            rows.append((a, _num(_stat(keys, st, "points", "PTS")),
                         _num(_stat(keys, st, "rebounds", "REB")),
                         _num(_stat(keys, st, "assists", "AST")),
                         _stat(keys, st, "threePointFieldGoalsMade-threePointFieldGoalsAttempted", "3PT")))
        rows.sort(key=lambda r: -r[1])
        for a, pts, reb, ast, three in rows[:3 if role == "fav" else 2]:
            it = [(abbr, role), (last_name(a.get("athlete")), "name"), ("%d" % pts, "num"), ("PTS", "lbl")]
            if reb >= 3:
                it += [("%d" % reb, "num"), ("REB", "lbl")]
            if ast >= 3:
                it += [("%d" % ast, "num"), ("AST", "lbl")]
            if three and _num(three) >= 2:
                it += [(three.split("-")[0], "num"), ("3PM", "lbl")]
            items.append(it)
        # best rebounder / passer if they weren't already shown
        shown = {id(r[0]) for r in rows[:3 if role == "fav" else 2]}
        for idx, lbl in ((2, "REB"), (3, "AST")):
            if not rows:
                break
            best = max(rows, key=lambda r: r[idx])
            if id(best[0]) not in shown and best[idx] >= 5:
                items.append([(abbr, role), (last_name(best[0].get("athlete")), "name"),
                              ("%d" % best[idx], "num"), (lbl, "lbl")])
                shown.add(id(best[0]))
        ts = tstats.get(abbr) or {}
        line = [(abbr, role)]
        for name, lbl, fmt in (("fieldGoalPct", "FG", "%"), ("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "3PT", ""),
                               ("totalRebounds", "REB", ""), ("assists", "AST", ""), ("turnovers", "TO", "")):
            v = ts.get(name)
            if v not in (None, ""):
                line += [(lbl, "lbl"), (str(v) + fmt, "num")]
        if len(line) > 1:
            items.append(line)
    return items


# ------------------------------------------------------------------ MLB
def _linescores(summary):
    """{abbr: (innings list, R, H, E)} from the summary header if present."""
    out = {}
    hdr = (summary.get("header") or {}).get("competitions") or []
    tstats = _team_stats(summary)
    for c in (hdr[0].get("competitors") if hdr else []) or []:
        abbr = _team_abbr(c)
        inn = [str(ls.get("displayValue", ls.get("value", ""))).split(".")[0]
               for ls in (c.get("linescores") or [])]
        ts = tstats.get(abbr) or {}
        r = c.get("score", "")
        h = c.get("hits", ts.get("hits", ""))
        e = c.get("errors", ts.get("errors", ""))
        out[abbr] = (inn, r, h, e)
    return out


def mlb_items(summary, favs):
    items = []
    lines = _linescores(summary)
    order = sorted(lines, key=lambda a: 0 if a in favs else 1)
    for abbr in order:
        inn, r, h, e = lines[abbr]
        it = [(abbr, _role(abbr, favs))]
        if inn:
            it.append((" ".join(inn), "num"))
        it += [("R", "lbl"), (str(r), "num"), ("H", "lbl"), (str(h), "num"), ("E", "lbl"), (str(e), "num")]
        items.append(it)
    for entry in _order_teams((summary.get("boxscore") or {}).get("players") or [], favs):
        abbr = _team_abbr(entry)
        role = _role(abbr, favs)
        groups = _groups(entry)
        keys, athletes = groups.get("batting", ([], []))
        for a in athletes:
            st = a.get("stats") or []
            if not st:
                continue
            hab = _stat(keys, st, "hits-atBats", "H-AB") or ""
            hits = _num(_stat(keys, st, "hits", "H"))
            hr = _num(_stat(keys, st, "homeRuns", "HR"))
            rbi = _num(_stat(keys, st, "RBIs", "RBI"))
            bb = _num(_stat(keys, st, "walks", "BB"))
            if role == "fav" and (hits or hr or rbi) or role == "opp" and (hr or rbi >= 2):
                it = [(abbr, role), (last_name(a.get("athlete")), "name"), (hab, "num")]
                if hr:
                    it += [("%d" % hr if hr > 1 else "", "num"), ("HR", "lbl")]
                if rbi:
                    it += [("%d" % rbi, "num"), ("RBI", "lbl")]
                if bb and role == "fav":
                    it += [("%d" % bb, "num"), ("BB", "lbl")]
                items.append([p for p in it if p[0] != ""])
        keys, athletes = groups.get("pitching", ([], []))
        pitchers = [a for a in athletes if a.get("stats")]
        if role == "opp" and len(pitchers) > 2:
            pitchers = [pitchers[0], pitchers[-1]]          # starter and current
        for a in pitchers:
            st = a["stats"]
            it = [(abbr, role), (last_name(a.get("athlete")), "name"),
                  (_stat(keys, st, "fullInnings.partInnings", "IP") or "0", "num"), ("IP", "lbl"),
                  (_stat(keys, st, "strikeouts", "K") or "0", "num"), ("K", "lbl"),
                  (_stat(keys, st, "earnedRuns", "ER") or "0", "num"), ("ER", "lbl")]
            pc = _stat(keys, st, "pitches", "PC")
            if pc:
                it += [(pc, "num"), ("P", "lbl")]
            items.append(it)
    return items


# ------------------------------------------------------------------ NFL
def nfl_items(summary, favs):
    items = []
    tstats = _team_stats(summary)
    for entry in _order_teams((summary.get("boxscore") or {}).get("players") or [], favs):
        abbr = _team_abbr(entry)
        role = _role(abbr, favs)
        groups = _groups(entry)
        keys, athletes = groups.get("passing", ([], []))
        for a in athletes[:1]:
            st = a.get("stats") or []
            ca = _stat(keys, st, "completions/passingAttempts", "C/ATT") or ""
            it = [(abbr, role), (last_name(a.get("athlete")), "name"), (ca, "num"),
                  (_stat(keys, st, "passingYards", "YDS") or "0", "num"), ("YDS", "lbl")]
            td, ints = _num(_stat(keys, st, "passingTouchdowns", "TD")), _num(_stat(keys, st, "interceptions", "INT"))
            if td:
                it += [("%d" % td, "num"), ("TD", "lbl")]
            if ints:
                it += [("%d" % ints, "num"), ("INT", "lbl")]
            items.append(it)
        keys, athletes = groups.get("rushing", ([], []))
        for a in athletes[:2 if role == "fav" else 1]:
            st = a.get("stats") or []
            car, yds = _stat(keys, st, "rushingAttempts", "CAR"), _stat(keys, st, "rushingYards", "YDS")
            if not car or _num(car) == 0:
                continue
            it = [(abbr, role), (last_name(a.get("athlete")), "name"), (car, "num"), ("CAR", "lbl"),
                  (yds or "0", "num"), ("YDS", "lbl")]
            td = _num(_stat(keys, st, "rushingTouchdowns", "TD"))
            if td:
                it += [("%d" % td, "num"), ("TD", "lbl")]
            items.append(it)
        keys, athletes = groups.get("receiving", ([], []))
        for a in athletes[:2 if role == "fav" else 1]:
            st = a.get("stats") or []
            rec, yds = _stat(keys, st, "receptions", "REC"), _stat(keys, st, "receivingYards", "YDS")
            if not rec or _num(rec) == 0:
                continue
            it = [(abbr, role), (last_name(a.get("athlete")), "name"), (rec, "num"), ("REC", "lbl"),
                  (yds or "0", "num"), ("YDS", "lbl")]
            td = _num(_stat(keys, st, "receivingTouchdowns", "TD"))
            if td:
                it += [("%d" % td, "num"), ("TD", "lbl")]
            items.append(it)
        ts = tstats.get(abbr) or {}
        line = [(abbr, role)]
        for name, lbl in (("totalYards", "YDS"), ("thirdDownEff", "3RD"), ("possessionTime", "TOP"),
                          ("turnovers", "TO"), ("totalPenaltiesYards", "PEN")):
            v = ts.get(name)
            if v not in (None, ""):
                line += [(lbl, "lbl"), (str(v), "num")]
        if len(line) > 1:
            items.append(line)
    return items


ITEM_BUILDERS = {"nba": nba_items, "mlb": mlb_items, "nfl": nfl_items}


def summary_url(league, event_id):
    return "%s/%s/summary?event=%s" % (ESPN, LEAGUE_PATH[league], event_id)


def scoreboard_url(league):
    return "%s/%s/scoreboard" % (ESPN, LEAGUE_PATH[league])


def games_from_scoreboard(data, league, favs, include_final=False, all_teams=False):
    """ChuckBuilds-style game dicts for favourite-team games (or every game
    with all_teams). Each dict gets 'fav': True when one of favs is playing."""
    games = []
    for ev in (data or {}).get("events") or []:
        comp = (ev.get("competitions") or [{}])[0]
        status = (ev.get("status") or comp.get("status") or {})
        state = (status.get("type") or {}).get("state", "")
        teams = {c.get("homeAway"): c for c in comp.get("competitors") or []}
        home, away = teams.get("home") or {}, teams.get("away") or {}
        ha, aa = _team_abbr(home), _team_abbr(away)
        is_fav = bool({ha, aa} & set(favs))
        if not (is_fav or all_teams):
            continue
        if state != "in" and not (include_final and state == "post"):
            continue
        sit = comp.get("situation") or {}
        games.append({
            "id": str(ev.get("id")), "league": league,
            "home_abbr": ha, "away_abbr": aa,
            "home_score": str(home.get("score", "0")), "away_score": str(away.get("score", "0")),
            "home_color": (home.get("team") or {}).get("color"),
            "away_color": (away.get("team") or {}).get("color"),
            "status_text": (status.get("type") or {}).get("shortDetail", ""),
            "period": status.get("period"), "clock": status.get("displayClock", ""),
            "down_distance_text": sit.get("shortDownDistanceText") or sit.get("downDistanceText", ""),
            "outs": sit.get("outs"), "is_live": state == "in", "is_final": state == "post",
            "fav": is_fav,
        })
    return games
