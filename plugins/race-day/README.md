# Race Day

A pixel-art car race for ChuckBuilds LEDMatrix, seen from behind your car. The
start lights count down, the wheels spin, and you work your way up from the
back of the grid over three laps: swinging through corners, pulling out to
overtake, and sometimes losing a place and taking it back. Win and there's
confetti; some days it's 2nd or 3rd.

Every race is different, and the track changes between a sunny countryside, a
sunset coast and a city at night. No network access and no API keys.

Works on any panel size; drawn for 32px-tall panels and scaled on taller ones.

## Install

```bash
scp -r race-day ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Race Day** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 35 | Seconds in the rotation (one race is about 35) |
| car_color | red | red, blue, orange, green, yellow, purple or white |
| scenery | auto | auto (changes each race), day, sunset or night |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_hud | true | Position, lap counter and result |

## Files

- `manager.py`: LEDMatrix plugin class
- `race_scene.py`: the track, cars and race planner (Pillow + numpy)
- `race_font.py`: built-in 3x5 pixel font
