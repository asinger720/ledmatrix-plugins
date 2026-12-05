# Home Run

The pitcher winds up and deals, the batter crushes it, and the camera follows
the ball from the bat all the way to the outfield wall. The outfielder races
back and leaps at the wall, and the ball sails just over his glove into the
seats. The crowd jumps, fireworks go off and HOME RUN! flashes. Then the next
batter steps in. Pure animation: no network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

From the LEDMatrix web UI's Plugin Store (if this repo is saved as a plugin
source), or copy this folder in:

```bash
scp -r home-run ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Home Run** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 33 | Seconds in the rotation (three home runs) |
| speed | 1.0 | Animation speed (1.0 = one home run every 11 s) |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| batter_color | [20,40,100] | Batter's helmet and trim |
| batter_pants_color | [235,235,240] | Batter's uniform |
| batter_skin_color | [255,212,178] | Batter's skin tone |
| fielding_color | [200,40,40] | Fielding team's caps and trim |
| fielding_jersey_color | [175,178,190] | Fielding team's jerseys |
| sky_mode | clock | `clock`: day game in the daytime, night game after dark (LEDMatrix timezone). `alternate`: day, then night, every other at-bat. `day` / `night`: always that |
| day_start_hour | 7 | Clock mode: hour the day game starts |
| night_start_hour | 18 | Clock mode: hour the lights come on |
| show_fireworks | true | Fireworks after the home run |
| show_text | true | HOME RUN! flash |

## Files

- `manager.py`: LEDMatrix plugin class
- `homerun_scene.py`: the scene renderer (plain Pillow, no LEDMatrix imports)
