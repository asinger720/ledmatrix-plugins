# Mount Olympus

A storm rolls over Mount Olympus. A marble temple glows gold on the snowy
summit above a band of drifting clouds, dark storm clouds churn overhead,
lightning cracks down every few seconds with a flash that lights the whole
sky, rain slants past and an eagle glides by now and then. No network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

```bash
scp -r mount-olympus ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Mount Olympus** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| lightning_every | 4.0 | Seconds between lightning strikes |
| show_rain | true | Slanting rain |

## Files

- `manager.py`: LEDMatrix plugin class
- `olympus_scene.py`: the scene renderer (Pillow + numpy, no LEDMatrix imports)
