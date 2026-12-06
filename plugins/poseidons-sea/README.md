# Poseidon's Sea

A Greek ship with a striped sail rows across a rolling night sea under the
moon, riding three layers of waves with foam on the crests. Every 16 seconds
or so a sea serpent arches out of the water and dives again, and every 24
seconds Poseidon's golden trident rises from the waves in a burst of light
before sinking back. No network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

```bash
scp -r poseidons-sea ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Poseidon's Sea** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_serpent | true | Sea serpent that surfaces now and then |
| show_trident | true | Golden trident rising from the waves |

## Files

- `manager.py`: LEDMatrix plugin class
- `poseidon_scene.py`: the scene renderer (Pillow + numpy, no LEDMatrix imports)
