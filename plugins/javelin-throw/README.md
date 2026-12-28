# Javelin

A javelin competition for ChuckBuilds LEDMatrix. The thrower runs up, draws
the arm back, plants and lets fly, and the camera follows the javelin over
numbered distance lines, with the distance ticking up as it goes. It noses
over, sticks in the grass and quivers.

Each round is three throws. Now and then one lands flat and gets the red flag;
a new best gets confetti.

Daytime from 7am to 5pm, stadium lights after that. No network access and no
API keys. Works on any panel size; drawn for 32px-tall panels and doubled on
64px-tall ones.

## Install

```bash
scp -r javelin-throw ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Javelin** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 32 | Seconds in the rotation (one round is about 32) |
| jersey_color | blue | blue, red, orange, green, yellow, purple or white |
| units | feet | feet or meters |
| time_of_day | auto | auto, day or night |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_hud | true | Scoreboard text |

## Files

- `manager.py`: LEDMatrix plugin class
- `javelin_scene.py`: the event itself
- `track_kit.py`: athlete, stadium and pixel font, shared by the track-and-field plugins (keep the copies the same)
