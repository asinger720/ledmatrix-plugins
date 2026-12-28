# 100 Meter Sprint

The 100 meters for ChuckBuilds LEDMatrix. Four sprinters settle into the
blocks, the gun goes, and they fly past the distance boards with the clock
running. The last strides play in slow motion as they dip for the tape, then
your time goes up.

Each round is a heat followed by the final. Your runner is in the near lane
and wins more often than not.

Daytime from 7am to 5pm, stadium lights after that. No network access and no
API keys. Works on any panel size; drawn for 32px-tall panels and doubled on
64px-tall ones.

## Install

```bash
scp -r sprint-100 ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **100 Meter Sprint** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 34 | Seconds in the rotation (one round is about 34) |
| jersey_color | blue | blue, red, orange, green, yellow, purple or white |
| time_of_day | auto | auto, day or night |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_hud | true | Scoreboard text |

## Files

- `manager.py`: LEDMatrix plugin class
- `sprint_scene.py`: the event itself
- `track_kit.py`: athlete, stadium and pixel font, shared by the track-and-field plugins (keep the copies the same)
