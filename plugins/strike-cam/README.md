# Strike Cam

Bowling from inside the ball, for ChuckBuilds LEDMatrix. The camera rides the
ball: it's carried up to the foul line and laid down on the lane, rolls over
the dots and arrows with the lights sliding past in the oil, tilts up as the
pins grow from specks at 60 feet, and hooks into the pocket in slow motion
for the blast. Pins tumble into the pit and STRIKE! flashes up.

Not every ball is perfect: you'll also see 9 counts, the 7-10 split, the odd
gutter ball (the pins slide past untouched), and a second ball at whatever is
left for a spare. Back-to-back strikes become DOUBLE! and TURKEY!. A small pin
chart in the top-right corner shows what's still standing. No network access
and no API keys.

Works on any panel size; drawn for 32px-tall panels and scaled on taller ones.

## Install

```bash
scp -r strike-cam ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Strike Cam** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed (1.0 = about 7.5 s per ball) |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| show_hud | true | Frame number, callouts and pin chart |

## Files

- `manager.py`: LEDMatrix plugin class
- `strike_scene.py`: the lane ray-caster, pin physics and throw planner (Pillow + numpy)
- `strike_font.py`: built-in 3x5 pixel font
