# Touchdown

A football play from the opponent's 35 that goes all the way. Each play is
either a deep pass (the QB drops back and throws, the receiver makes the catch
in stride and outruns the corner's diving tackle) or a run (a handoff, a cut
through the line, a juke that leaves the linebacker diving at air, and a
stiff-arm on the safety). The camera follows the ball to the end zone, where
the ref signals touchdown, the scorer spikes it, the crowd jumps and
TOUCHDOWN! flashes with fireworks.

Day or night follows the real clock by default: a day game in the daytime and
a night game under the lights after dark. Pure animation: no network access
and no API keys. Works on any panel size; art is drawn for 32px-tall panels
and doubled on 64px-tall ones.

## Install

From the LEDMatrix web UI's Plugin Store (if this repo is saved as a plugin
source), or copy this folder in:

```bash
scp -r touchdown ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 36 | Seconds in the rotation (three plays) |
| speed | 1.0 | Animation speed (1.0 = one play every 12 s) |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| play_type | mix | `mix` of passes and runs, or always `pass` / `run` |
| offense_color | [30,90,200] | Scoring team's helmets and jerseys |
| offense_pants_color | [235,235,240] | Scoring team's pants |
| defense_color | [200,40,45] | Defense's helmets and jerseys |
| defense_pants_color | [235,235,240] | Defense's pants |
| scorer_skin_color | [255,212,178] | Skin tone of the player who scores |
| sky_mode | clock | `clock`: day or night by the real time. `alternate`: every other play. `day` / `night`: always that |
| day_start_hour | 7 | Clock mode: hour the day game starts |
| night_start_hour | 18 | Clock mode: hour the lights come on |
| show_fireworks | true | Fireworks after the touchdown |
| show_text | true | TOUCHDOWN! flash |

## Files

- `manager.py`: LEDMatrix plugin class
- `touchdown_scene.py`: the scene renderer (plain Pillow, no LEDMatrix imports)
