# Hoops Kid

A full-court pickup game. Two teams run end to end: bring it up, swing a
pass, shoot a two or a three, make or miss, rebound, and go the other way.
A scoreboard at the top keeps both teams' points; a new game starts every
40 trips (about 4 minutes). 2-on-2 on panels 128px or
wider, 1-on-1 on 64px. Pure animation: no network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

Copy this folder to your LEDMatrix plugin directory (default `plugin-repos/`):

```bash
scp -r hoops-kid ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Or push it to its own GitHub repo and use **Plugin Manager -> Install from URL**
in the web UI.

Then enable **Hoops Kid** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Game speed (1.0 = one trip down the floor every 6 s) |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| home_color | [30,110,230] | The kid's team jersey |
| away_color | [220,40,45] | Other team's jersey |
| players_per_side | auto | 1-on-1, 2-on-2, or auto by panel width |
| hair_color | [120,75,35] | The kid's hair |
| skin_color | [255,212,178] | The kid's skin tone |
| show_score | true | Scoreboard at the top |

## Files

- `manager.py`: LEDMatrix plugin class
- `hoops_scene.py`: the scene renderer (plain Pillow, no LEDMatrix imports)
