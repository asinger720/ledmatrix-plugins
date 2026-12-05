# Astronaut Float

A pixel-art astronaut drifts through three layers of parallax stars while a
ringed planet, a moon and the occasional shooting star pass by. Pure
animation: no network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

Copy this folder to your LEDMatrix plugin directory (default `plugin-repos/`):

```bash
scp -r astronaut-float ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Or push it to its own GitHub repo and use **Plugin Manager -> Install from URL**
in the web UI.

Then enable **Astronaut Float** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| accent_color | [255,140,20] | Boots and chest patch color |
| star_density | 1.0 | More or fewer stars |
| show_planets | true | Ringed planet and moon |

## Files

- `manager.py`: LEDMatrix plugin class
- `astronaut_scene.py`: the scene renderer (plain Pillow, no LEDMatrix imports)
