# Under the Sea

A pixel-art aquarium. Fish swim past at different depths, a jellyfish pulses
its way up, a sea turtle glides by every ~45 seconds, a crab scuttles across
the sand, seaweed sways, bubbles rise from a treasure chest and light rays
shimmer down from the surface. Pure animation: no network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

Copy this folder to your LEDMatrix plugin directory (default `plugin-repos/`):

```bash
scp -r under-the-sea ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Or push it to its own GitHub repo and use **Plugin Manager -> Install from URL**
in the web UI.

Then enable **Under the Sea** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| fish_count | auto | Big fish on screen (auto = 5 wide, 3 on 64px) |
| show_light_rays | true | Light rays from the surface |
| show_turtle | true | Sea turtle that passes every ~45 s |

## Files

- `manager.py`: LEDMatrix plugin class
- `ocean_scene.py`: the scene renderer (plain Pillow, no LEDMatrix imports)
