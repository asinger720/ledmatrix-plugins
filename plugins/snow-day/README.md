# Snow Day

A snowy hillside village for ChuckBuilds LEDMatrix. Snow falls in two layers,
a kid sleds down the hill, a snowman stands in the yard, chimneys puff smoke
and pine trees wear caps of snow. Day and night follow the real clock: at
night the windows glow and the stars and moon come out. Over the holidays the
roofs get twinkling lights, and in December a sleigh crosses the night sky.
No network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

```bash
scp -r snow-day ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Snow Day** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| snow_amount | 1.0 | How hard it snows (2.0 = blizzard) |
| time_of_day | auto | auto follows the clock, or force day / night |
| night_starts_hour | 17 | When night begins (0-23) |
| night_ends_hour | 7 | When day begins (0-23) |
| holiday_lights | holidays | Roof lights: holidays (Nov 25 - Jan 6), december, always or never |
| sleigh | december | Sleigh in the night sky: december, holidays, always or never |

## Files

- `manager.py`: LEDMatrix plugin class (clock, holiday dates)
- `snow_scene.py`: the scene renderer (Pillow + numpy, no LEDMatrix imports)
