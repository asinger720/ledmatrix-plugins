# Santa's Sleigh

Santa and his reindeer fly over a snowy town at night for ChuckBuilds
LEDMatrix. The rooftops scroll past underneath with glowing windows and
smoking chimneys, presents drop from the sleigh and land on the roofs with a
sparkle, gold dust trails behind, and light snow falls. A countdown at the top
shows "19 DAYS TO CHRISTMAS", then "CHRISTMAS EVE!" and "MERRY CHRISTMAS!" on
the days. No network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp. On 64px-wide panels the countdown splits
onto two lines ("19 DAYS" / "TO GO!") and two reindeer pull the sleigh.

## Install

```bash
scp -r santa-sleigh ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Santa's Sleigh** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_snow | true | Light snow falling |
| show_countdown | true | Countdown to Christmas at the top |
| countdown_starts_days_before | 60 | Hide the countdown until this many days out |
| countdown_number_color | [255,215,60] | Color of "19 DAYS" |
| countdown_label_color | [255,255,255] | Color of "TO CHRISTMAS" |

The countdown uses the timezone set in LEDMatrix.

## Files

- `manager.py`: LEDMatrix plugin class and the countdown
- `santa_scene.py`: the scene renderer (Pillow + numpy, no LEDMatrix imports)
- `santa_font.py`: built-in 3x5 pixel font
