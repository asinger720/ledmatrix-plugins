# Long Jump

A long jump competition for ChuckBuilds LEDMatrix. The athlete rocks back,
sprints down the runway, hits the board and hangs in the air before splashing
into the sand. The tape comes out and the distance counts up on the board.

Each round is three tries. Now and then a foot goes over the line and the red
flag comes up; a new best gets a jump for joy and confetti.

Daytime from 7am to 5pm, stadium lights after that. No network access and no
API keys. Works on any panel size; drawn for 32px-tall panels and doubled on
64px-tall ones.

## Install

```bash
scp -r long-jump ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Long Jump** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 28 | Seconds in the rotation (one round is about 28) |
| jersey_color | blue | blue, red, orange, green, yellow, purple or white |
| units | feet | feet or meters |
| time_of_day | auto | auto, day or night |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_hud | true | Scoreboard text |

## Files

- `manager.py`: LEDMatrix plugin class
- `jump_scene.py`: the event itself
- `track_kit.py`: athlete, stadium and pixel font, shared by the track-and-field plugins (keep the copies the same)
