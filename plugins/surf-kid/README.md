# Surf Kid

A pixel-art kid paddles into a building wave, pops up and surfs it: carves up
and down the face, launches an air off the lip, gets barreled as the lip
throws over him and shoots out with the spit. Most rides end with a shaka as
he rides off; every third one ends in a wipeout, with the board cartwheeling
and the kid popping back up to paddle away. Pure animation: no network access
and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

```bash
scp -r surf-kid ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Or, with this repo saved as a plugin source, install **Surf Kid** from the
Plugin Manager. Then enable it and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation (one ride is about 14 s) |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| sky | day | `day` or `sunset` |
| wipeouts | true | Every third ride ends in a wipeout |
| show_gulls | true | Gulls flying by |
| board_color / stripe_color | yellow / red | Surfboard colors |
| shirt_color / shorts_color | red / orange | Rash guard and board shorts |
| skin_color / hair_color | | The kid's look |

## Files

- `manager.py`: LEDMatrix plugin class
- `surf_scene.py`: the scene renderer (Pillow + NumPy, no LEDMatrix imports)
