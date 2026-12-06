# Tennis Match

A side-on tennis match under the stadium lights for ChuckBuilds LEDMatrix.
Each point the server tosses and serves, the players rally back and forth
with the ball arcing over the net and bouncing, and the point ends with an
ace, a winner past the other player, a ball into the net or one that lands
out. Who wins each point is random (the server wins a bit more often), and
the scoreboard keeps real tennis score: 15-30-40, deuce and advantage,
games, sets and best-of-three matches, with GAME, SET!, MATCH!, ACE! and OUT
flashing up as they happen. No network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled on
64px-tall ones when there's room.

## Install

```bash
scp -r tennis-match ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Tennis Match** in the web UI and drag it into the rotation.

## Scoreboard

- Top left and right: games in the current set for each player
- Top center: the point score (or GAME / SET! / MATCH! / ACE! / OUT)
- Gold dots under the games: sets won
- Small yellow dot: who is serving

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Game speed (1.0 = one point every 7 s) |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| court | hard | Court surface: hard, clay or grass |
| player_color | [30,110,230] | Left player's shirt |
| opponent_color | [230,60,60] | Right player's shirt |
| hair_color | [120,75,35] | Left player's hair |
| skin_color | [255,212,178] | Left player's skin tone |
| show_score | true | Scoreboard at the top |

## Files

- `manager.py`: LEDMatrix plugin class
- `tennis_scene.py`: the match simulation and renderer (Pillow + numpy)
- `tennis_font.py`: built-in 3x5 pixel font
