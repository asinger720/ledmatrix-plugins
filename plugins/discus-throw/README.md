# Discus

A discus competition for ChuckBuilds LEDMatrix. The thrower winds up, spins
across the circle and lets go, and the camera follows the disc down the field
over numbered distance lines, with the distance ticking up as it flies. It
lands, skips, and a flag marks the spot.

Each round is three throws. Once in a while one goes into the cage net; a new
best gets confetti.

Daytime from 7am to 5pm, stadium lights after that. No network access and no
API keys. Works on any panel size; drawn for 32px-tall panels and doubled on
64px-tall ones.

## Install

```bash
scp -r discus-throw ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Discus** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation (one round is about 30) |
| jersey_color | blue | blue, red, orange, green, yellow, purple or white |
| units | feet | feet or meters |
| time_of_day | auto | auto, day or night |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_hud | true | Scoreboard text |

## Files

- `manager.py`: LEDMatrix plugin class
- `discus_scene.py`: the event itself
- `track_kit.py`: athlete, stadium and pixel font, shared by the track-and-field plugins (keep the copies the same)
