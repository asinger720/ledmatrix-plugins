# Lava Name

Any name in big rounded letters, with lava lamp wax rising, stretching,
merging and sinking inside them.

- **Three looks:** lava inside the letters, solid letters over a panel full of lava, or a small lava lamp beside the name
- **Colors:** six ready-made sets, a slow rainbow, a surprise set each time, or your own two colors
- **Any name:** letters are sized to fill the panel, and two words can take two lines

Works on any panel size. The lamp look needs a panel at least twice as wide as
it is tall; narrower ones show just the name. No network access or API keys.

## Install

```bash
scp -r lava-name ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Lava Name** in the web UI, type a name and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| name | LAVA | The name to show. Up to 10 letters looks best; two words can take two lines |
| all_caps | true | Show the name in capitals (they fill the panel best) |
| style | inside | inside = lava flows inside the letters, behind = solid letters over a panel full of lava, lamp = a small lava lamp beside the name |
| theme | classic | rainbow drifts through every color, surprise picks a new set each time, custom uses the two colors below |
| custom_lava_color | 255, 60, 0 | Used when Colors is custom |
| custom_liquid_color | 40, 0, 90 | Used when Colors is custom; darker works best |
| text_color | 255, 255, 255 | Used only by the behind look |
| display_duration | 20 | Seconds to show the name in the rotation |
| lava_amount | 1.0 | More or fewer blobs (1.0 = normal) |
| speed | 1.0 | Animation speed (1.0 = normal) |
| fps | 30 | Frames per second (lower it on a Pi Zero or older Pi) |

## Files

- `manager.py`: LEDMatrix plugin class
- `lava_scene.py`: the renderer (Pillow + numpy, no LEDMatrix imports)
- `fonts/`: Titan One, by Rodrigo Fuenzalida, under the SIL Open Font License (`OFL.txt`)
