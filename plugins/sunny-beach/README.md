# Sunny Beach

An animated beach on a sunny day for ChuckBuilds LEDMatrix. Waves roll in,
break, wash up the sand and slide back out. Clouds drift across the sky,
gulls flap by, the sun pulses and glints on the water, and a sailboat drifts
along the horizon, with a palm tree and a striped beach umbrella in front.
It can also count down to a trip: turn on the countdown, enter the date, and
"VACATION IN 23 DAYS" shows in the sky over the moving beach. On the last day
it counts hours and minutes, and on the day you leave it shows "VACATION
TIME!". No network access and no API keys.

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

## Install

```bash
scp -r sunny-beach ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Or push it to a GitHub repo and use **Plugin Manager -> Install from URL**.
Then enable **Sunny Beach** in the web UI and drag it into the rotation.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds in the rotation |
| speed | 1.0 | Animation speed (1.0 = a wave every 6.5 s) |
| fps | 30 | Frame rate (drop to 15-20 on a Pi Zero 2 / Pi 3) |
| cloud_count | 3 | Number of clouds |
| bird_count | 3 | Number of gulls |
| show_palm | true | Palm tree on the left |
| show_umbrella | true | Beach umbrella and towel |
| show_boat | true | Sailboat on the horizon |
| umbrella_color | [230,50,60] | Umbrella stripe color |
| countdown_enabled | false | Show the countdown in the sky |
| countdown_date | (blank) | Day you leave, YYYY-MM-DD |
| countdown_time | 00:00 | Departure time that day (24-hour), for the last-day hours countdown |
| countdown_label | VACATION IN | Text before the number of days |
| arrival_message | VACATION TIME! | Shown on the day you leave |
| show_hours_last_day | true | Under a day to go, show hours and minutes |
| countdown_label_color | [255,255,255] | Label color |
| countdown_number_color | [255,220,60] | Day count color |

## Files

- `manager.py`: LEDMatrix plugin class
- `beach_scene.py`: the scene renderer (Pillow + NumPy, no LEDMatrix imports)
- `countdown.py`: countdown text and the built-in pixel font
