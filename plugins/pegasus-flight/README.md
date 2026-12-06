# Pegasus

The winged horse of Greek myth flies over the sea at sunset. Its wings
beat (with the far wing behind the body), its legs gallop on the air and a
trail of gold sparkles drifts behind. Pink clouds slide past at two speeds,
the sun sinks into the water with a shimmering reflection, waves roll and
the first stars twinkle. No network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

```bash
scp -r pegasus-flight ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Pegasus** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |

## Files

- `manager.py`: LEDMatrix plugin class
- `pegasus_scene.py`: the scene renderer (Pillow + numpy, no LEDMatrix imports)
