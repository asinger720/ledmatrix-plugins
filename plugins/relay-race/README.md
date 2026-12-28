# Relay Race

A 4x100 relay for ChuckBuilds LEDMatrix. On your marks, set, go: three teams
leave a staggered start, and at each exchange zone the next runner takes off,
reaches back and takes the baton. The lead changes along the way, a bar at the
top shows how far round everyone is, and the winners break the tape.

Your team is in the near lane and usually wins, but not always.

Daytime from 7am to 5pm, stadium lights after that. No network access and no
API keys. Works on any panel size; drawn for 32px-tall panels and doubled on
64px-tall ones.

## Install

```bash
scp -r relay-race ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Relay Race** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation (one round is about 30) |
| jersey_color | blue | blue, red, orange, green, yellow, purple or white |
| time_of_day | auto | auto, day or night |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_hud | true | Scoreboard text |

## Files

- `manager.py`: LEDMatrix plugin class
- `relay_scene.py`: the event itself
- `track_kit.py`: athlete, stadium and pixel font, shared by the track-and-field plugins (keep the copies the same)
