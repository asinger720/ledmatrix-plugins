# Game Day

When one of your teams is playing, Game Day takes over the panel:

1. **The score, full screen.** If ChuckBuilds' Basketball, Baseball or Football
   Scoreboard plugin is installed, Game Day draws this with *their* code and
   logos, so whenever you update their plugin, this screen updates too.
2. **The score shrinks** into a bar with both teams' logos and the
   quarter/inning/clock, and the game's stats **scroll** beside it:
   - **NBA:** top scorers with points, rebounds, assists and threes; team FG%,
     threes, rebounds, assists and turnovers.
   - **MLB:** the line score by inning with R/H/E; your hitters' lines
     (2-3, HR, 3 RBI); every pitcher's IP, strikeouts, earned runs and pitch count.
   - **NFL:** each QB's passing line; top rushers and receivers; total yards,
     3rd downs, time of possession, turnovers and penalties.
3. **Back to the big score**, and around again. When several of your teams
   play at once it takes turns, and **a score change jumps straight back** to
   that game's big score. The final score and stats stay up for 10 minutes
   after the game ends.

## Every other game, too (optional)

Turn on `nba_all_games`, `mlb_all_games` and/or `nfl_all_games` and Game Day
also shows every other live game in those leagues, as a rotation of big
scores (6 seconds each by default) after your teams' games:

- **Your teams come first.** While one of them is playing, only your teams'
  games are shown (turn on `other_games_during_favorites` to keep the others
  in the rotation too). Once your game ends, its final shares the rotation
  with everyone else.
- **Only your teams' scoring interrupts.** A score in another game never
  pulls the display away from yours.
- **No takeover by default.** Other games show in Game Day's normal turn in
  the rotation; your teams' games still take over with live priority. Turn on
  `other_games_take_over` if you want any live game to take over.
- **Scores only by default.** Turn on `other_games_stats` to give other games
  the scrolling box-score stats too (one more ESPN download per game every 30 s).

You can turn on a league's all-games option with its favourite list empty to
follow just the league.

A second screen shows your **Yahoo Fantasy Basketball** matchup. In a
head-to-head categories league (the usual for basketball) it shows how many
categories each of you is winning, then scrolls each category's totals, green
where you're ahead and red where you're behind (PTS 512-488, FG% .489-.471,
TO 31-28...). In a points league it shows both teams' points and projections,
then your starters' points. Set `fantasy_sport` to `nfl` for a football league.

Scores and stats come from ESPN's free public data (no API key). Defaults:
Knicks (NBA), Yankees (MLB), Jets and Giants (NFL).

## Install

Add this repo in the LEDMatrix web UI (Plugins, Browse Plugin Registry, then
Save Repository) and install **Game Day** from the Plugin Store. Then:

- In ChuckBuilds' NBA, MLB and NFL plugins, turn off **live priority**, so
  Game Day is the one that takes over during your teams' games. Leave their
  plugins installed and enabled: Game Day borrows their scoreboard drawing and
  logos.
- Without their plugins, Game Day still works and draws its own scoreboard.

## Yahoo Fantasy Basketball setup (once)

1. Go to https://developer.yahoo.com/apps/create/ and create an app:
   - **Application type:** Installed Application
   - **Redirect URI:** `oob`
   - **API permissions:** Fantasy Sports, Read
2. Copy the app's **Client ID** and **Client Secret** into Game Day's
   `yahoo_client_id` and `yahoo_client_secret` settings, and turn on
   `fantasy_enabled`. Save.
3. Open this link in a browser, with `YOUR_CLIENT_ID` replaced (the LEDMatrix
   log also prints it, filled in):
   `https://api.login.yahoo.com/oauth2/request_auth?client_id=YOUR_CLIENT_ID&redirect_uri=oob&response_type=code`
4. Sign in, approve, and paste the code Yahoo shows into `yahoo_auth_code`.
   Save within a few minutes (codes expire).

Game Day trades the code for a long-lived sign-in, saved in LEDMatrix's
`config/game-day-yahoo-token.json` (private to the LEDMatrix user, and it
survives plugin updates). It renews access on its own after that.

Prefer SSH? `cd ~/LEDMatrix && python3 plugin-repos/game-day/yahoo_setup.py`
does steps 3 and 4 in the terminal. Run it as the same user LEDMatrix runs as.

If you're in more than one Yahoo league, set `yahoo_league_id` (the number in
your league's web address).

## Settings

| Setting | Default | What it does |
|---|---|---|
| live_priority | true | Take over the display during your teams' games |
| nba_teams / mlb_teams / nfl_teams | NY / NYY / NYJ, NYG | Your teams (ESPN abbreviations); empty skips that league |
| nba_all_games / mlb_all_games / nfl_all_games | false | Also rotate every other live game in that league |
| other_games_seconds | 6 | Seconds per other game's score |
| other_games_stats | false | Scrolling stats for other games too |
| other_games_during_favorites | false | Keep other games in the rotation while your team plays |
| other_games_take_over | false | Let any live game take over the display, not just your teams' |
| score_seconds | 8 | Seconds of full-screen score before it shrinks |
| stats_max_seconds | 30 | Most seconds of stats per turn; the next turn continues where it left off |
| scroll_speed | 36 | Stats scroll speed |
| stats_refresh_seconds | 30 | How often the box score is downloaded during a game |
| show_final_minutes | 10 | Minutes to keep showing a finished game |
| live_poll_seconds | 5 | How often to check ESPN while one of your teams is playing |
| tick_clock | true | Count the game clock down every second between checks while it's running (NBA/NFL) |
| use_chuckbuilds_scoreboard | true | Use ChuckBuilds' scoreboard look for the big score when installed |
| fps | 30 | Frame rate |
| fantasy_enabled | false | Show the Yahoo fantasy screen |
| fantasy_sport | nba | `nba` for fantasy basketball, `nfl` for football |
| yahoo_client_id / yahoo_client_secret | | Your Yahoo app's keys (stored as secrets) |
| yahoo_auth_code | | One-time sign-in code |
| yahoo_league_id | | Only if you're in several leagues |
| fantasy_refresh_seconds | 120 | Fantasy update interval (60 s while one of your teams in that sport plays) |

## How the ChuckBuilds link works

Game Day reads the live games ChuckBuilds' plugins already keep in memory and
loads their `game_renderer.py` from wherever they're installed, so nothing of
theirs is copied here. If they're not installed, or an update of theirs
changes those internals, Game Day falls back to its own scoreboard and its
own ESPN download, logs one warning, and keeps showing stats.

## Files

- `manager.py`: the plugin (polling, live takeover, screen timing)
- `bridge.py`: the link to ChuckBuilds' plugins
- `stats.py`: ESPN box scores turned into the scrolling stat lines
- `render.py`, `pixfont.py`: drawing
- `yahoo.py`, `yahoo_setup.py`: Yahoo Fantasy sign-in and data
